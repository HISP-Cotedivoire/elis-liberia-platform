#!/bin/bash
# Démarre le ou les serveurs choisis dans PROTOCOLS (astm, hl7 ou astm,hl7).
# Si l'un des serveurs s'arrête, le conteneur s'arrête aussi : Docker le relance (restart).
set -euo pipefail

PROTOCOLS="${PROTOCOLS:-astm}"
PROTOCOLS="${PROTOCOLS// /}"

ASTM_PORT="${ASTM_PORT:-4010}"
ASTM_CONSUMER="${ASTM_CONSUMER:-senaite.lis2a.import}"
ASTM_FORMAT="${ASTM_FORMAT:-lis2a}"

HL7_PORT="${HL7_PORT:-2575}"
HL7_CONSUMER="${HL7_CONSUMER:-liberia.lis.hl7.import}"
HL7_FORMAT="${HL7_FORMAT:-hl7}"

RETRIES="${PUSH_RETRIES:-10}"
DELAY="${PUSH_DELAY:-30}"
VERBOSE=()
[ "${VERBOSE_LOGS:-false}" = "true" ] && VERBOSE=(-v)

mkdir -p /data/messages/astm /data/messages/hl7 /data/logs

# URL de Bika LIMS. Sans SENAITE_HOST : capture seule (messages archivés, rien n'est envoyé).
URL=()
if [ -n "${SENAITE_HOST:-}" ]; then
  # Encode l'utilisateur et le mot de passe : un @, : ou / casserait l'URL
  ENC_USER=$(python -c "import os,urllib.parse;print(urllib.parse.quote(os.environ['SENAITE_USER'],safe=''))")
  ENC_PASS=$(python -c "import os,urllib.parse;print(urllib.parse.quote(os.environ['SENAITE_PASSWORD'],safe=''))")
  URL=(-u "${SENAITE_SCHEME:-https}://${ENC_USER}:${ENC_PASS}@${SENAITE_HOST}")
else
  echo "SENAITE_HOST vide : mode capture seule (aucun envoi a Bika LIMS)"
fi

PIDS=()
started=0

stop_all() {
  for pid in "${PIDS[@]}"; do kill "$pid" 2>/dev/null || true; done
}
trap 'stop_all; exit 0' TERM INT

if [[ ",$PROTOCOLS," == *",astm,"* ]]; then
  echo "Demarrage ASTM sur le port $ASTM_PORT"
  senaite-astm-server \
    -l 0.0.0.0 -p "$ASTM_PORT" \
    -o /data/messages/astm --logfile /data/logs/senaite-astm-server.log \
    -c "$ASTM_CONSUMER" -m "$ASTM_FORMAT" -r "$RETRIES" -d "$DELAY" \
    --admin-port "${ASTM_ADMIN_PORT:-4011}" --admin-listen 127.0.0.1 \
    "${URL[@]}" "${VERBOSE[@]}" &
  PIDS+=($!)
  started=1

  # Automates ASTM en liaison série : SERIAL_DEVICES=/dev/ttyUSB0:9600,/dev/ttyUSB1:19200
  # (ou l'ancienne forme SERIAL_DEVICE + SERIAL_BAUD). socat relie chaque port série
  # au serveur ASTM en client TCP, et se relance s'il s'arrête.
  SERIALS="${SERIAL_DEVICES:-}"
  if [ -z "$SERIALS" ] && [ -n "${SERIAL_DEVICE:-}" ]; then
    SERIALS="${SERIAL_DEVICE}:${SERIAL_BAUD:-9600}"
  fi
  if [ -n "$SERIALS" ]; then
    IFS=',' read -ra ENTRIES <<< "$SERIALS"
    for entry in "${ENTRIES[@]}"; do
      dev="${entry%%:*}"
      baud="${entry#*:}"
      [ "$baud" = "$entry" ] && baud=9600
      echo "Pont serie $dev ($baud bauds) -> ASTM port $ASTM_PORT"
      ( sleep 3
        while true; do
          socat "${dev},raw,echo=0,b${baud}" "TCP:127.0.0.1:${ASTM_PORT}" || true
          sleep 2
        done ) &
      PIDS+=($!)
    done
  fi
fi

if [[ ",$PROTOCOLS," == *",hl7,"* ]]; then
  echo "Demarrage HL7 (MLLP) sur le port $HL7_PORT"
  senaite-hl7-server \
    -l 0.0.0.0 -p "$HL7_PORT" \
    -o /data/messages/hl7 --logfile /data/logs/senaite-hl7-server.log \
    -c "$HL7_CONSUMER" -m "$HL7_FORMAT" -r "$RETRIES" -d "$DELAY" \
    "${URL[@]}" "${VERBOSE[@]}" &
  PIDS+=($!)
  started=1
fi

if [ "$started" -eq 0 ]; then
  echo "PROTOCOLS='$PROTOCOLS' invalide : utiliser astm, hl7 ou astm,hl7" >&2
  exit 1
fi

# Attend le premier processus qui s'arrête, arrête les autres et sort avec son code
set +e
wait -n
code=$?
[ "$code" -eq 0 ] && code=1   # un arrêt inattendu n'est jamais un succès
echo "Un serveur s'est arrete (code $code) : arret du conteneur" >&2
stop_all
exit "$code"
