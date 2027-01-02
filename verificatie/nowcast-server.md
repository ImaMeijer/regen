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
- **27 december 2026:** over 26 december (UTC): 288 van 288 rondes gelukt; de drie nagerekende uitgiften (00:00, 11:55,
  23:55) gelijk aan de server. Het verslag zegt "let op: weinig geheugen over": de piek sinds de laatste start was
  1496 MB van de 1500. De grens is niet geraakt en de dienst is niet gestopt. Die laatste start was op 26 december om
  12:23 (servertijd), niet vanzelf; hij staat nog niet in dit logboek.
- **28 december 2026:** over 27 december (UTC): 288 van 288 rondes gelukt; de drie nagerekende uitgiften (00:00, 11:55,
  23:55) gelijk aan de server. Het verslag zegt opnieuw "let op: weinig geheugen over": de piek staat nog op 1496 MB
  van de 1500, hetzelfde getal als gisteren. De dienst is sinds 26 december 12:23 niet opnieuw gestart, dus dit kan
  dezelfde piek zijn als gisteren. De grens is niet geraakt en de dienst is niet gestopt.
- **29 december 2026:** over 28 december (UTC): 286 van 288 rondes gelukt, de eerste gemiste rondes (22:35 en 22:40); de
  drie nagerekende uitgiften (00:00, 11:50, 23:55) gelijk aan de server. Het verslag zegt "let op: weinig geheugen
  over", en nu is de grens ook echt geraakt: piek 1500 MB van de 1500 en 128 keer ertegenaan gelopen sinds de start van
  vanochtend 09:03 (servertijd). De dienst is niet gestopt. Die start was niet vanzelf; de reden is niet bekend, en die
  van de twee gemiste rondes ook niet.
- **30 december 2026:** over 29 december (UTC): 288 van 288 rondes gelukt; de drie nagerekende uitgiften (00:00, 11:55,
  23:55) gelijk aan de server. Het verslag zegt weer "let op: weinig geheugen over": piek 1500 MB van de 1500 en 139
  keer tegen de grens gelopen sinds de start van vanochtend 06:26 (servertijd). De dienst is niet gestopt door
  geheugengebrek. Die start was niet vanzelf; de reden staat niet in het verslag.
- **2 januari 2027:** over 1 januari (UTC): 281 van 288 rondes gelukt, 7 gemist (10:35, 10:40, 10:45, 10:50, 11:05,
  11:35 en 12:35); de drie nagerekende uitgiften (00:00, 12:10, 23:55) gelijk aan de server. Het verslag zegt "let op"
  om de gemiste rondes en om het geheugen. De geheugenteller staat nog op 139 keer, hetzelfde getal als op 30 december,
  en de dienst is sinds 30 december 06:26 niet opnieuw gestart: de grens is sindsdien dus niet opnieuw geraakt. Waarom
  de rondes ontbreken, zegt het verslag niet. Op 31 december en 1 januari draaide de controle niet; de totaalstand
  heeft 30 en 31 december ingehaald (beide 288 van 288), maar van die dagen zijn geen uitgiften nagerekend.

## Lopende stand

_Bijgewerkt op 2 januari 2027._

- Nog niet te zeggen of het klaar is om te tonen: er zijn 9 dagen geteld van de minstens 14. Rondes: 2474 van 2483
  gelukt (99,6 %, eis 99 %). Gisteren zelf bleef met 281 van 288 (97,6 %) onder de 99 %.
- Server en laptop rekenen gelijk: alle 24 nagerekende uitgiften tot nu toe zijn gelijk (eis: 99,5 % van de
  uitspraken). De laagste waarde gisteren was 99,8 %.
- **Let op, gemiste rondes.** Zeker: op 1 januari ontbreken 7 rondes, alle tussen 10:35 en 12:35 UTC, waarvan vier
  achter elkaar (10:35 tot 10:50). De dienst is in die tijd niet opnieuw gestart en niet door geheugengebrek gestopt,
  en de teller van de geheugengrens staat sinds 30 december stil op 139: het geheugen is dus niet de oorzaak. Voor en
  na dat venster lukte alles, en de uitgifte van 12:10 is nagerekend en gelijk. Vermoeden: de radarbeelden van het KNMI
  kwamen in die twee uur niet of te laat binnen, of het ophalen mislukte. Dat is niet nagekeken; het staat in het
  logboek van de dienst op de server.
- De dienst is nooit door geheugengebrek gestopt. De piek van 1500 MB is die van 30 december; bij de controle gebruikte
  de dienst 709 MB. De app bleef snel (antwoord in 8 ms) en de server had nog 1941 MB vrij.

**Dag: 2027-01-01 (UTC)**

**Oordeel: let op: 7 van de 288 rondes gemist; weinig geheugen over.**

- Rondes: 281 van 288; gemist: 10:35, 10:40, 10:45, 10:50, 11:05, 11:35, 12:35
- Rekentijd: middelste 29 s, langste 40 s. Klaar na het radarbeeld: middelste 2.4 min, langste 4.9 min.
- Zonder hoogte: 0, HARMONIE: 0, KNMI-nowcast: 0, bruikbare uitkomst: 0. HARMONIE-run hoogstens 3.7 uur oud.
- De dienst: active, sinds Wed 2026-12-30 06:26:10 CET, 0 keer vanzelf herstart; geheugen nu 709 MB, piek 1500 MB van de 1500; tegen de grens gelopen: 139 keer, gestopt door geheugengebrek: 0 keer.
- Laatste ronde: 2027-01-02T15:07:12Z (loopt). Verzoeken aan het KNMI sinds de start: 1067.
- De server: 1941 MB geheugen vrij, 48 GB schijf vrij; de app antwoordt 200 in 8 ms; regen-backend 0 en regen-modellen 0 keer vanzelf herstart.

Nagerekend op de laptop, 3 uitgiften:

| Uitgifte (UTC) | Bomen: zelfde uitspraak | grootste verschil in kans | Samen: zelfde uitspraak | grootste verschil in kans | Nat |
|---|---|---|---|---|---|
| 2027-01-01 00:00 | 100,0 % | 0,014 | 99,8 % | 0,008 | 20 % |
| 2027-01-01 12:10 | 100,0 % | 0,016 | 100,0 % | 0,008 | 71 % |
| 2027-01-01 23:55 | 100,0 % | 0,006 | 100,0 % | 0,004 | 13 % |

- Stand sinds 24 december: 9 dagen, 2474 van 2483 rondes gelukt (99,6 %); 24 van de 24 nagerekende uitgiften gelijk.
- Dagen onder 99 %: 2027-01-01 (281 van 288).
