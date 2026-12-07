# Verificatie mist (versie 39)

Dagelijkse check van de mistregel van versie 39 (branch `mist`, commit ec95504) tegen het gemeten zicht op Schiphol, van 29 november 2026 tot 1 maart 2027.
De taak `regen-mist-check` vult dit bestand: per run een regel onder Logboek en een nieuwe Lopende stand (altijd de laatste sectie).

**De vraag.** De grenzen van de mistregel (zicht onder 1 km, het middelste zicht van drie uur, twee misturen per dagdeel) zijn gezet op één mistnacht, en in die nacht trok HARMONIE de mist te laat op. Gebeurt dat vaker, en houden de grenzen stand op meer nachten?

**De eerste mistnacht, 29–30 november 2026**
- Schiphol: mist van 29 nov 18:00 tot 30 nov 09:25, zicht 250–600 m. In de METARs: om 17:25 nog 1,1 km, om 17:55 650 m; de laatste onder 1 km om 08:55 (400 m), om 09:25 1,5 km.
- HARMONIE, laatste run: mist 20:00–11:00 (zicht 80–380 m; het ene uur van 2,3 km om 05:00 valt weg in de mediaan), dus het laatste mistuur is 11:00–12:00. Motregen om 21, 7 en 8 uur gaf daar een regen-icoontje in een melkwitte lucht.
- HARMONIE, een dag vooraf: mist 17:00–13:00 (80–920 m).
- In hele uren (de maat van dit logboek): begin +2 u en einde +2 u voor de laatste run, −1 u en +4 u een dag vooraf. Met de METAR-tijden erbij trok de mist op tussen 08:55 en 09:25 en in de laatste run tussen 11:00 en 12:00: 2 tot 3 uur te laat.

