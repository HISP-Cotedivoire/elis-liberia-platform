# 08 - Production on Kubernetes (30 laboratories and more)

For: system administrator. This replaces [02-online-server.md](02-online-server.md) (one
Docker server) when the project runs many laboratories. Everything else (lab setup,
gateways, interpreters, daily use) is unchanged.

## Design

- Laboratories are split into **groups** of 10 to 15 (for example one per region). Each
  group is one Helm release of the chart [`deploy/helm/elis-group`](../deploy/helm/elis-group):
  its own database (ZEO), its own Bika pods, its own address
  (`https://elis-group1.health.gov.lr/<site-id>`). A problem in one group never stops the others,
  and each group can be updated or restored on its own.
- Inside a group, each lab is still **one Bika site** ([01-architecture.md](01-architecture.md)).
- Two pools of Bika pods share the group's database:
  - **ui**: the web interface (3 to 8 pods, autoscaled on CPU);
  - **api**: the pushes of the instrument gateways (2 pods), so that imports never slow down
    the screens.
- The image is the **production image** (`bika-lims/docker/prod/Dockerfile`): Bika's
  configuration (buildout) is done when the image is built, so a pod starts in a few minutes
  instead of 10 to 60.

```
                 ingress-nginx (HTTPS, cert-manager)
        /<site>/@@API/senaite/v1/push │ everything else
                     ┌────────────────┴────────────────┐
               api pods (2)                       ui pods (3..8, HPA)
                     └──────────────┬──────────────────┘
                              ZEO (StatefulSet, 1 pod, SSD volume)
                                    │
                    CronJobs: nightly backup (+ off-site copy), weekly pack
```

## Starting sizes (per group of 10 to 15 labs)

| Part | Pods | CPU request / limit | Memory | Storage |
| --- | --- | --- | --- | --- |
| ZEO | 1 | 0.5 / 2 | 2 Gi | 100 Gi SSD |
| ui | 3 (up to 8) | 1 / 2 | 3 Gi | 5 Gi local (emptyDir) |
| api | 2 | 0.5 / 2 | 2 Gi | 5 Gi local |

Three groups (30 to 45 labs) fit on about **3 nodes of 8 vCPU / 32 GB**, plus room for
autoscaling. These are estimates: confirm with a load test (end of this page) before go-live.

## 1. Cluster prerequisites

