#!/bin/bash
# Het toernooi verder na een pauze (18 december 2026): eerst de kenmerken van versie 3 voor de bevestigingsdagen
# afmaken, met twee rekenaars van twee kanten (elk twee processen; meer past niet in 16 GB naast elkaar), daarna ronde 2
# en de stand. Hervat altijd waar het gebleven was: klare dagen en klare configuraties worden overgeslagen.
#
#     bash backend/tools/toernooi_verder.sh
#
# Pauzeren: de python-processen van de rekenaars of van ronde 2 beëindigen (taskkill //PID <pid> //T //F). Een dag
# wordt pas onder zijn eigen naam bewaard als hij af is, dus er blijft niets half achter dat meetelt.
set -u
cd "$(dirname "$0")/.."
export REGEN_EXTRA=nowcast_extra_a,nowcast_extra_b,nowcast_extra_c REGEN_KENMERKEN_VERSIE=v3
KLOG=data/onderzoek/kenmerken
TLOG=data/onderzoek/fasec/toernooi

DAYS=$(python -X utf8 tools/nowcast_toernooi.py bevdagen)
if [ -n "$DAYS" ]; then
  echo "$(date +%H:%M) kenmerken: $(echo $DAYS | wc -w) bevestigingsdagen te gaan"
  python -u -X utf8 tools/nowcast_kenmerken.py reken $DAYS --processen 2 >> $KLOG/reken-v3-bev-a.log 2>&1 &
  REGEN_ACHTERSTEVOREN=1 python -u -X utf8 tools/nowcast_kenmerken.py reken $DAYS --processen 2 >> $KLOG/reken-v3-bev-b.log 2>&1 &
  wait
fi
if [ -n "$(python -X utf8 tools/nowcast_toernooi.py bevdagen)" ]; then
  echo "$(date +%H:%M) er ontbreken nog bevestigingsdagen (zie $KLOG/reken-v3-bev-*.log); ronde 2 start niet"
  exit 1
fi

echo "$(date +%H:%M) kenmerken klaar; ronde 2 start"
python -u -X utf8 tools/nowcast_toernooi.py ronde2 >> $TLOG/ronde2_v3.log 2>&1
echo "$(date +%H:%M) ronde 2 klaar (exit $?)"
python -X utf8 tools/nowcast_toernooi.py stand --ronde 2 > $TLOG/stand_ronde2.txt 2>&1
cat $TLOG/stand_ronde2.txt
