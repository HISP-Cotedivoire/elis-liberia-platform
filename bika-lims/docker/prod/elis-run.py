#!/usr/local/bin/python
# -*- coding: utf-8 -*-
"""Start a production container: a Bika instance (ZEO client) or the ZEO server.

No buildout here: buildout already ran when the image was built (prod/Dockerfile).
Settings come from environment variables and are written into the generated config
files before Zope or ZEO starts.

  elis-run instance        Bika web instance (default)
  elis-run zeo             ZEO database server
  elis-run pack            pack the database through ZEO_ADDRESS (keeps PACK_DAYS of history)
  elis-run backup          back up /data (run next to ZEO, on its volume): repozo + blobs
  elis-run <command...>    any other command (bin/instance run ..., bin/zeopack, bash)

Instance variables (defaults in brackets):
  ZEO_ADDRESS            ZEO server host:port                   [zeo:8080]
  ZODB_CACHE_SIZE        objects kept in memory per thread pool [30000]
  ZEO_CLIENT_CACHE_SIZE  ZEO client disk cache                  [128MB]
  WSGI_THREADS           request threads                        [2]
  BIKA_ADMIN_PASSWORD    Zope admin password, used ONLY when the database has no user
                         yet (new installation); ignored afterwards
ZEO variables:
  ZEO_PACK_KEEP_OLD      false = no Data.fs.old copy when packing [true]
Pack / backup variables:
  PACK_DAYS              days of history kept when packing [7]
  BACKUP_DIR             where backups go                   [/data/backups]
  BACKUP_KEEP_FULL       repozo full backups to keep        [4]
  BACKUP_FULL_WEEKDAY    0=Monday ... 6=Sunday: full backup that day, incremental otherwise [6]
"""
import base64
import datetime
import hashlib
import os
import re
import shutil
import subprocess
import sys

HOME = "/home/senaite/senaitelims"
ZOPE_CONF = HOME + "/parts/instance/etc/zope.conf"
WSGI_INI = HOME + "/parts/instance/etc/wsgi.ini"
INITUSER = HOME + "/parts/instance/inituser"
ZEO_CONF = HOME + "/parts/zeo/etc/zeo.conf"
DATA_DIRS = ["/data/blobstorage", "/data/cache", "/data/filestorage", "/data/instance",
             "/data/log", "/data/zeoserver"]


def env(name, default):
    value = os.environ.get(name, "").strip()
    return value or default


def edit(path, changes):
    """Apply (regex, replacement) pairs; fail loudly if a setting is not found."""
    with open(path) as f:
        text = f.read()
    for pattern, repl in changes:
        text, n = re.subn(pattern, repl, text, flags=re.M)
        if n == 0:
            sys.exit("elis-run: '%s' not found in %s" % (pattern, path))
    with open(path, "w") as f:
        f.write(text)


def make_dirs():
    for d in DATA_DIRS:
        if not os.path.isdir(d):
            os.makedirs(d)


def instance():
    zeo = env("ZEO_ADDRESS", "zeo:8080")
    edit(ZOPE_CONF, [
        (r"^(\s*server) .*$", r"\1 " + zeo),
        # first "cache-size" = ZODB objects (zodb_db), the one in <zeoclient> = disk cache
        (r"^(\s*cache-size) \d+\s*$", r"\g<1> " + env("ZODB_CACHE_SIZE", "30000")),
        (r"^(\s*cache-size) \d+[KMG]B\s*$", r"\g<1> " + env("ZEO_CLIENT_CACHE_SIZE", "128MB")),
    ])
    edit(WSGI_INI, [(r"^threads = \d+$", "threads = " + env("WSGI_THREADS", "2"))])

    password = os.environ.get("BIKA_ADMIN_PASSWORD", "")
    if password:
        # Zope reads inituser only when the user folder is empty (new installation)
        # (Zope's inituser accepts {SHA} or {SSHA} only: use the salted one; the file
        # lives in the container only and is turned into a normal Zope user at first start)
        salt = os.urandom(8)
        digest = base64.b64encode(hashlib.sha1(password.encode("utf-8") + salt).digest() + salt)
        with open(INITUSER, "w") as f:
            f.write("admin:{SSHA}%s\n" % digest.decode("ascii"))
        os.chmod(INITUSER, 0o600)
    elif os.path.exists(INITUSER):
        os.remove(INITUSER)

    print("elis-run: instance, ZEO %s, %s threads" % (zeo, env("WSGI_THREADS", "2")))
    sys.stdout.flush()
    os.execv(HOME + "/bin/instance", [HOME + "/bin/instance", "console"])


