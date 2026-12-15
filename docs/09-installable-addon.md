# 09 - liberia.lis as an installable add-on

**Audience:** developer, system administrator.

Until version 1.1, `liberia.lis` was baked into a project image (`bikalims-liberia`,
built from `bika-lims/docker/Dockerfile`), and its fixes acted on every site of the server.
From version 2.0 it is a standard Bika add-on:

| | 1.1 (project image) | 2.0 (add-on) |
|---|---|---|
| Image | `bikalims-liberia`, rebuilt for each change | official `bikalims/bikalims` |
| Code | copied into the image | cloned with Git at container start (`ADDONS` + `SOURCES`) |
| Per site | always on, every site | **Install / Uninstall** in Site Setup > Add-ons |
| Fixes and interpreters | whole server | only in sites where it is installed |
| Settings | none | Site Setup > *eLIS analyzers*: lab code, analyzers in use, import log |
| Versions | image tag | Git tag of the add-on (`rev=v2.0.0`) + GenericSetup upgrade steps |

The add-on lives in its own repository, **liberia.lis** (README there: install, settings,
new version, uninstall). This repository keeps the documentation and the deployment.

## How it works

- `setup.py` declares a `z3c.autoinclude` entry point: Plone loads the ZCML by itself,
  no `ZCML` variable needed.
- The default profile (`profiles/default`) registers a **browser layer**, the settings
  (registry, prefix `liberia_lis`) and the Site Setup panel. The profile id is
  `liberia_lis:default`, after the Python package.
- The patches are loaded for the whole server, but each patched function first asks
  `liberia_lis.site.is_installed()` (is the layer registered in the current site?). If not,
  it calls the original function of senaite.lis2a / bika.coa.
- `senaite.lis2a` lists the interpreters through `get_interpreters()`; the add-on filters
  that list: its own interpreters are hidden where it is not installed, and only the
  ticked analyzers remain where it is.
- The HL7 consumer refuses the message in a site without the add-on ("install it from
  Site Setup > Add-ons"): the gateway keeps it in its archive and can resend it later.
- Import log: an `OOBTree` in the site annotations, one entry per sample of each message.

## Test done on this Mac (14 December 2026)

First on a third instance (port 8083) next to the old ones, then for the whole Mac set-up
(see the switch-over below). The first start runs buildout (Git clone of senaite.lis2a and
liberia.lis): about 7 to 9 minutes here.

| Check on site `/addon` (port 8083) | Result |
|---|---|
| Add-on listed in Site Setup > Add-ons, installed with one click | OK |
| Panel *eLIS analyzers* in Site Setup; 11 analyzers ticked at install | OK |
| Lab code and analyzer list saved from the panel | OK |
| Hitachi (ASTM) and HemoScreen (HL7) results imported | OK, 3/3 and 5/5 |
| Abbott ARCHITECT unticked: message refused, nothing imported | OK |
| Import log shows the two imports (analyzer, sample, n/total, user) | OK |
| Site without the add-on (`/demo` through port 8083): nothing imported, ASTM and HL7 | OK |
| Uninstall: no import, settings and panel gone (404) | OK |
| Reinstall | OK (the add-on is installed on `/addon` now) |

## Switch-over

**Done on this Mac (14 December 2026):** `bika-lims/docker/docker-compose.yml` now runs the
official image for ZEO and both instances, with `ADDONS` and `SOURCES`; the add-on is
cloned from GitHub (`https://github.com/HISP-Cotedivoire/liberia.lis`, public, since
15 December 2026, tags `v2.0.0` to `v2.2.0`; version chosen by `LIBERIA_LIS_REV` in
`.env`, `v2.2.0` by default). The add-on is installed in
`/bikalims`, `/jfk`, `/demo` and `/addon`, all 11 analyzers ticked; both gateways import
again (checked on `/demo`: Sysmex, 21/21). The database was copied first to
`backups/data-backup-20261214-1657`.

Still to do:

1. On the servers: access to `github.com` at startup (the repository is public, no token).
2. In each lab site: untick, in Site Setup > *eLIS analyzers*, the analyzers that lab does
   not have; new sites: Site Setup > Add-ons > *eLIS Liberia analyzers* > Install.
3. Kubernetes (doc 08): two options.
   - Keep the production image of `prod/`, built FROM the official image, with the add-on
     installed by buildout at build time. This is recommended: pods start in minutes and
     never depend on GitHub at startup.
   - Use the official image + `ADDONS` in the chart. This is simpler, but every pod runs
     buildout and clones from GitHub at each start.
4. Once all sites are switched: remove `bika-lims/docker/Dockerfile`, `buildout-lis.cfg`
   and `addons/liberia.lis` from this repository, and update the paths in docs 01, 03 and 05.

## Known limit

The Add-ons panel shows `(liberia_lis )` without a version number: Plone looks up the
version under the package name `liberia_lis`, while the distribution is `liberia.lis`. It is
cosmetic only. The version is in `setup.py` and in `CHANGES.md`.
