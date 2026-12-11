# Image Bika LIMS (Ingwe 4.2.1, bâtie sur SENAITE 2.x) + modules du projet LIS Liberia :
#   - senaite.lis2a : import des résultats d'automates poussés par senaite.astm
#   - liberia.lis   : module local qui porte les interprètes JSON des automates
#
# L'image Ingwe est en Python 2.7 / Plone 5.2 : on étend la configuration buildout existante
# au lieu de réinstaller avec pip.
ARG INGWE_VERSION=v4.2.1
FROM bikalims/bikalims:${INGWE_VERSION}

# Commit de senaite.lis2a (branche 2.x, compatible SENAITE 2.x jusqu'à core#2567)
ARG SENAITE_LIS2A_REV=45b08eb383999be71c7042362e65ee0fd6ae57e0

WORKDIR /home/senaite/senaitelims

# Module local des interprètes + surcouche buildout
COPY addons/ /home/senaite/senaitelims/addons/
COPY buildout-lis.cfg /home/senaite/senaitelims/

# ASTUCE : le buildout.cfg d'Ingwe est renommé et notre fichier prend sa place en l'étendant.
# Le custom.cfg généré au démarrage par docker-initialize.py fait "extends = buildout.cfg" :
# nos modules restent donc présents même quand le conteneur relance buildout au démarrage.
# Le build tourne en root alors que les dépôts git de src/ appartiennent à senaite :
# sans safe.directory, git refuse d'y travailler et mr.developer échoue.
RUN git config --global --add safe.directory '*' \
 && mv buildout.cfg buildout-ingwe.cfg \
 && sed "s/@SENAITE_LIS2A_REV@/${SENAITE_LIS2A_REV}/" buildout-lis.cfg > buildout.cfg \
 && rm buildout-lis.cfg \
 && buildout -N \
 && grep -q "senaite.lis2a" bin/instance \
 && grep -q "liberia.lis" bin/instance \
 && echo "senaite.lis2a et liberia.lis presents dans bin/instance" \
 && chown -R senaite:senaite /home/senaite /data \
 && rm -rf /home/senaite/buildout-cache

LABEL org.opencontainers.image.title="bikalims-liberia" \
      org.opencontainers.image.description="Ingwe (Bika LIMS 4) + senaite.lis2a + interpretes automates"
