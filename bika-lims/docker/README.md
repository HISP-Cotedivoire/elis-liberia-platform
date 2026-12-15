# Bika LIMS (Ingwe 4.2.1) pour le projet LIS Liberia

> Team documentation (English): [docs/](../../docs/) — server installation in `docs/02-online-server.md`, lab configuration in `docs/03-lab-setup.md`.

Image **officielle** `bikalims/bikalims:v4.2.1` (Bika LIMS 4, SENAITE 2.x, Python 2.7 /
Plone 5.2), sans modification. Au démarrage, les instances installent deux add-ons depuis
GitHub (variables `ADDONS` et `SOURCES` de `docker-compose.yml`) :

- **senaite.lis2a** : reçoit les résultats poussés par `senaite-astm-server`
  (dossier `../../middlewares/senaite-astm`, `PROTOCOLS=astm`) ;
- **liberia.lis** (https://github.com/HISP-Cotedivoire/liberia.lis), l'add-on du projet :
  interprètes ASTM et HL7 des automates, import HL7 `liberia.lis.hl7.import`, correctifs,
  panneau Site Setup > *eLIS analyzers* et journal des imports. Version choisie par
  `LIBERIA_LIS_REV` dans `.env` (`v2.2.0` par défaut).

senaite.jsonapi (route `/push`) est déjà fourni par Ingwe.

## Démarrage

```bash
cp .env.example .env          # définir BIKA_ADMIN_PASSWORD
mkdir -p data
set -a; . ./.env; set +a
docker compose up -d
```

Le premier démarrage prend environ 10 minutes (buildout télécharge les add-ons ; accès à
`github.com` nécessaire). Bika LIMS : http://localhost:8081/bikalims (compte `admin`, mot de
passe de `.env`, appliqué seulement à la création du site : le changer ensuite dans Bika).

Puis, dans chaque site : Site Setup > Add-ons > **eLIS Liberia analyzers** > Install.

Vérifier l'API : `curl -u admin:<mdp> http://localhost:8081/bikalims/@@API/senaite/v1/version`

## Changer de version de liberia.lis

```bash
# .env : LIBERIA_LIS_REV=v2.3.0
set -a; . ./.env; set +a
docker compose up -d --force-recreate instance1 instance2
```

Les conteneurs écrivent leur configuration à leur création : un simple redémarrage ne
change pas la version. Ajouter un automate : voir `docs/05-interpreters.md` (le travail se
fait dans le dépôt liberia.lis).

## Kubernetes

`prod/Dockerfile` construit, à partir de la même image officielle, une image où les add-ons
sont déjà installés (pas de buildout ni de GitHub au démarrage des pods) : voir
`docs/08-kubernetes.md`.

## Non inclus

- **senaite.queue** : sa seule version publiée (1.x) exige `senaite.lims < 1.4` et n'est pas compatible SENAITE 2.x.
  Les imports se font donc dans une transaction à la réception de chaque message.
