#!/usr/bin/env bash
# Stap N2 van het neurale netwerk in één keer, na N1 (nowcast_netwerk.py leerdata). Vanuit backend:
#   bash tools/netwerk_n2.sh
# Voegt de leerdata samen, laat de beslisbomen op dezelfde rijen rekenen, en leert dan het netwerk met steeds één
# jaar apart: eerst J3 (beide varianten, zodat er vroeg een antwoord is), dan J1 en J2. Na elk jaar een nieuwe
# stand in <data>/onderzoek/netwerk/stand.txt. Wat al klaar is (voorspelling_*.npz), wordt overgeslagen: na een
# onderbreking gaat het verder waar het was.
cd "$(dirname "$0")/.." || exit 1
export PYTHONIOENCODING=utf-8
D=data/onderzoek/netwerk
LOG=$D/n2.log
mkdir -p "$D"
echo "$(date '+%F %H:%M') start" >> "$LOG"
[ -f "$D/rijen.npz" ] || python -I tools/nowcast_netwerk.py samen >> "$LOG" 2>&1 || { echo "samen mislukt" >> "$LOG"; exit 1; }
[ -f "$D/bomen.npz" ] || python -I tools/nowcast_netwerk.py bomen >> "$LOG" 2>&1 || { echo "bomen mislukt" >> "$LOG"; exit 1; }
for job in "beeld J3" "alles J3" "beeld J1" "beeld J2" "alles J1" "alles J2"; do
  set -- $job
  if [ "$1" = beeld ]; then out=$D/voorspelling_$2.npz; else out=$D/voorspelling_$1_$2.npz; fi
  if [ -f "$out" ]; then echo "$(date '+%F %H:%M') $job: al klaar" >> "$LOG"; continue; fi
  echo "$(date '+%F %H:%M') leren: $job" >> "$LOG"
  python -I tools/nowcast_netwerk.py leer --test "$2" --variant "$1" --rondes 6 >> "$LOG" 2>&1 \
    || echo "$(date '+%F %H:%M') $job mislukt" >> "$LOG"
  python -I tools/nowcast_netwerk.py stand > /dev/null 2>> "$LOG"
done
echo "$(date '+%F %H:%M') klaar" >> "$LOG"
