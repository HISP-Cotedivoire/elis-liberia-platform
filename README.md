# eLIS Liberia platform: Bika LIMS with instrument interfacing

Repository: <https://github.com/HISP-Cotedivoire/elis-liberia-platform>

This repository holds everything needed to run the eLIS (electronic Laboratory
Information System) for Liberian laboratories:

- the **Bika LIMS server** (official Bika LIMS 4 "Ingwe" image, built on SENAITE 2.x, plus
  the project's add-on [liberia.lis](https://github.com/HISP-Cotedivoire/liberia.lis)), to
  run **online** with Docker Compose or Kubernetes, with one Bika site per laboratory;
- an **instrument gateway** to install on a PC **in each laboratory**: it receives results
  from the analyzers (ASTM or HL7) and sends them to the lab's Bika site over HTTPS;
- the **documentation** for the team: installation, lab configuration, daily use and
  maintenance.

The same server image and the same gateway image serve every laboratory. Nothing in the
code is specific to one lab: each lab is configured by hand in its own Bika site,
following [docs/03-lab-setup.md](docs/03-lab-setup.md).

```
 Laboratory (one per site)                         Online server
 ┌──────────────────────────────┐                  ┌──────────────────────────────────┐
 │ Analyzers ── LAN ──> Gateway │ ── HTTPS ──────> │ Reverse proxy (HTTPS)            │
 │ (Sysmex, DxH,   ASTM / HL7   │  internet        │   └─> Bika LIMS (instances + ZEO)│
 │  cobas, ...)     PC + Docker │                  │        /jfk  /jfd  /redemption ...│
 └──────────────────────────────┘                  └──────────────────────────────────┘
        Lab staff use Bika in a web browser ─────────────────────^
```

## Documentation

| Guide | For whom |
| --- | --- |
| [01 - Architecture and concepts](docs/01-architecture.md) | everyone, read first |
| [02 - Install the online server](docs/02-online-server.md) | system administrator |
| [03 - Configure a laboratory in Bika](docs/03-lab-setup.md) | eLIS administrator |
| [04 - Install the gateway in a laboratory](docs/04-gateway-install.md) | field technician |
| [05 - Add or update an instrument interpreter](docs/05-interpreters.md) | eLIS administrator / developer |
| [06 - Daily use of Bika](docs/06-daily-use.md) | lab staff, trainers |
| [07 - Operations: backups, updates, troubleshooting](docs/07-operations.md) | system administrator |
| [08 - Production on Kubernetes (30+ labs)](docs/08-kubernetes.md) | system administrator |
| [09 - liberia.lis as an installable add-on](docs/09-installable-addon.md) | developer, system administrator |
| [Supported instruments](docs/instruments.md) | everyone |
| [Deployment checklist for a new laboratory](docs/checklist-new-lab.md) | team lead |

## Repository layout

```
bika-lims/docker/                 Bika LIMS server: official image + add-ons (docker-compose.yml)
middlewares/senaite-astm/         instrument gateway image (ASTM + HL7 servers)
deploy/helm/elis-group/           Helm chart: one group of labs (ZEO, Bika pods, ingress, backups)
docs/                             team documentation
```

The Bika add-on of the project, **liberia.lis** (interpreters, HL7 import, fixes, settings
panel, import log, standard analyses in `reference/`, interpreter tool in `outils/`), has its
own repository: <https://github.com/HISP-Cotedivoire/liberia.lis>. Bika itself is never modified: the
servers run the official `bikalims/bikalims` image and install the add-on
([09-installable-addon.md](docs/09-installable-addon.md)).

## Secrets

Passwords live only in `.env` files on the machines that use them (see `.env.example`
in each folder). `.env` files and the Bika database (`bika-lims/docker/data/`) are never
committed: `.gitignore` excludes them. Never paste a password into an issue, a commit or a
document of this repository.
