# Passerelle automates → Bika LIMS (senaite.astm)

> Team documentation (English): [docs/04-gateway-install.md](../../docs/04-gateway-install.md). Resend archived messages: `docker compose exec passerelle resend --since <YYYY-MM-DD>`.

Un seul projet Docker pour les deux protocoles. Le paquet
[senaite.astm](https://github.com/senaite/senaite.astm) fournit les deux serveurs :

| Protocole | Serveur | Port par défaut | Module d'import dans Bika |
| --- | --- | --- | --- |
| ASTM E1381/E1394 (TCP ou série) | `senaite-astm-server` | 4010 | `senaite.lis2a.import` (senaite.lis2a) |
| HL7 v2 sur MLLP (TCP) | `senaite-hl7-server` | 2575 | `liberia.lis.hl7.import` (module local `liberia.lis`) |

À installer sur la passerelle de chaque laboratoire, sur le même réseau que les automates.

## Choisir les protocoles et les ports

Dans `.env` :

```bash
PROTOCOLS=astm          # ASTM seul
PROTOCOLS=hl7           # HL7 seul
PROTOCOLS=astm,hl7      # les deux dans le même conteneur

ASTM_PORT=4010
HL7_PORT=2575
```

`docker-compose.yml` publie les ports à partir des mêmes variables. Si un serveur
s'arrête, le conteneur s'arrête et Docker le relance (`restart: unless-stopped`).

## Démarrage

```bash
cp .env.example .env     # protocoles, ports, URL et compte Bika
docker compose up -d --build
docker compose logs -f
```

Sans `SENAITE_HOST`, la passerelle fonctionne en capture seule : elle accuse réception
et archive les messages sans rien envoyer à Bika. C'est le mode à utiliser pour récupérer
de vrais messages et écrire l'interprète d'un nouvel automate.

## Réglages sur les automates

- ASTM en réseau : mode client, IP de la passerelle, port `ASTM_PORT`.
- HL7 : mode client, IP de la passerelle, port `HL7_PORT`.
- ASTM en série : brancher l'adaptateur USB-série, déclarer le port dans `devices`
  (docker-compose.yml) et dans `.env` :
  `SERIAL_DEVICES=/dev/ttyUSB0:9600,/dev/ttyUSB1:19200` (un pont socat par port).

## Tests sans automate

```bash
docker compose exec passerelle senaite-astm-simulator -p 4010 \
  -i /opt/senaite.astm/src/senaite/astm/tests/data/cobas_c111.txt
docker compose exec passerelle senaite-hl7-simulator -p 2575 \
  -i /opt/senaite.astm/src/senaite/astm/tests/data/hl7/hemoscreen_fresh_blood.hl7
```

## Fichiers produits (volume `/data`)

- `messages/astm/`, `messages/hl7/` : messages bruts, à garder pour le rejeu.
- `logs/` : journaux des deux serveurs (aussi visibles avec `docker compose logs`).

## À savoir

- L'automate reçoit son accusé de réception dès que la passerelle a le message, que
  l'import dans Bika réussisse ou non : l'archive sert au rejeu.
- Au démarrage, chaque serveur vérifie la connexion à Bika et s'arrête s'il ne la
  trouve pas ; Docker relance alors le conteneur.
- Les interprètes des automates sont dans l'add-on Bika liberia.lis
  (https://github.com/HISP-Cotedivoire/liberia.lis) : `src/liberia_lis/interpreters/` (ASTM) et
  `src/liberia_lis/hl7_interpreters/` (HL7).
