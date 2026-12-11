# Bika LIMS (Ingwe 4.2.1) pour le projet LIS Liberia

> Team documentation (English): [docs/](../../docs/) — server installation in `docs/02-online-server.md`, lab configuration in `docs/03-lab-setup.md`.

Image construite au-dessus de l'image officielle `bikalims/bikalims:v4.2.1`
(Bika LIMS 4, SENAITE 2.x, Python 2.7 / Plone 5.2), avec :

- **senaite.lis2a** : reçoit les résultats poussés par `senaite-astm-server` (dossier `../../middlewares/senaite-astm`, `PROTOCOLS=astm`)
- **liberia.lis** : module local du projet, qui contient :
  - les interprètes ASTM des automates, lus par senaite.lis2a (`addons/liberia.lis/src/liberia_lis/interpreters/`) ;
  - le module d'import HL7 `liberia.lis.hl7.import`, qui reçoit les messages de `senaite-hl7-server`
    (même dossier, `PROTOCOLS=hl7`), avec ses interprètes (`addons/liberia.lis/src/liberia_lis/hl7_interpreters/`).
    Il réutilise la fonction d'import de senaite.lis2a : même règle que pour l'ASTM.

senaite.jsonapi (route `/push`) est déjà fourni par Ingwe.

## Démarrage

```bash
cp .env.example .env          # définir BIKA_ADMIN_PASSWORD
mkdir -p data
docker compose build
docker compose up -d
```

Bika LIMS : http://localhost:8081/bikalims (compte `admin`, mot de passe de `.env`).
Le mot de passe ne s'applique qu'à la création du site : le changer ensuite dans Bika.

Vérifier l'API : `curl -u admin:<mdp> http://localhost:8081/bikalims/@@API/senaite/v1/version`

## Ajouter un automate

1. Capturer de vrais messages avec la passerelle (`middlewares/senaite-astm`) en capture seule (`SENAITE_HOST` vide).
2. Écrire l'interprète : `interpreters/<automate>.json` pour l'ASTM, `hl7_interpreters/<automate>.json`
   pour le HL7 (voir les modèles et les fichiers LISEZMOI.txt).
3. `docker compose build && docker compose up -d`

## Non inclus

- **senaite.queue** : sa seule version publiée (1.x) exige `senaite.lims < 1.4` et n'est pas compatible SENAITE 2.x.
  Les imports se font donc dans une transaction à la réception de chaque message.
