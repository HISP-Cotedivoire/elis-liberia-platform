#!/bin/bash
# Resend archived messages to Bika LIMS (after an internet outage, or once a missing
# interpreter has been added). Uses the same Bika address and account as the gateway (.env).
#   resend /data/messages/astm/2026-12-10_14:08:56.894136.txt [...]
#   resend --since 2026-12-10            all messages archived on or after that day
#   add --dry-run to check the messages without sending anything
set -euo pipefail

if [ -z "${SENAITE_HOST:-}" ]; then
  echo "SENAITE_HOST is empty (capture-only mode): nothing to send to" >&2
  exit 1
fi
ENC_USER=$(python -c "import os,urllib.parse;print(urllib.parse.quote(os.environ['SENAITE_USER'],safe=''))")
ENC_PASS=$(python -c "import os,urllib.parse;print(urllib.parse.quote(os.environ['SENAITE_PASSWORD'],safe=''))")
URL="${SENAITE_SCHEME:-https}://${ENC_USER}:${ENC_PASS}@${SENAITE_HOST}"

DRY=()
FILES=()
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=(--dry-run) ;;
    --since)
      shift
      for f in /data/messages/astm/* /data/messages/hl7/*; do
        [ -f "$f" ] || continue
        day=$(basename "$f" | cut -c1-10)
        [[ "$day" > "$1" || "$day" == "$1" ]] && FILES+=("$f")
      done ;;
    *) FILES+=("$1") ;;
  esac
  shift
done
[ ${#FILES[@]} -gt 0 ] || { echo "No message to send" >&2; exit 1; }

ok=0; ko=0
for f in "${FILES[@]}"; do
  if [[ "$f" == *.hl7 ]]; then
    args=(-c "${HL7_CONSUMER:-liberia.lis.hl7.import}")
  else
    args=(-c "${ASTM_CONSUMER:-senaite.lis2a.import}" -m "${ASTM_FORMAT:-lis2a}")
  fi
  if senaite-astm-send -i "$f" -u "$URL" "${args[@]}" -r 3 -d 10 "${DRY[@]}"; then
    echo "OK  $f"; ok=$((ok+1))
  else
    echo "KO  $f"; ko=$((ko+1))
  fi
done
if [ ${#DRY[@]} -gt 0 ]; then
  echo "$ok checked, $ko failed (dry run: nothing sent)"
else
  echo "$ok delivered to Bika, $ko failed (check the Bika log for what was imported)"
fi
[ "$ko" -eq 0 ]
