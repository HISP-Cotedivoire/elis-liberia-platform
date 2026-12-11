# Passerelle automates -> Bika LIMS, basée sur senaite.astm
# Un seul paquet fournit les deux serveurs : senaite-astm-server (ASTM) et senaite-hl7-server (HL7/MLLP).
# Le protocole (ou les deux) se choisit au démarrage avec PROTOCOLS=astm | hl7 | astm,hl7
FROM python:3.12-slim

# Version de senaite.astm : branche, tag ou commit (à figer en production)
ARG SENAITE_ASTM_REF=2.x

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# git pour récupérer le code, socat pour les automates en liaison série
RUN apt-get update \
 && apt-get install -y --no-install-recommends git socat \
 && rm -rf /var/lib/apt/lists/*

# ASTUCE : installation obligatoirement en mode éditable (-e), comme le dit le README.
# src/senaite/ n'a pas de __init__.py : un "pip install ." classique n'installe pas le code
# ("ModuleNotFoundError: No module named 'senaite'").
# Correctifs locaux (voir patches/apply_patches.py)
COPY patches /tmp/patches
RUN git clone --depth 1 --branch "${SENAITE_ASTM_REF}" \
      https://github.com/senaite/senaite.astm.git /opt/senaite.astm \
 && python /tmp/patches/apply_patches.py /opt/senaite.astm \
 && pip install -e /opt/senaite.astm \
 && senaite-astm-server --help > /dev/null \
 && senaite-hl7-server --help > /dev/null

# Utilisateur non root (groupe dialout pour les ports série) + dossiers persistants
RUN useradd --system --uid 1000 --home /data --groups dialout passerelle \
 && mkdir -p /data/messages/astm /data/messages/hl7 /data/logs \
 && chown -R passerelle:passerelle /data

COPY --chmod=755 entrypoint.sh /usr/local/bin/entrypoint.sh
COPY --chmod=755 healthcheck.py /usr/local/bin/healthcheck.py
COPY --chmod=755 resend.sh /usr/local/bin/resend

USER passerelle
WORKDIR /data
VOLUME ["/data"]
EXPOSE 4010 2575

# Santé : chaque protocole activé doit écouter
HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
  CMD python /usr/local/bin/healthcheck.py || exit 1

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
