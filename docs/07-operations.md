# 07 - Operations: backups, updates, troubleshooting

For: system administrator and eLIS administrator.

All server commands run in `/opt/elis/bika-lims/docker`; all gateway commands run in
`/opt/elis/middlewares/senaite-astm` on the lab's gateway PC.

## Backups

All labs share one database: losing it loses every lab. Back up **every night**, keep copies
**off the server**, and **test a restore** every three months.

What to back up:

| Item | Path on the server |
| --- | --- |
| Database (all sites) | `data/filestorage/Data.fs` |
| Attachments and PDF reports | `data/blobstorage/` |
| Configuration | `.env`, `docker-compose.yml` (if changed), `/etc/caddy/Caddyfile` |

The database is backed up **while Bika runs**, with `repozo` (incremental, consistent):

```bash
sudo nano /usr/local/bin/elis-backup
```

```bash
#!/bin/bash
# Nightly eLIS backup: database (repozo, incremental) + attachments (rsync)
set -euo pipefail
cd /opt/elis/bika-lims/docker
mkdir -p data/backups/filestorage data/backups/blobstorage
docker compose exec -T zeo bin/repozo -Bvz -r /data/backups/filestorage -f /data/filestorage/Data.fs
rsync -a --delete data/blobstorage/ data/backups/blobstorage/
cp .env docker-compose.yml data/backups/
# copy data/backups/ off the server: other server, object storage, external disk...
# rsync -a data/backups/ backup@<backup-host>:/backups/elis/
```

```bash
sudo chmod 700 /usr/local/bin/elis-backup
sudo crontab -e        # add the line:
30 1 * * * /usr/local/bin/elis-backup >> /var/log/elis-backup.log 2>&1
```

Once a week, also pack the database (removes old versions, keeps it small):

```bash
0 3 * * 0 cd /opt/elis/bika-lims/docker && docker compose exec -T zeo bin/zeopack >> /var/log/elis-backup.log 2>&1
```

### Restore

```bash
docker compose stop instance1 instance2 zeo
cp data/filestorage/Data.fs data/filestorage/Data.fs.broken
docker compose run --rm --no-deps --entrypoint bin/repozo zeo -Rv -r /data/backups/filestorage -o /data/filestorage/Data.fs
rsync -a --delete data/backups/blobstorage/ data/blobstorage/
rm -f data/filestorage/Data.fs.index
docker compose up -d
```

Test it on a separate machine, never on the production server.

## Update the liberia.lis add-on

For new interpreters ([05-interpreters.md](05-interpreters.md)) or fixes: a new tag of
liberia.lis (e.g. `v2.3.0`), listed in its `CHANGES.md`.

```bash
cd /opt/elis/bika-lims/docker
/usr/local/bin/elis-backup              # always back up first
nano .env                               # LIBERIA_LIS_REV=v2.3.0
set -a; . ./.env; set +a
docker compose up -d --force-recreate instance1 instance2
docker compose exec instance1 grep -m1 '^version' /home/senaite/senaitelims/src/liberia.lis/setup.py
```

`--force-recreate` is needed: the instances write their configuration only when the
container is created. If `CHANGES.md` mentions an upgrade step: Site Setup > Add-ons >
*Upgrade* in each site.

To update Bika itself, change the `bikalims/bikalims:v4.2.1` tag in `docker-compose.yml`
(and `image.tag` of the Kubernetes groups), after testing it on a separate machine.

The instances take up to 10 minutes to answer again after a restart: do it outside working
hours and warn the labs. Messages that analyzers send during that time are kept by the
gateways; resend them afterwards if needed (see below).

Check: `docker compose ps` (healthy), then open a lab's site and look at a recent sample.

## Update a gateway

Only when the gateway itself changes (rare; interpreters do not need it):

```bash
cd /opt/elis && git pull
cd middlewares/senaite-astm
docker compose up -d --build
docker compose logs --tail 30
```

## Change a password

- **Gateway account**: change it in the lab's Bika site (*Users and Groups*, the user, *Reset
  password*), then on the gateway PC in `.env`, then `docker compose up -d`.
- **Staff account**: the user changes it in *Preferences*; a `LabManagers` member can reset it.
- **Zope admin**: change it in the Zope management screens (`/acl_users`), through the SSH
  tunnel, then update the password manager. Changing `.env` afterwards has no effect.

## Look at the logs

| What | Command |
| --- | --- |
| Gateway: what arrived and what was sent | `docker compose logs --tail 100 passerelle` (gateway PC) |
| Gateway: saved messages | `docker compose exec passerelle ls -lt /data/messages/astm \| head` |
| Bika import errors | `docker compose logs --tail 200 instance1 instance2 \| grep -i -B2 -A10 error` (server) |
| Web server | `sudo journalctl -u caddy -n 100` (server) |

## Troubleshooting

### A result does not arrive in Bika

Work from the analyzer towards Bika.

1. **Did the gateway get the message?**
   `docker compose exec passerelle ls -lt /data/messages/astm | head` (or `hl7`). A file with
   the time of the run means yes. No file: the analyzer cannot reach the gateway. Check the
   cable, the gateway IP and port in the analyzer's settings, `docker compose ps`, and that
   the PC firewall allows the port.
2. **Did it reach Bika?** In `docker compose logs passerelle` around that time:
   - connection error, timeout: internet or the server is down; resend later (below);
   - `401` / `Unauthorized`: the gateway password in `.env` is wrong;
   - a response from Bika with an error: go to 3.
3. **Why did Bika refuse it?** Check, in this order:
   - the sample exists **in this lab's site**, is **received**, and has the analysis;
   - the analysis has no submitted result yet;
   - the ID in the message (`python3 outils/interpreteur.py tester <file>`) is exactly the
     Bika sample ID (no extra spaces, same prefix);
   - an interpreter recognises the message (`tester` says which one, or *aucun interprete
     ne reconnait* = no interpreter: see [05-interpreters.md](05-interpreters.md));
   - the analyzer's test code is in that interpreter's `keyword_map`.
4. Fix the cause, then resend the file:
   `docker compose exec passerelle resend /data/messages/astm/<file>.txt`

### Resend after an internet or server outage

```bash
docker compose exec passerelle resend --since 2026-12-10            # check with --dry-run first
```

Results already present are not duplicated.

### The gateway keeps restarting

`docker compose logs --tail 50 passerelle`. Usually: wrong `SENAITE_HOST` (it must be
`server/site`, without `https://`), wrong password, or Bika is down (the gateway waits for it
and restarts until it answers).

### Bika is slow or does not answer

- `docker compose ps`: an instance *unhealthy* for more than 15 minutes after a restart:
  `docker compose logs --tail 100 instance1`.
- `df -h` (disk full stops the database) and `free -h` (memory).
- Restart one instance at a time so that the other keeps serving:
  `docker compose restart instance2`, wait until healthy, then `instance1`.

### A PDF report fails with "pop from empty list"

The preview was stale. Click the preview button again, then *Save*.

## Monitoring (recommended)

Set up a free external uptime check (e.g. Uptime Kuma on another machine, or a hosted
service) on `https://elis.health.gov.lr/bikalims/@@API/senaite/v1/version`, alerting the
team by e-mail or SMS when it fails for 5 minutes.