- Kubernetes 1.27 or newer, at least 3 worker nodes.
- A default **SSD** StorageClass (ReadWriteOnce is enough).
- [ingress-nginx](https://kubernetes.github.io/ingress-nginx/) and
  [cert-manager](https://cert-manager.io/) with a `ClusterIssuer` named `letsencrypt`.
- [metrics-server](https://github.com/kubernetes-sigs/metrics-server) (for autoscaling).
- A container registry the cluster can pull from.
- One DNS name per group pointing to the ingress load balancer.

## 2. Build and push the images

On a build machine with Docker (from the repository root):

```bash
cd bika-lims/docker
docker compose build                                   # base image bikalims-liberia:4.2.1
docker build -f prod/Dockerfile --build-arg BASE=bikalims-liberia:4.2.1 \
  -t registry.example.org/elis/bikalims-liberia:4.2.1-prod.1 .
docker push registry.example.org/elis/bikalims-liberia:4.2.1-prod.1
```

Give every build a **new tag** (`-prod.1`, `-prod.2`...). Never overwrite a tag that is
running: a rollback must be possible.

## 3. Install a group

```bash
kubectl create namespace elis-group1

# Zope admin password (used only when the database is new)
kubectl -n elis-group1 create secret generic elis-group-secrets \
  --from-literal=admin-password="$(openssl rand -base64 24)"
```

Write the group's values in a file kept by the team, e.g. `group1.yaml`:

```yaml
image:
  repository: registry.example.org/elis/bikalims-liberia
  tag: "4.2.1-prod.1"
ingress:
  host: elis-group1.health.gov.lr
backup:
  offsite:
    enabled: true
    rcloneSecret: elis-group-rclone
    destination: "offsite:elis-backups/group1"
```

Off-site backup credentials, as rclone environment variables (example for S3 storage):

```bash
kubectl -n elis-group1 create secret generic elis-group-rclone \
  --from-literal=RCLONE_CONFIG_OFFSITE_TYPE=s3 \
  --from-literal=RCLONE_CONFIG_OFFSITE_PROVIDER=Other \
  --from-literal=RCLONE_CONFIG_OFFSITE_ENDPOINT=https://s3.example.org \
  --from-literal=RCLONE_CONFIG_OFFSITE_ACCESS_KEY_ID=... \
  --from-literal=RCLONE_CONFIG_OFFSITE_SECRET_ACCESS_KEY=...
```

Install:

```bash
helm upgrade --install group1 deploy/helm/elis-group -n elis-group1 -f group1.yaml
kubectl -n elis-group1 get pods -w
```

Read the admin password back when needed (store it in the team's password manager):

```bash
kubectl -n elis-group1 get secret elis-group-secrets -o jsonpath='{.data.admin-password}' | base64 -d
```

## 4. Create the training site and the lab sites

Zope's administration screens are blocked on the internet. Open them through a port-forward:

```bash
kubectl -n elis-group1 port-forward svc/group1-ui 8080:8080
```

Then, in your browser, `http://localhost:8080/@@senaite-addsite`, log in as `admin`, and follow
[03-lab-setup.md](03-lab-setup.md) from step 1 for each lab of the group (and once for a
`bikalims` training site). Everything after step 1 is done at
`https://elis-group1.health.gov.lr/<site-id>`.

Gateways of this group: `SENAITE_HOST=elis-group1.health.gov.lr/<site-id>`.

## 5. Update to a new image

New interpreters or fixes: build and push a new tag (step 2), then

```bash
helm upgrade group1 deploy/helm/elis-group -n elis-group1 -f group1.yaml --set image.tag=4.2.1-prod.2
```

The Bika pods are replaced one at a time (no downtime). ZEO restarts too if its image changed:
a few seconds during which pages wait. Gateways keep their messages and retry.

Roll back: `helm rollback group1 -n elis-group1`.

Update one group first (the one with the fewest labs), check it for a day, then the others.

## 6. Backups and restore

- `group1-backup` (CronJob, every night): `repozo` full backup on Sundays, incremental
  the other days, plus a copy of new attachments, into `/data/backups` on the ZEO volume, then
  (if enabled) `rclone sync` to the off-site storage. The 4 last full backups are kept.
- `group1-pack` (CronJob, every Sunday): packs the database, keeping 7 days of history.

Check them:

```bash
kubectl -n elis-group1 get cronjobs,jobs
kubectl -n elis-group1 logs job/<job-name> --all-containers
```

Run a backup now (before an update, for instance):

```bash
kubectl -n elis-group1 create job --from=cronjob/group1-backup backup-manual-$(date +%s)
```

Restore (the whole group goes back to the backup time):

```bash
# 1. stop the Bika pods (nobody writes any more)
kubectl -n elis-group1 scale deploy/group1-ui deploy/group1-api --replicas=0

# 2. rebuild the database file next to the live one, and bring back the attachments
kubectl -n elis-group1 exec group1-zeo-0 -- bin/repozo -Rv -r /data/backups/filestorage \
    -o /data/filestorage/Data.fs.restored
kubectl -n elis-group1 exec group1-zeo-0 -- cp -an /data/backups/blobstorage/. /data/blobstorage/

# 3. restart ZEO: at start it puts Data.fs.restored in place (the old file is kept as
#    Data.fs.before-restore), then restore the Bika pods
kubectl -n elis-group1 delete pod group1-zeo-0
kubectl -n elis-group1 rollout status statefulset/group1-zeo
kubectl -n elis-group1 scale deploy/group1-ui --replicas=3
kubectl -n elis-group1 scale deploy/group1-api --replicas=2
```

To restore a given date, add `-D 2026-12-10` to the `repozo -R` command. Then resend the
gateways' messages received since that date (`resend --since`, [07-operations.md](07-operations.md)).

Practise this on a copy of a group every three months.

## 7. Monitoring

- External probe on `https://<group host>/<site>/@@API/senaite/v1/version` for **every lab
  site**: alert after 5 minutes of failure.
- Collect the pod logs (Loki, Elasticsearch or the cloud provider's logging). Alert on
  `ConflictError` bursts, on `no match found for ids` (results that did not find their sample)
  and on import errors.
- Alert when a lab sends no instrument result during its working hours: its gateway is down.
- Watch the ZEO volume: alert at 70 % full.

## 8. Load test before go-live

On a test group with copies of real configuration:

1. 10 to 15 browsers (or a tool like k6 or Locust) navigating sample lists and opening samples.
2. Several gateways replaying captured messages in a loop (`resend`), at the rhythm of the busiest
   lab multiplied by the number of labs.
3. A series of report publications.

Watch page times, pod CPU and memory (`kubectl top pods`), and ZEO CPU. Adjust `replicas`,
`resources` and `instances.common.zodbCacheSize` in the values file.

## Settings reference

All settings are in [`values.yaml`](../deploy/helm/elis-group/values.yaml), with comments.
The ones you will touch most:

| Setting | Default | When to change |
| --- | --- | --- |
| `instances.ui.autoscaling.maxReplicas` | 8 | more labs or users in the group |
| `instances.common.zodbCacheSize` | 50000 | raise if memory allows and pages are slow on first access |
| `instances.common.threads` | 2 | keep at 2 (Python 2.7 runs one thread at a time) |
| `zeo.storage.size` | 100Gi | grows with years of data; the volume can be expanded |
| `ingress.apiPaths` | push API | add the report publication path to move PDF generation to the api pool |
| `ingress.blockAdmin` | true | keep true |

About `blockAdmin`: it refuses, at any depth, the Zope management screens (`manage`,
`manage_main`, `manage_workspace`...), site creation and the root `acl_users`. It is a list:
it keeps these screens off the internet but is not the security itself. The protection is Zope's
permissions: keep the Zope `admin` password in the password manager only, and give lab staff no
`Manager` role. Bika's own pages `manage_results` and `manage_analyses`, and the sites' login
redirect through `acl_users`, must stay reachable: do not replace the list by a generic
`manage_*` rule.
