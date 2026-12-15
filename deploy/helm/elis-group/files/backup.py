# -*- coding: utf-8 -*-
"""Back up the group's database, on the ZEO volume (/data), with the tools of the official
Bika image (Python 2.7, bin/repozo). Run by the backup CronJob as the senaite user.

- Data.fs: repozo, full on BACKUP_FULL_WEEKDAY (0=Monday ... 6=Sunday) or when there is no
  full backup yet, incremental otherwise -> BACKUP_DIR/filestorage
- attachments (blobs): new files copied (blobs never change once written) -> BACKUP_DIR/blobstorage
- keeps the last BACKUP_KEEP_FULL full backups (and the incrementals after the oldest one)
"""
import datetime
import os
import shutil
import subprocess
import sys

HOME = "/home/senaite/senaitelims"


def env(name, default):
    return os.environ.get(name) or default


def fulls(fs_dir):
    return sorted(f for f in os.listdir(fs_dir) if f.endswith(".fsz") or f.endswith(".fs"))


def main():
    root = env("BACKUP_DIR", "/data/backups")
    fs_dir = os.path.join(root, "filestorage")
    blob_dir = os.path.join(root, "blobstorage")
    for d in (fs_dir, blob_dir):
        if not os.path.isdir(d):
            os.makedirs(d)

    full = not fulls(fs_dir) or \
        datetime.date.today().weekday() == int(env("BACKUP_FULL_WEEKDAY", "6"))
    cmd = [HOME + "/bin/repozo", "-Bvz", "-r", fs_dir, "-f", "/data/filestorage/Data.fs"]
    if full:
        cmd.append("-F")
    print("backup: %s" % " ".join(cmd))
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
    print("backup: %d attachment file(s) copied" % copied)

    keep = int(env("BACKUP_KEEP_FULL", "4"))
    kept = fulls(fs_dir)
    if len(kept) > keep:
        oldest_kept = kept[-keep][:19]          # timestamp prefix YYYY-MM-DD-hh-mm-ss
        for f in os.listdir(fs_dir):
            if f[:19] < oldest_kept:
                os.remove(os.path.join(fs_dir, f))
                print("backup: removed old backup %s" % f)


if __name__ == "__main__":
    main()
