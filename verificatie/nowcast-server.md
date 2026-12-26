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
- **25 december 2026:** over 24 december (UTC), de eerste dag die meetelt, vanaf 09:05: 179 van 179 rondes gelukt; de
  drie nagerekende uitgiften (09:05, 16:30, 23:55) gelijk aan de server; geen bijzonderheden. De dienst is vanochtend
  om 06:51 (servertijd) opnieuw gestart, niet vanzelf; de geheugenpiek van 1298 MB telt dus pas vanaf dat moment.
- **26 december 2026:** over 25 december (UTC), de eerste hele dag: 288 van 288 rondes gelukt; de twee nagerekende
  uitgiften (00:00, 11:55) gelijk aan de server. Het script rekende er dit keer twee na in plaats van drie; waarom de
  derde ontbrak, zegt het verslag niet. In één ronde ontbrak de KNMI-nowcast als bron. De eerste poging van de controle
  brak af op een verbroken verbinding met de server; de tweede, een minuut later, lukte. De dienst is vanochtend om
  10:50 (servertijd) opnieuw gestart, niet vanzelf, op hetzelfde moment als die verbroken verbinding.
- **26 december 2026 (toelichting, met de hand):** de herstarts zijn verklaard. Op 25 december om 06:51 waren het de
  automatische beveiligingsupdates, die alle diensten herstarten. Op 26 december om 10:50 en 11:52 zette Claude een nieuwe
  versie neer, na een ja van Ima. De verbroken verbindingen lagen aan de laptop of het netwerk, niet aan de server; de
  controle probeert het voortaan zelf opnieuw. Sinds de versie van 10:50 wordt HARMONIE pas na een ronde opgehaald: van
  10:55 tot 11:44, met een nieuwe HARMONIE-run erbij, gebruikte het model zelf hoogstens 923 MB. De piek van het systeem
  (1408 MB in die versie) viel bij het opstarten en telt ook gelezen bestanden mee, die vanzelf plaatsmaken.
- **26 december 2026 (proef in de app):** sinds 11:53 rekent de dienst ook voor plekken die de app vraagt met
  `?nowcast=eigen`; alleen Ima gebruikt dat. Een nieuwe plek krijgt een korte tussenronde van ±15 seconden.

## Lopende stand

_Bijgewerkt op 26 december 2026._

- Nog niet te zeggen of het klaar is om te tonen: er zijn 2 dagen geteld van de minstens 14.
- Rondes: 467 van 467 gelukt (100 %, eis 99 %). Op 25 december alle 288; in één ronde ontbrak de KNMI-nowcast als
  bron, de ronde zelf gaf wel een bruikbare uitkomst.
- Server en laptop rekenen gelijk: alle 9 nagerekende uitgiften tot nu toe geven in 100 % van de uitspraken hetzelfde
  (eis: 99,5 %); het grootste verschil in kans was gisteren 0,001. Er zijn dit keer twee uitgiften nagerekend in
  plaats van drie.
- De dienst is niet door geheugengebrek gestopt en niet vanzelf herstart. Hij is wel vanochtend om 10:50 opnieuw
  gestart, precies toen de eerste poging van de controle haar verbinding met de server verloor. Zeker is alleen dat
  die twee samenvielen; of iemand de dienst opnieuw startte of de server zelf even opnieuw opkwam, is vanuit de
  controle niet te zien. De piek sinds die start is 1342 MB van de 1500 (marge 158 MB). De app bleef snel (antwoord
  in 6 ms).

**Dag: 2026-12-25 (UTC)**

**Oordeel: in orde.**

- Rondes: 288 van 288; geen gemist
- Rekentijd: middelste 23 s, langste 32 s. Klaar na het radarbeeld: middelste 1.9 min, langste 7.1 min.
- Zonder hoogte: 0, HARMONIE: 0, KNMI-nowcast: 1, bruikbare uitkomst: 0. HARMONIE-run hoogstens 3.7 uur oud.
- De dienst: active, sinds Sat 2026-12-26 10:50:55 CET, 0 keer vanzelf herstart; geheugen nu 708 MB, piek 1342 MB van de 1500; tegen de grens gelopen: 0 keer, gestopt door geheugengebrek: 0 keer.
- Laatste ronde: 2026-12-26T09:52:22Z (loopt). Verzoeken aan het KNMI sinds de start: 55.
- De server: 2081 MB geheugen vrij, 48 GB schijf vrij; de app antwoordt 200 in 6 ms; regen-backend 0 en regen-modellen 0 keer vanzelf herstart.

Nagerekend op de laptop, 2 uitgiften:

| Uitgifte (UTC) | Bomen: zelfde uitspraak | grootste verschil in kans | Samen: zelfde uitspraak | grootste verschil in kans | Nat |
|---|---|---|---|---|---|
| 2026-12-25 00:00 | 100,0 % | 0,001 | 100,0 % | 0,001 | 0 % |
| 2026-12-25 11:55 | 100,0 % | 0,000 | 100,0 % | 0,000 | 0 % |

- Stand sinds 24 december: 2 dagen, 467 van 467 rondes gelukt (100,0 %); 9 van de 9 nagerekende uitgiften gelijk.