**Script en ruwe data:** `C:\Users\ImaMeijer\Documents\Brain\Prive\Regenapp\verificatie\mist\mist.py`, met alles wat het ophaalt in `data\` ernaast (ook de METARs, die de API maar 7 dagen bewaart), zodat elke maat later opnieuw te berekenen is.

**Wat het script doet**
- Model: HARMONIE (`knmi_harmonie_arome_netherlands`) via de previous-runs-API van Open-Meteo voor Amsterdam (52.37 / 4.90, de standaardplek van de app): `visibility` en `precipitation` uit de laatste run voor elk uur (**kort tevoren**) en uit de run van een dag eerder (`visibility_previous_day1`, `precipitation_previous_day1`; **een dag vooraf**).
- Regels van app.js, niet nagebouwd maar overgenomen: het zicht van een uur is het middelste van dat uur en de uren ervoor en erna (`medianAt`); onder `FOG_VIS` = 1000 m is het mist; regen (0,1 mm of meer in het uur) gaat voor in het icoontje (`forecastKind`); een dagdeel (nacht 0–6, ochtend 6–12, middag 12–18, avond 18–24) noemt mist vanaf `FOG_PART_MIN` = 2 mist-icoontjes (`fogParts`). Het script draait eerst de zelftest van app.js (de uren van 29–30 november), leest FOG_VIS en FOG_PART_MIN uit app.js (de werkmap, of de branch `mist` zolang die niet gemerged is) en meldt het als medianAt of forecastKind is veranderd.
- Waarneming: het zicht op Schiphol op het hele uur. KNMI-uurgegevens van station 240 (VV, in klassen van 100 m; lopen 2–3 dagen achter), en zolang die er niet zijn de METAR van EHAM die het dichtst vóór het hele uur ligt (binnen 35 minuten). Een dag op METAR is voorlopig en gaat vanzelf over op KNMI zodra die er is.
- Per uur: raak (mist in model en meting), gemist (alleen gemeten) en vals alarm (alleen in het model), op het zicht. Bij de misturen van HARMONIE staat erbij hoeveel er ook een mist-icoontje kregen.
- Mistperiode: aaneengesloten mist, waarbij één uur zonder mist de periode niet breekt. Periodes van meting en model die binnen 3 uur van elkaar liggen horen bij elkaar. Begin en einde = het eerste en laatste hele uur met mist; verschil = model − meting in uren (+ is later dan gemeten). Precieze tijden uit de METARs staan eronder.
- Dagdelen: de app (fogParts) tegen dezelfde regel op de gemeten uren (minstens 2 uren mist in het dagdeel).
- Gevoeligheid: dezelfde maten met een andere grens voor HARMONIE (500 m, 750 m, 1,5 km), zonder de mediaan, en met 1 of 3 misturen per dagdeel. De meting houdt 1 km vast.

**Beperkingen**
- Gridpunt Amsterdam tegen station Schiphol, ruim 10 km uit elkaar. Mist is plaatselijk: een nacht met mist in de stad en niet op Schiphol (of andersom) telt hier als fout van het model.
- "Kort tevoren" is de laatste run die het uur nog verwachtte. De app toont op dat moment een run van ongeveer 3 uur oud (HARMONIE staat ~2,6 uur na de start klaar), dus wat de app werkelijk liet zien ligt tussen "kort tevoren" en "een dag vooraf".
- Eén moment per uur in de meting (KNMI: gemiddelde over de laatste 10 minuten), een mediaan over drie uur in het model. Motregen in mist telt in de meting gewoon als mist.

**Beslisregels**
- **Te laat optrekken bevestigd** als HARMONIE kort tevoren bij minstens 5 mistperiodes met een bekend einde de mist gemiddeld meer dan 1 uur te laat liet optrekken, en in minstens twee derde van die periodes 1 uur of meer te laat. Het logboek noemt dan wat dat voor de app betekent; de app zelf wordt hier niet aangepast.
- **De grenzen blijven** (1 km, mediaan, 2 uur per dagdeel), tenzij een variant uit de gevoeligheid over minstens 5 mistperiodes duidelijk beter scoort: meer uren raak zonder evenveel extra vals alarm, of meer dagen met de goede dagdelen.
- **Eindconclusie** bij de eerste run op of na 1 maart 2027.

---

## Logboek

- **30 november 2026 (opzet):** script geschreven en gedraaid tot 30 november 16:00. 29 november is compleet (KNMI voor 0 en 1 uur, daarna METAR), 30 november voorlopig. De zelftest van app.js en de modeluren van 29–30 november kloppen precies met de app. Eén mistperiode, die van de eerste nacht.
- **1 december 2026:** 30 november is nu compleet (t/m 23:00), nog op METAR; KNMI nog niet over voor 29 (22 uur) en 30 november. Geen nieuwe mist: de avond van 30 november bleef droog van mist in meting en model. De mistperiode van 29–30 november is ongewijzigd (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u); dagdelen nu 2 van 2 dagen goed. Alle bronnen gelukt, geen "Let op". Het script leest de mistregel nu uit de werkmap van app.js in plaats van de branch `mist` (de regel is gemerged); de waarden zijn gelijk (FOG_VIS 1000 m, FOG_PART_MIN 2).
- **2 december 2026:** 1 december erbij (op METAR): geen mist, niet gemeten (laagste zicht Schiphol 5,0 km) en niet verwacht. 29 november staat nu helemaal op KNMI, 30 november voor 2 uur (de rest nog METAR). Daardoor schoof alleen het gemeten zicht in de mist (29 nov 150–450 m, 30 nov 250–600 m); begin en einde van de mistperiode van 29–30 november bleven gelijk (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u). Alle bronnen gelukt, geen "Let op".
- **3 december 2026:** 2 december erbij (op METAR): geen mist, niet gemeten (laagste zicht Schiphol 3,0 km) en niet verwacht (laagste zicht kort tevoren 6,7 km, een dag vooraf 2,7 km). 30 november staat nu helemaal op KNMI, 1 december voor 2 uur (de rest nog METAR). Het gemeten zicht in de mist van 30 november zakte naar 250–450 m; begin en einde van de mistperiode van 29–30 november bleven gelijk (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u). Alle bronnen gelukt, geen "Let op".
- **4 december 2026:** 3 december erbij (op METAR, voorlopig): drie korte mistflarden op Schiphol, 04:00–05:00 (900 m), 15:00–16:00 (600 m) en 22:00 (700 m), samen 5 misturen met zicht 600–900 m. HARMONIE gaf in geen van beide runs mist: alle drie gemist, geen verschil bij begin of einde te meten. Geen vals alarm. 1 december staat nu helemaal op KNMI, 2 december voor 2 uur (de rest nog METAR); beide bleven mistvrij. De mistperiode van 29–30 november is ongewijzigd (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u). De Stand telt nu 4 gemeten mistperiodes. Alle bronnen gelukt, geen "Let op".
- **6 december 2026:** 4 en 5 december erbij (er is geen regel van 5 december; deze run neemt beide dagen mee): geen mist, niet gemeten (laagste zicht Schiphol 1,8 km en 2,5 km) en niet verwacht. 4 december staat voor 2 uur op KNMI, de rest en 5 december op METAR. 2 en 3 december staan nu helemaal op KNMI. Op 3 december bleef daardoor van de 5 voorlopige misturen er 1 over: de flarden van 04:00–05:00 en 15:00–16:00 vallen weg, alleen 22:00 (650 m) is mist. Dat ene uur is door beide runs gemist; geen verschil bij begin of einde te meten, geen vals alarm. De mistperiode van 29–30 november is ongewijzigd (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u). De Stand telt nu 2 gemeten mistperiodes in plaats van 4. Alle bronnen gelukt, geen "Let op".
- **7 december 2026:** 6 december erbij (op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 1,4 km) en niet verwacht (kort tevoren 8,4 km, een dag vooraf 6,9 km). 4 december staat nu helemaal op KNMI (laagste zicht 2,0 km in plaats van 1,8 km), 5 december voor 2 uur (de rest nog METAR); beide bleven mistvrij. Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november is ongewijzigd (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u). Alle bronnen gelukt. **Let op** uit het rapport: "forecastKind: 'regen gaat voor mist' niet meer gevonden". Oorzaak is versie 59 (sneeuw als eigen weerbeeld): forecastKind geeft bij 0,1 mm of meer nu 'snow' of 'rain', en pas daarna mist onder FOG_VIS. Voor de mist verandert er niets (neerslag gaat nog steeds voor), alleen het zoekpatroon in het script past niet meer; het script is niet aangepast. FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.

---

## Lopende stand

_Bijgewerkt op 7 december 2026, 8 dagen (29 november t/m 6 december 2026)._

- **Optrekken: nog niet te zeggen.** Nog steeds maar één mistperiode met een bekend einde in het model (29–30 november: kort tevoren +2 u, een dag vooraf +4 u, beide te laat). De beslisregel vraagt er minstens 5.
- **Per uur:** kort tevoren 14 van 17 gemeten misturen raak (82 %), 3 gemist, 2 uur vals alarm; een dag vooraf 16 van 17 (94 %), 1 gemist, 5 uur vals alarm. Op het losse uur van 3 december 22:00 (650 m, door beide runs gemist; kan aan de afstand Amsterdam–Schiphol liggen) na zit alles aan de randen van de mistnacht van 29–30 november.
- **Dagdelen:** 8 van 8 dagen goed voor beide runs (32 van 32 dagdelen).
- **Gevoeligheid:** geen variant doet het beter dan de regel van de app; een dag vooraf zijn 500 m en 750 m slechter, zonder mediaan een uur slechter, en "vanaf 1 mistuur" geeft 6 van 8 dagen goed. De grenzen blijven, maar het rust op één echte mistnacht.
- 4 t/m 6 december mistvrij in meting en model (6 december op 1,4 km het dichtst bij); 5 en 6 december zijn nog voorlopig (METAR).
- De "Let op" over forecastKind komt door de sneeuwregel van versie 59; neerslag gaat nog steeds voor mist, dus de cijfers veranderen er niet door (zie Logboek).

_Mistregel uit app.js (werkmap): FOG_VIS = 1000 m, FOG_PART_MIN = 2. Gerekend t/m 6 dec 23:00 (lokale tijd). Opgehaald: HARMONIE, KNMI, METAR._

> **Let op:** forecastKind: "regen gaat voor mist" niet meer gevonden, controleer de regel

### Stand

- Dagen: 8 (zo 29 november 2026 t/m zo 6 december 2026), met gemeten mist: 3; met mist in HARMONIE kort tevoren: 2, een dag vooraf: 2.
- HARMONIE kort tevoren: per uur 14 van 17 gemeten misturen geraakt (82 %), 2 uur vals alarm; dagdelen 8 van 8 hele dagen goed (32 van 32 dagdelen).
- HARMONIE een dag vooraf: per uur 16 van 17 gemeten misturen geraakt (94 %), 5 uur vals alarm; dagdelen 8 van 8 hele dagen goed (32 van 32 dagdelen).
- Mistperiodes, kort tevoren: begin gemiddeld +2 u (1 periode), einde gemiddeld +2 u (1 periode: 1 te laat opgetrokken, 0 te vroeg, 0 binnen het uur).
- Mistperiodes, een dag vooraf: begin gemiddeld −1 u (1 periode), einde gemiddeld +4 u (1 periode: 1 te laat opgetrokken, 0 te vroeg, 0 binnen het uur).
- Mistperiodes: 2 gemeten, 1 door beide runs gemist; vals alarm (mist in het model, niet gemeten): kort tevoren 0, een dag vooraf 0.

### Mistperiodes

Begin en einde = het eerste en laatste hele uur met zicht onder 1 km (meting op het hele uur, model met medianAt). Verschil = model − meting: + is later dan gemeten. "loopt" = loopt nog door na het laatste gerekende uur.

| Periode | Schiphol | Kort tevoren | Verschil begin / einde | Een dag vooraf | Verschil begin / einde |
|---|---|---|---|---|---|
| 29–30 nov | 29 nov 18:00 – 30 nov 09:00 | 29 nov 20:00 – 30 nov 11:00 | +2 u / +2 u | 29 nov 17:00 – 30 nov 13:00 | −1 u / +4 u |
| 3 dec (gemist) | 3 dec 22:00 – 22:00 | geen mist | – | geen mist | – |

Precieze tijden uit de METARs (elk half uur):

- 29 nov 18:00: eerste METAR onder 1 km 29 nov 17:55 (650 m), laatste 30 nov 08:55 (400 m), daarna 09:25 1,5 km.
- 3 dec 22:00: eerste METAR onder 1 km 3 dec 21:55 (700 m), laatste 3 dec 21:55 (700 m), daarna 22:25 1,1 km.

### Gevoeligheid van de modelregel

De meting houdt 1 km vast; alleen de regel voor HARMONIE verandert. Raak / gemist / vals alarm in uren, dagdelen = hele dagen goed, einde = gemiddeld verschil bij het optrekken.

| Regel voor HARMONIE | Kort tevoren: raak / gemist / vals | dagdelen | einde | Dag vooraf: raak / gemist / vals | dagdelen | einde |
|---|---|---|---|---|---|---|
| mediaan, onder 1 km (de app) | 14 / 3 / 2 | 8 van 8 | +2 u | 16 / 1 / 5 | 8 van 8 | +4 u |
| mediaan, onder 500 m | 14 / 3 / 2 | 8 van 8 | +2 u | 14 / 3 / 4 | 8 van 8 | +4 u |
| mediaan, onder 750 m | 14 / 3 / 2 | 8 van 8 | +2 u | 15 / 2 / 5 | 8 van 8 | +4 u |
| mediaan, onder 1,5 km | 14 / 3 / 2 | 8 van 8 | +2 u | 16 / 1 / 5 | 8 van 8 | +4 u |
| zonder mediaan, onder 1 km | 13 / 4 / 2 | 8 van 8 | +2 u | 15 / 2 / 5 | 8 van 8 | +4 u |
| dagdeel vanaf 1 mistuur | 14 / 3 / 2 | 8 van 8 | +2 u | 16 / 1 / 5 | 6 van 8 | +4 u |
| dagdeel vanaf 3 misturen | 14 / 3 / 2 | 8 van 8 | +2 u | 16 / 1 / 5 | 8 van 8 | +4 u |

### Per dag

Misturen = hele uren met zicht onder 1 km; bij HARMONIE tussen haakjes hoeveel daarvan ook een mist-icoontje kregen (regen gaat voor). Dagdelen zoals de app ze noemt (minstens 2 misturen); bij Schiphol met dezelfde regel op de gemeten uren.


#### zo 29 november 2026

Meting: KNMI.

| | Misturen | Mist (lokaal) | Zicht in de mist | Dagdelen | Per uur: raak / gemist / vals |
|---|---|---|---|---|---|
| Schiphol | 6 | 18:00 → | 150–450 m | avond | |
| HARMONIE kort tevoren | 4 (3 icoon) | 20:00 → | 100–380 m | avond ✓ | 4 / 2 / 0 |
| HARMONIE een dag vooraf | 7 | 17:00 → | 80–560 m | avond ✓ | 6 / 0 / 1 |

- Begin van de mist: Schiphol 18:00, kort tevoren 20:00 (+2 u), een dag vooraf 17:00 (−1 u).

#### ma 30 november 2026

Meting: KNMI.

| | Misturen | Mist (lokaal) | Zicht in de mist | Dagdelen | Per uur: raak / gemist / vals |
|---|---|---|---|---|---|
| Schiphol | 10 | → 09:00 | 250–450 m | nacht en ochtend | |
| HARMONIE kort tevoren | 12 (10 icoon) | → 11:00 | 100–220 m | nacht en ochtend ✓ | 10 / 0 / 2 |
| HARMONIE een dag vooraf | 14 (13 icoon) | → 13:00 | 100–920 m | nacht en ochtend ✓ | 10 / 0 / 4 |

- Einde van de mist: Schiphol 09:00, kort tevoren 11:00 (+2 u), een dag vooraf 13:00 (+4 u).
- **di 1 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 5,0 km, HARMONIE kort tevoren 5,9 km, een dag vooraf 8,4 km; meting: KNMI).
- **wo 2 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 2,9 km, HARMONIE kort tevoren 6,7 km, een dag vooraf 2,7 km; meting: KNMI).

#### do 3 december 2026

Meting: KNMI.

| | Misturen | Mist (lokaal) | Zicht in de mist | Dagdelen | Per uur: raak / gemist / vals |
|---|---|---|---|---|---|
| Schiphol | 1 | 22:00 | 650 m | geen | |
| HARMONIE kort tevoren | 0 | – | – | geen ✓ | 0 / 1 / 0 |
| HARMONIE een dag vooraf | 0 | – | – | geen ✓ | 0 / 1 / 0 |

- Begin van de mist: Schiphol 22:00, kort tevoren geen mist, een dag vooraf geen mist.
- Einde van de mist: Schiphol 22:00, kort tevoren geen mist, een dag vooraf geen mist.
- **vr 4 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 2,0 km, HARMONIE kort tevoren 3,0 km, een dag vooraf 3,4 km; meting: KNMI).
- **za 5 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 2,5 km, HARMONIE kort tevoren 8,5 km, een dag vooraf 8,2 km; meting: KNMI (2 uur) en METAR (22 uur), KNMI volgt).
- **zo 6 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 1,4 km, HARMONIE kort tevoren 8,4 km, een dag vooraf 6,9 km; meting: METAR, KNMI volgt).
