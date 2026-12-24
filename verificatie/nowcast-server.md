# Het eigen model op de server, dagelijkse controle

De dienst `regen-nowcast` rekent sinds 24 december 2026 na elk radarbeeld de beslisbomen en het netwerk uit, zonder dat
de app het toont (stap L3 van "live zetten"). De taak `regen-nowcast-check` vult dit bestand tot 15 januari 2027: per dag
een regel onder Logboek en een nieuwe Lopende stand (altijd de laatste sectie).

**De vraag.** Draait het model op de server betrouwbaar genoeg om het in de app te tonen? Of het ook beter voorspelt, is
een andere vraag: die beantwoordt de toets van april (`nowcast/lat2.md`). Hier komt daarom geen gemeten regen aan te pas.

**Wat de controle doet** (`python -I backend/tools/nowcast_server.py controle`, alleen lezen op de server)
- Hoeveel van de 288 rondes van gisteren (UTC) er zijn, hoe lang ze duurden en welke bronnen ontbraken.
- Hoe de dienst en de server ervoor staan: herstarts, geheugen, schijf, en of de app nog snel antwoordt.
- Drie uitgiften van gisteren opnieuw op de laptop, met de bestanden van het KNMI en dezelfde bronnen: komt er hetzelfde uit?

**Voorstel voor het oordeel** (van Claude, 24 december 2026). Klaar om te tonen als over minstens 14 dagen:
- minstens 99 % van de rondes gelukt is;
- alle nagerekende uitgiften in minstens 99,5 % van de uitspraken gelijk zijn;
- de dienst niet door geheugengebrek is gestopt, en de app niet trager of onbereikbaar was door het model.

Tonen in de app is ook dan een apart besluit van Ima.

---

## Logboek

- **24 december 2026 (opzet):** de dienst draait sinds 10:09 (servertijd) in de herstelde vorm. De eerste start, een
  kwartier eerder, liep na een ronde vast op een te krappe geheugengrens; die rondes tellen niet mee.
- **24 december 2026:** eerste geplande run, in de avond. Er is nog geen hele dag van gisteren, dus het ging over
  vandaag tot 17:30 UTC: 102 van 102 rondes gelukt; de drie nagerekende uitgiften (09:05, 13:15, 17:30) gelijk aan de
  server; geen bijzonderheden. Het geheugen piekte op 1358 MB van de 1500, zonder de grens te raken.

## Lopende stand

_Bijgewerkt op 24 december 2026._

- Nog niet te zeggen of het klaar is om te tonen: er is nog geen enkele hele dag geteld (0 van de minstens 14).
- Rondes: sinds de herstelde start is er geen gemist (102 van 102 vandaag, 100 %). Deze dag telt pas mee als hij compleet is.
- Server en laptop rekenen gelijk: alle 5 nagerekende uitgiften tot nu toe geven in 100 % van de uitspraken hetzelfde
  (eis: 99,5 %); het grootste verschil in kans was 0,016.
- De dienst is niet door geheugengebrek gestopt en niet herstart. De piek steeg wel van 1245 naar 1358 MB van de 1500:
  de marge is 142 MB, dat blijft het punt om te volgen. De app bleef snel (antwoord in 7 ms).

**Dag: 2026-12-24 (UTC), nog niet compleet**

**Oordeel: in orde.**

- Rondes: 102 van 102 vanaf 09:05; geen gemist
- Rekentijd: middelste 34 s, langste 44 s. Klaar na het radarbeeld: middelste 2.1 min, langste 5.2 min.
- Zonder hoogte: 0, HARMONIE: 0, KNMI-nowcast: 0, bruikbare uitkomst: 0. HARMONIE-run hoogstens 3.6 uur oud.
- De dienst: active, sinds Thu 2026-12-24 10:09:19 CET, 0 keer vanzelf herstart; geheugen nu 634 MB, piek 1358 MB van de 1500; tegen de grens gelopen: 0 keer, gestopt door geheugengebrek: 0 keer.
- Laatste ronde: 2026-12-24T17:32:12Z (loopt). Verzoeken aan het KNMI sinds de start: 182.
- De server: 1979 MB geheugen vrij, 48 GB schijf vrij; de app antwoordt 200 in 7 ms; regen-backend 0 en regen-modellen 0 keer vanzelf herstart.

Nagerekend op de laptop, 3 uitgiften:

| Uitgifte (UTC) | Bomen: zelfde uitspraak | grootste verschil in kans | Samen: zelfde uitspraak | grootste verschil in kans | Nat |
|---|---|---|---|---|---|
| 2026-12-24 09:05 | 100,0 % | 0,002 | 100,0 % | 0,001 | 18 % |
| 2026-12-24 13:15 | 100,0 % | 0,016 | 100,0 % | 0,009 | 18 % |
| 2026-12-24 17:30 | 100,0 % | 0,008 | 100,0 % | 0,006 | 50 % |

- Stand sinds 24 december: 0 dagen, 0 van 0 rondes gelukt; 5 van de 5 nagerekende uitgiften gelijk.
