#!/usr/bin/env bash
# Het netwerk met evenveel data als de beslisbomen (35 % van de rijen van de kenmerken), na N2 (21 december 2026).
# Vanuit backend:
#   bash tools/netwerk_meer.sh
# In de map <data>/onderzoek/netwerk35: de leerdata (2 processen), samenvoegen, de beslisbomen op dezelfde rijen, dan
# het netwerk met steeds één jaar apart (J3, J1, J2; hetzelfde netwerk en 6 rondes, zoals in N2), en na elk jaar de
# netwerken van N2 (10 % van de rijen) op dezelfde toetsrijen. De stand in netwerk35/stand.txt. Wat klaar is, wordt
# overgeslagen: na een onderbreking gaat het verder waar het was (een jaar dat half geleerd was, begint opnieuw).
cd "$(dirname "$0")/.." || exit 1
export PYTHONIOENCODING=utf-8 REGEN_NETWERK=netwerk35
D=data/onderzoek/netwerk35
LOG=$D/meer.log
mkdir -p "$D"
echo "$(date '+%F %H:%M') start" >> "$LOG"
if [ ! -f "$D/rijen.npz" ]; then
  python -I tools/nowcast_netwerk.py leerdata --deel 0.35 --processen 2 >> "$LOG" 2>&1 || { echo "leerdata mislukt" >> "$LOG"; exit 1; }
  python -I tools/nowcast_netwerk.py samen >> "$LOG" 2>&1 || { echo "samen mislukt" >> "$LOG"; exit 1; }
fi
[ -f "$D/bomen.npz" ] || python -I tools/nowcast_netwerk.py bomen >> "$LOG" 2>&1 || { echo "bomen mislukt" >> "$LOG"; exit 1; }
for test in J3 J1 J2; do
  if [ -f "$D/voorspelling_$test.npz" ]; then echo "$(date '+%F %H:%M') $test: al klaar" >> "$LOG"; continue; fi
  echo "$(date '+%F %H:%M') leren: $test" >> "$LOG"
  python -I tools/nowcast_netwerk.py leer --test "$test" --rondes 6 >> "$LOG" 2>&1 || echo "$(date '+%F %H:%M') $test mislukt" >> "$LOG"
  python -I tools/nowcast_netwerk.py klein --van netwerk >> "$LOG" 2>&1
  python -I tools/nowcast_netwerk.py stand > /dev/null 2>> "$LOG"
done
echo "$(date '+%F %H:%M') klaar" >> "$LOG"
