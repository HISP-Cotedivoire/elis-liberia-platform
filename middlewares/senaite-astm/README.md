# Passerelle automates → Bika LIMS (senaite.astm)

> Procédure complète pour l'équipe terrain (anglais) :
> [docs/04-gateway-install.md](../../docs/04-gateway-install.md).

La passerelle reçoit les résultats des automates d'un laboratoire et les envoie au site
Bika de ce laboratoire. Elle s'installe sur un PC du laboratoire, sur le même réseau que
les automates. Un seul conteneur gère les deux protocoles, grâce au paquet
[senaite.astm](https://github.com/senaite/senaite.astm) :

| Protocole | Serveur | Port par défaut | Module d'import dans Bika |
| --- | --- | --- | --- |
| ASTM E1381/E1394 (TCP ou série) | `senaite-astm-server` | 4010 | `senaite.lis2a.import` (add-on senaite.lis2a) |
| HL7 v2 sur MLLP (TCP) | `senaite-hl7-server` | 2575 | `liberia.lis.hl7.import` (add-on liberia.lis) |

La passerelle ne fait que transmettre les messages. La lecture des résultats se fait
dans Bika, par les interprètes de l'add-on
[liberia.lis](https://github.com/HISP-Cotedivoire/liberia.lis) :
`src/liberia_lis/interpreters/` (ASTM) et `src/liberia_lis/hl7_interpreters/` (HL7).
Un nouvel automate ne demande donc aucun changement ici.

## Prérequis côté Bika

Dans le site Bika du laboratoire (par exemple `elis.health.gov.lr/jfk`) :

- les add-ons **senaite.lis2a** et **liberia.lis** sont installés
  ([docs/03-lab-setup.md](../../docs/03-lab-setup.md)) ;
- un compte dédié à la passerelle existe, par exemple `gateway-jfk` ;
- dans Configuration du site > **eLIS analyzers**, les automates du laboratoire sont
  cochés.

## Installation

```bash
git clone https://github.com/HISP-Cotedivoire/elis-liberia-platform.git /opt/elis
cd /opt/elis/middlewares/senaite-astm
cp .env.example .env && chmod 600 .env
nano .env                      # protocoles, ports, adresse et compte Bika
docker compose up -d --build
docker compose logs -f
docker compose ps              # STATUS doit indiquer "healthy"
```

Sans internet sur place, construire l'image au bureau puis la copier sur clé USB
(`docker save senaite-astm-passerelle:2.x`) : voir la doc 04, étape 3.

## Réglages (`.env`)

| Variable | Exemple | Rôle |
| --- | --- | --- |
| `PROTOCOLS` | `astm`, `hl7` ou `astm,hl7` | serveurs à démarrer |
| `SENAITE_SCHEME` | `https` | |
| `SENAITE_HOST` | `elis.health.gov.lr/jfk` | serveur **et** identifiant du site, sans `https://` ni `/` final |
| `SENAITE_USER` / `SENAITE_PASSWORD` | `gateway-jfk` / … | compte de la passerelle dans Bika |
| `ASTM_PORT` / `HL7_PORT` | `4010` / `2575` | ports d'écoute, publiés par `docker-compose.yml` |
| `SERIAL_DEVICES` | `/dev/ttyUSB0:9600,/dev/ttyUSB1:19200` | automates ASTM en RS-232 (un pont socat par port) |
| `PUSH_RETRIES` / `PUSH_DELAY` | `10` / `30` | nouvelles tentatives d'envoi à Bika (5 min par défaut) |
| `VERBOSE_LOGS` | `false` | journaux détaillés |
| `ASTM_CONSUMER`, `HL7_CONSUMER`, `ASTM_FORMAT`, `HL7_FORMAT` | | à laisser tels quels |

Le mot de passe ne se met que dans `.env`, qui n'est jamais versionné.

Avec `SENAITE_HOST` vide, la passerelle fonctionne en **capture seule** : elle accuse
réception et archive les messages sans rien envoyer à Bika. C'est le mode à utiliser
pour récupérer de vrais messages et écrire l'interprète d'un nouvel automate
([docs/05-interpreters.md](../../docs/05-interpreters.md)).

## Réglages sur les automates

- ASTM ou HL7 en réseau : mode client, IP de la passerelle, port `ASTM_PORT` ou `HL7_PORT`.
- ASTM en série : brancher l'adaptateur USB-série, décommenter le port dans `devices`
  (`docker-compose.yml`) et le déclarer dans `SERIAL_DEVICES`.

## Tests sans automate

```bash
docker compose exec passerelle senaite-astm-simulator -p 4010 \
  -i /opt/senaite.astm/src/senaite/astm/tests/data/cobas_c111.txt
docker compose exec passerelle senaite-hl7-simulator -p 2575 \
  -i /opt/senaite.astm/src/senaite/astm/tests/data/hl7/hemoscreen_fresh_blood.hl7
```

## Messages archivés et renvoi

Tous les messages reçus sont gardés dans le volume `/data` :

- `messages/astm/`, `messages/hl7/` : messages bruts, un fichier par message ;
- `logs/` : journaux des deux serveurs (aussi visibles avec `docker compose logs`).

L'automate reçoit son accusé de réception dès que la passerelle a le message, que l'envoi
à Bika réussisse ou non. Après une coupure d'internet, ou une fois l'interprète manquant
ajouté, on renvoie les messages archivés :

```bash
docker compose exec passerelle resend --since 2026-12-10            # depuis une date
docker compose exec passerelle resend /data/messages/astm/<fichier>  # un seul message
docker compose exec passerelle resend --since 2026-12-10 --dry-run  # vérifier sans envoyer
```

Bika ne crée pas de doublon : une analyse qui a déjà un résultat est ignorée. `OK` veut
dire que Bika a reçu le message ; les résultats importés, et les erreurs, se lisent dans
le journal d'import du site (`@@liberia-lis-imports`). Depuis liberia.lis 2.2.0, les
erreurs d'import peuvent aussi être envoyées par e-mail (Configuration du site >
**eLIS analyzers**, `@@liberia-lis-settings`).

## Fonctionnement

- `entrypoint.sh` démarre les serveurs choisis dans `PROTOCOLS`. Si l'un d'eux s'arrête,
  le conteneur s'arrête et Docker le relance (`restart: unless-stopped`).
- Au démarrage, chaque serveur vérifie qu'il peut se connecter à Bika et s'arrête sinon :
  une mauvaise adresse ou un mauvais mot de passe fait redémarrer le conteneur en boucle.
- `healthcheck.py` vérifie que chaque protocole activé écoute.
- `resend.sh` est installé dans l'image sous le nom `resend`.
- `patches/apply_patches.py` corrige senaite.astm à la construction de l'image : les
  champs envoyés en trop par certains automates (Beckman DxH 500/520) sont ignorés au
  lieu de faire rejeter le message entier.
- Le conteneur tourne sous un utilisateur non root (`passerelle`, groupe `dialout` pour
  les ports série).

## Version de senaite.astm

L'image clone senaite.astm à la référence `SENAITE_ASTM_REF` de `docker-compose.yml`
(`2.x` aujourd'hui). Pour la figer, mettre un tag ou un commit testé, puis reconstruire :

```bash
docker compose up -d --build
```

Si la construction échoue sur `apply_patches.py`, le code de senaite.astm a changé et le
correctif est à revoir.
