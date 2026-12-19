#!/bin/bash
# Ronde 4 van het toernooi (19 december 2026): de finalist (versie 2 plus de groepen A en B, trager leren) naast het
# huidige model op dezelfde gegevens van versie 3. Eerst de kiesdagen van 2026 (die hebben alleen de modellen op alle
# jaren nodig), dan de kaart (die heeft per jaar het model nodig dat dat jaar niet zag).
#
#     bash backend/tools/toernooi_ronde4.sh
#
# Hervat waar het gebleven was: klare modellen en klare stappen worden overgeslagen. Pauzeren: de python-processen
# beëindigen (taskkill //PID <pid> //T //F). Een model telt pas als klaar als zijn beschrijving (model_<tag>.json) er
# staat, en die wordt als laatste geschreven.
set -u
cd "$(dirname "$0")/.."
export REGEN_EXTRA=nowcast_extra_a,nowcast_extra_b REGEN_KENMERKEN_VERSIE=v3
F=data/onderzoek/fasec
LOG=$F/toernooi/ronde4.log
run() { python -u -X utf8 tools/nowcast_fasec.py "$@" --ronde4 >> $LOG 2>&1; }

echo "$(date +%H:%M) ronde 4: modellen op alle jaren"
run eind --jaren alle || { echo "$(date +%H:%M) leren mislukt, zie $LOG"; exit 1; }
if [ ! -f $F/stations2026_ronde4.txt ]; then
  echo "$(date +%H:%M) de kiesdagen van 2026"
  run stations2026 --processen 4 || { echo "$(date +%H:%M) 2026 mislukt, zie $LOG"; exit 1; }
fi
run drempel2026
echo "$(date +%H:%M) 2026 klaar"
cat $F/stations2026_ronde4.txt $F/drempel2026_ronde4.txt

echo "$(date +%H:%M) modellen met steeds een jaar apart"
run eind --jaren zonder || { echo "$(date +%H:%M) leren mislukt, zie $LOG"; exit 1; }
if [ ! -f $F/kaart_ronde4.txt ]; then
  echo "$(date +%H:%M) de kaart"
  run kaart --processen 4 || { echo "$(date +%H:%M) kaart mislukt, zie $LOG"; exit 1; }
fi
echo "$(date +%H:%M) ronde 4 klaar"
cat $F/kaart_ronde4.txt