def restore_pending():
    """A restored database waits in Data.fs.restored (written with repozo -R while ZEO ran):
    put it in place before ZEO opens the file. The old file is kept as Data.fs.before-restore."""
    fs = "/data/filestorage/Data.fs"
    if not os.path.exists(fs + ".restored"):
        return
    if os.path.exists(fs):
        os.rename(fs, fs + ".before-restore")
    for suffix in (".index", ".lock", ".tmp"):
        if os.path.exists(fs + suffix):
            os.remove(fs + suffix)
    os.rename(fs + ".restored", fs)
    # repozo also restores the index: reuse it (rebuilding it is slow on a big database)
    if os.path.exists(fs + ".restored.index"):
        os.rename(fs + ".restored.index", fs + ".index")
    print("elis-run: restored database put in place (old one: Data.fs.before-restore)")


def zeo():
    restore_pending()
    changes = [(r"^(\s*address) .*$", r"\1 8080")]
    with open(ZEO_CONF) as f:
        text = f.read()
    if env("ZEO_PACK_KEEP_OLD", "true").lower() in ("false", "no", "0") \
            and "pack-keep-old" not in text:
        changes.append((r"^(\s*blob-dir /data/blobstorage)$", r"\1\n  pack-keep-old false"))
    # log to the container output instead of a file
    if "path STDOUT" not in text:
        changes.append((r"^(\s*path) /data/zeoserver/zeoserver.log$", r"\1 STDOUT"))
    edit(ZEO_CONF, changes)
    print("elis-run: ZEO server on port 8080")
    sys.stdout.flush()
    os.execv(HOME + "/bin/zeo", [HOME + "/bin/zeo", "fg"])


def pack():
    zeo = env("ZEO_ADDRESS", "zeo:8080")
    host, port = zeo.rsplit(":", 1)
    with open(HOME + "/bin/zeopack") as f:
        text = f.read()
    text = re.sub(r'^host = .*$', 'host = "%s"' % host, text, flags=re.M)
    text = re.sub(r'^port = .*$', 'port = "%s"' % port, text, flags=re.M)
    script = "/tmp/zeopack"
    with open(script, "w") as f:
        f.write(text)
    days = env("PACK_DAYS", "7")
    print("elis-run: packing %s, keeping %s days" % (zeo, days))
    sys.stdout.flush()
    os.execv(sys.executable, [sys.executable, script, "-D", days])


def backup():
    """repozo backup of Data.fs (full on BACKUP_FULL_WEEKDAY, incremental otherwise)
    + copy of new blob files (blobs never change once written)."""
    root = env("BACKUP_DIR", "/data/backups")
    fs_dir = os.path.join(root, "filestorage")
    blob_dir = os.path.join(root, "blobstorage")
    for d in (fs_dir, blob_dir):
        if not os.path.isdir(d):
            os.makedirs(d)
    fulls = sorted(f for f in os.listdir(fs_dir) if f.endswith(".fsz") or f.endswith(".fs"))
    full = not fulls or datetime.date.today().weekday() == int(env("BACKUP_FULL_WEEKDAY", "6"))
    cmd = [HOME + "/bin/repozo", "-Bvz", "-r", fs_dir, "-f", "/data/filestorage/Data.fs"]
    if full:
        cmd.append("-F")
    print("elis-run: %s" % " ".join(cmd))
    sys.stdout.flush()
    subprocess.check_call(cmd)

    copied = 0
    src_root = "/data/blobstorage"
    for dirpath, dirnames, filenames in os.walk(src_root):
        target = os.path.join(blob_dir, os.path.relpath(dirpath, src_root))
        if not os.path.isdir(target):
            os.makedirs(target)
        for name in filenames:
            src, dst = os.path.join(dirpath, name), os.path.join(target, name)
            if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(src):
                shutil.copy2(src, dst)
                copied += 1
    print("elis-run: %d blob file(s) copied" % copied)

    # keep the last BACKUP_KEEP_FULL full backups and everything after the oldest kept one
    keep = int(env("BACKUP_KEEP_FULL", "4"))
    fulls = sorted(f for f in os.listdir(fs_dir) if f.endswith(".fsz") or f.endswith(".fs"))
    if len(fulls) > keep:
        oldest_kept = fulls[-keep][:19]          # timestamp prefix YYYY-MM-DD-hh-mm-ss
        for f in os.listdir(fs_dir):
            if f[:19] < oldest_kept:
                os.remove(os.path.join(fs_dir, f))
                print("elis-run: removed old backup %s" % f)


def main():
    make_dirs()
    args = sys.argv[1:] or ["instance"]
    if args == ["instance"]:
        instance()
    elif args == ["zeo"]:
        zeo()
    elif args == ["pack"]:
        pack()
    elif args == ["backup"]:
        backup()
    else:
        os.chdir(HOME)
        os.execvp(args[0], args)


if __name__ == "__main__":
    main()
