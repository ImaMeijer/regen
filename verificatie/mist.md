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
- **8 december 2026:** 7 december erbij (op METAR, voorlopig): een nieuwe, afgemaakte mistperiode op Schiphol, 7 dec 00:00–09:00 (eerste METAR onder 1 km 6 dec 23:55, laatste 7 dec 09:25, om 09:55 3,8 km), 6 misturen (00:00 en 05:00–09:00) met zicht 300–800 m. HARMONIE kort tevoren gaf mist 03:00–07:00 (680–760 m, net onder de grens): begin +3 u, einde −2 u, dus deze keer te vroeg opgetrokken; dagdelen nacht en ochtend goed. Een dag vooraf maar één mistuur (08:00, 420 m): begin +8 u, einde −1 u, en de dagdelen gemist. Geen vals alarm buiten de mist. 5 december staat nu helemaal op KNMI (laagste zicht 4,2 km in plaats van 2,5 km), 6 december voor 2 uur (de rest nog METAR); beide mistvrij. Alle bronnen gelukt; de "Let op" over forecastKind staat er nog (zie 7 december, script niet aangepast). FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **9 december 2026:** 8 december erbij (op METAR, voorlopig): geen mist gemeten, maar HARMONIE kort tevoren gaf mist vanaf 22:00 (120–840 m, 2 uur, "loopt"): vals alarm, zonder mist-icoontje (er viel neerslag, dus de app toonde regen) en zonder dagdeel. Een dag vooraf geen mist. 6 december staat nu helemaal op KNMI (laagste zicht 1,2 km, mistvrij), 7 december voor 2 uur (de rest nog METAR). Zoals verwacht viel het losse mistuur van 7 dec 00:00 weg: de mistperiode van 7 december loopt nu 05:00–09:00 (eerste METAR onder 1 km 04:25), met kort tevoren −2 u / −2 u (begin en einde allebei te vroeg) en een dag vooraf +3 u / −1 u. Daardoor is het dagdeel nacht van kort tevoren op 7 december nu fout (Schiphol alleen ochtend). De mistperiode van 29–30 november is ongewijzigd. Alle bronnen gelukt; de "Let op" over forecastKind staat er nog (zie 7 december, script niet aangepast). FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **10 december 2026:** 9 december erbij (op METAR, voorlopig): geen mist gemeten. Het vals alarm van HARMONIE kort tevoren dat op 8 december om 22:00 begon liep door tot 9 dec 01:00 en is nu af: 4 uur mist in het model (120–840 m), niets gemeten, geen enkel mist-icoontje (er viel neerslag, de app toonde regen) en geen dagdeel. Een dag vooraf geen mist. 7 december staat nu helemaal op KNMI, 8 december voor 2 uur (de rest nog METAR). Op 7 december kwamen er daardoor twee misturen bij: de mistperiode loopt nu 03:00–09:00 in plaats van 05:00–09:00 (7 misturen, zicht 50–850 m; de METARs gaven pas om 04:25 zicht onder 1 km). Kort tevoren wordt dat begin 0 u en einde −2 u (was −2 u / −2 u), een dag vooraf +5 u / −1 u (was +3 u / −1 u). Het dagdeel nacht van kort tevoren op 7 december klopt nu weer (Schiphol nacht en ochtend); een dag vooraf blijft daar fout. De mistperiode van 29–30 november is ongewijzigd. Alle bronnen gelukt; de "Let op" over forecastKind staat er nog (zie 7 december, script niet aangepast). FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **11 december 2026:** 10 december erbij (op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 2,5 km) en niet verwacht (kort tevoren 2,8 km, een dag vooraf 3,3 km). 8 december staat nu helemaal op KNMI, 9 december voor 2 uur (de rest nog METAR); beide bleven mistvrij, dus het vals alarm van kort tevoren in de nacht van 8 op 9 december (22:00–01:00) blijft staan. Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u) en 7 december (0 u / −2 u en +5 u / −1 u) zijn ongewijzigd. Alle bronnen gelukt; de "Let op" over forecastKind staat er nog (zie 7 december, script niet aangepast). FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **12 december 2026:** 11 december erbij (voor 2 uur op KNMI, de rest op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 5,0 km) en niet verwacht (kort tevoren 17 km, een dag vooraf 16 km). 9 en 10 december staan nu helemaal op KNMI; beide bleven mistvrij (laagste zicht op 10 december 3,4 km in plaats van 2,5 km). Het vals alarm van kort tevoren in de nacht van 8 op 9 december (22:00–01:00) blijft staan. Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u) en 7 december (0 u / −2 u en +5 u / −1 u) zijn ongewijzigd. Alle bronnen gelukt; de "Let op" over forecastKind staat er nog (zie 7 december, script niet aangepast). FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **13 december 2026:** 12 december erbij (voor 2 uur op KNMI, de rest op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 9,0 km) en niet verwacht (kort tevoren 13 km, een dag vooraf 15 km). 11 december staat nu helemaal op KNMI en bleef mistvrij (laagste zicht 14 km in plaats van 5,0 km). Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u) en 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. Alle bronnen gelukt; de "Let op" over forecastKind staat er nog (zie 7 december, script niet aangepast). FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **14 december 2026:** 13 december erbij (op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 4,5 km) en niet verwacht (kort tevoren 2,4 km, een dag vooraf 3,3 km). Geen dag ging over van METAR naar KNMI: 12 december staat nog steeds voor 2 uur op KNMI en 22 uur op METAR (KNMI loopt verder achter dan gewoonlijk). Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u) en 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. Alle bronnen gelukt; de "Let op" over forecastKind staat er nog (zie 7 december, script niet aangepast). FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **16 december 2026:** 14 en 15 december erbij (er was geen run op 15 december): 14 december voor 2 uur op KNMI en 22 uur op METAR, 15 december op METAR (voorlopig). Beide mistvrij, niet gemeten (laagste zicht Schiphol 10 en 6,0 km) en niet verwacht (kort tevoren 7,4 en 8,8 km, een dag vooraf 9,6 en 8,2 km). 12 en 13 december staan nu helemaal op KNMI en bleven mistvrij (laagste zicht 10 km in plaats van 9,0 km en 2,6 km in plaats van 4,5 km). Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u), het losse gemiste uur van 3 december, 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. Alle bronnen gelukt; de "Let op" over forecastKind staat er nog (zie 7 december, script niet aangepast). FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **17 december 2026:** 16 december erbij (op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 10 km) en niet verwacht (kort tevoren 9,0 km, een dag vooraf 12 km). 14 december staat nu helemaal op KNMI en bleef mistvrij (laagste zicht 17 km in plaats van 10 km), 15 december voor 2 uur (de rest nog METAR). Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u), het losse gemiste uur van 3 december, 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. Alle bronnen gelukt; de "Let op" over forecastKind staat er nog (zie 7 december, script niet aangepast). FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **18 december 2026:** 17 december erbij (op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 6,0 km) en niet verwacht (kort tevoren 7,3 km, een dag vooraf 11 km). 15 december staat nu helemaal op KNMI en bleef mistvrij (laagste zicht 8,0 km in plaats van 6,0 km), 16 december voor 2 uur (de rest nog METAR). Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u), het losse gemiste uur van 3 december, 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. In de gevoeligheid kreeg alleen de variant zonder mediaan een dag vooraf er één uur vals alarm bij (6 in plaats van 5); de regel van de app niet. Alle bronnen gelukt; de "Let op" over forecastKind staat er nog (zie 7 december, script niet aangepast). FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **19 december 2026:** 18 december erbij (op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 10 km) en niet verwacht (kort tevoren 7,3 km, een dag vooraf 8,0 km). 16 december staat nu helemaal op KNMI en bleef mistvrij (laagste zicht 13 km in plaats van 10 km), 17 december voor 2 uur (de rest nog METAR). Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u), het losse gemiste uur van 3 december, 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. Alle bronnen gelukt; de "Let op" over forecastKind staat er nog (zie 7 december, script niet aangepast). FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **20 december 2026:** 19 december erbij (op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 4,0 km) en niet verwacht (kort tevoren 7,7 km, een dag vooraf 8,0 km). 17 december staat nu helemaal op KNMI en bleef mistvrij (laagste zicht 7,0 km in plaats van 6,0 km), 18 december voor 2 uur (de rest nog METAR). Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u), het losse gemiste uur van 3 december, 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. Alle bronnen gelukt; de "Let op" over forecastKind staat er nog (zie 7 december, script niet aangepast). FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **21 december 2026:** 20 december erbij (voor 2 uur op KNMI, de rest op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 9,0 km) en niet verwacht (kort tevoren 9,8 km, een dag vooraf 9,7 km). 18 en 19 december staan nu helemaal op KNMI en bleven mistvrij (laagste zicht 15 km in plaats van 10 km, en 10 km in plaats van 4,0 km). Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u), het losse gemiste uur van 3 december, 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. Alle bronnen gelukt; de "Let op" over forecastKind staat er nog (zie 7 december, script niet aangepast). FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **22 december 2026:** 21 december erbij (op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 3,0 km) en niet verwacht (kort tevoren 9,7 km, een dag vooraf 4,8 km). Geen dag ging over van METAR naar KNMI: 20 december staat nog steeds voor 2 uur op KNMI en 22 uur op METAR. Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u), het losse gemiste uur van 3 december, 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. Alle bronnen gelukt; de "Let op" over forecastKind staat er nog (zie 7 december, script niet aangepast). FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **23 december 2026:** 22 december erbij (op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 4,5 km) en niet verwacht (kort tevoren 9,4 km, een dag vooraf 6,8 km). 20 december staat nu helemaal op KNMI en bleef mistvrij (laagste zicht 6,0 km in plaats van 9,0 km), 21 december voor 2 uur (de rest nog METAR). Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u), het losse gemiste uur van 3 december, 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. Alle bronnen gelukt; de "Let op" over forecastKind staat er nog (zie 7 december, script niet aangepast). FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **24 december 2026:** 23 december erbij (op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 2,5 km) en niet verwacht (kort tevoren 8,4 km, een dag vooraf 8,8 km). 21 december staat nu helemaal op KNMI, 22 december voor 2 uur (de rest nog METAR, mistvrij). Op 21 december kwam er daardoor een mistuur bij: 09:00 met 750 m, waar de METARs op het hele uur niet onder 3,0 km kwamen. De METARs van die ochtend melden wel mistbanken (BCFG), met 1,4 km om 08:25 en 3,0 km om 08:55 (1,4 km naar het noordwesten), dus het was plaatselijke mist. Beide runs misten dat uur; geen verschil bij begin of einde te meten, geen vals alarm. De Stand telt nu 4 gemeten mistperiodes. Die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u), het losse gemiste uur van 3 december, 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. Alle bronnen gelukt; de "Let op" over forecastKind staat er nog (zie 7 december, script niet aangepast). FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **24 december 2026 (handmatig, script):** de "Let op" over forecastKind is opgelost. Het script zocht nog naar de regel van vóór versie 59; het herkent nu ook de regel met sneeuw (neerslag gaat nog steeds voor mist). Opnieuw gerekend zonder ophalen: alle cijfers gelijk, geen "Let op" meer. In de Lopende stand hieronder verdwijnt de melding bij de volgende run.
- **25 december 2026:** 24 december erbij (op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 4,0 km) en niet verwacht (kort tevoren 3,3 km, een dag vooraf 3,9 km). 22 december staat nu helemaal op KNMI en bleef mistvrij (laagste zicht 3,2 km in plaats van 4,5 km), 23 december voor 2 uur (de rest nog METAR, mistvrij). Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u), de losse gemiste uren van 3 en 21 december, 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. Alle bronnen gelukt, geen "Let op" meer (de melding over forecastKind is weg sinds de fix van 24 december). FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **26 december 2026:** 25 december erbij (voor 2 uur op KNMI, de rest op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 9,0 km) en niet verwacht (kort tevoren 5,1 km, een dag vooraf 5,2 km). 23 en 24 december staan nu helemaal op KNMI en bleven mistvrij (laagste zicht 4,2 km in plaats van 2,5 km, en 5,0 km in plaats van 4,0 km). Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u), de losse gemiste uren van 3 en 21 december, 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. Alle bronnen gelukt, geen "Let op". FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **27 december 2026:** 26 december erbij (voor 2 uur op KNMI, de rest op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 3,5 km) en niet verwacht (kort tevoren 8,0 km, een dag vooraf 6,7 km). 25 december staat nu helemaal op KNMI en bleef mistvrij (laagste zicht 12 km in plaats van 9,0 km). Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u), de losse gemiste uren van 3 en 21 december, 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. Alle bronnen gelukt, geen "Let op". FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **28 december 2026:** 27 december erbij (op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 10 km) en niet verwacht (kort tevoren 15 km, een dag vooraf 12 km). Geen dag ging over van METAR naar KNMI: 26 december staat nog steeds voor 2 uur op KNMI en 22 uur op METAR. Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u), de losse gemiste uren van 3 en 21 december, 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. Alle bronnen gelukt, geen "Let op". FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **29 december 2026:** 28 december erbij (voor 2 uur op KNMI, de rest op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 10 km) en niet verwacht (kort tevoren 7,7 km, een dag vooraf 9,8 km). Voor 28 december 23:00 is er nog geen meting, omdat de METAR van 21:55 UTC ontbreekt (de METARs van een half uur ervoor en erna geven 10 km of meer); KNMI vult dat uur later aan. 26 en 27 december staan nu helemaal op KNMI en bleven mistvrij (laagste zicht 3,8 km in plaats van 3,5 km, en 40 km in plaats van 10 km). Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u), de losse gemiste uren van 3 en 21 december, 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. Alle bronnen gelukt, geen "Let op". FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **30 december 2026:** 29 december erbij (op METAR, voorlopig): geen mist, niet gemeten (laagste zicht Schiphol 9,0 km) en niet verwacht (kort tevoren 13 km, een dag vooraf 18 km). Geen dag ging over van METAR naar KNMI: 28 december staat nog steeds voor 2 uur op KNMI en 21 uur op METAR, en voor 23:00 is er nog geen meting. Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u), de losse gemiste uren van 3 en 21 december, 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. Alle bronnen gelukt, geen "Let op". FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.
- **2 januari 2027:** 30 en 31 december en 1 januari erbij (er waren geen runs op 31 december en 1 januari; deze run neemt de drie dagen mee): geen mist, niet gemeten (laagste zicht Schiphol 12 km, 4,0 km en 6,0 km) en niet verwacht (kort tevoren 8,9, 9,2 en 14 km, een dag vooraf 6,9, 10 en 9,3 km). 30 december staat al helemaal op KNMI, 31 december voor 2 uur (de rest op METAR), 1 januari op METAR (voorlopig). 28 en 29 december staan nu helemaal op KNMI en bleven mistvrij (laagste zicht 23 km in plaats van 10 km, en 11 km in plaats van 9,0 km); het ontbrekende uur van 28 december 23:00 is daarmee aangevuld. Geen nieuwe of afgemaakte mistperiodes; die van 29–30 november (kort tevoren +2 u / +2 u, een dag vooraf −1 u / +4 u), de losse gemiste uren van 3 en 21 december, 7 december (0 u / −2 u en +5 u / −1 u) en het vals alarm van 8 op 9 december zijn ongewijzigd. Alle bronnen gelukt, geen "Let op". FOG_VIS 1000 m en FOG_PART_MIN 2 ongewijzigd.

---

## Lopende stand

_Bijgewerkt op 2 januari 2027, 34 dagen (29 november 2026 t/m 1 januari 2027)._

- **Optrekken: nog niet te zeggen.** Van de vier gemeten mistperiodes hebben er twee een bekend verschil bij het einde, en die wijzen elk een andere kant op: kort tevoren trok HARMONIE de mist op 29–30 november 2 uur te laat op en op 7 december 2 uur te vroeg (gemiddeld 0 u). Een dag vooraf +4 u en −1 u (gemiddeld +1,5 u). De beslisregel vraagt minstens 5 periodes met een bekend einde.
- **Begin:** kort tevoren +2 u en 0 u (gemiddeld +1 u), een dag vooraf −1 u en +5 u (gemiddeld +2 u). De andere twee periodes zijn losse uren die geen van beide runs zag: 3 december 22:00 (650 m) en 21 december 09:00 (750 m, mistbanken). Zulke korte, plaatselijke mist kan ook aan de afstand Amsterdam–Schiphol liggen.
- **Per uur:** kort tevoren 19 van 25 gemeten misturen raak (76 %), 6 gemist, 6 uur vals alarm; een dag vooraf 17 van 25 (68 %), 8 gemist, 5 uur vals alarm. Van de 6 uur vals alarm kort tevoren komen er 4 uit de nacht van 8 op 9 december (22:00–01:00); door de neerslag kreeg geen van die uren een mist-icoontje. Ook dat vals alarm kan deels aan de afstand Amsterdam–Schiphol liggen.
- **Dagdelen:** kort tevoren 34 van 34 dagen goed, een dag vooraf 33 van 34 (op 7 december zag die run maar één mistuur en noemde niets). De losse uren van 3 en 21 december tellen niet als dagdeel met mist, omdat daar 2 misturen voor nodig zijn. Verreweg de meeste dagen hadden geen mist, dus dit zegt nog weinig over mistdagen.
- **Gevoeligheid:** geen variant doet het duidelijk beter dan de regel van de app. 1,5 km scoort gelijk, 500 m en 750 m raken minder uren; zonder mediaan wint een dag vooraf één uur raak tegen één uur meer vals alarm (18 / 7 / 6 tegen 17 / 8 / 5), en verliest kort tevoren twee uur raak met twee uur meer vals alarm; 1 of 3 misturen per dagdeel geven niet meer goede dagen, en in een van beide runs minder. De grenzen blijven, maar met twee echte mistnachten is dat nog dun.
- 31 december (laagste zicht 4,0 km) staat nog grotendeels op METAR en 1 januari (6,0 km) helemaal; beide zijn voorlopig. Sinds 21 december is er geen mist gemeten, en sinds 9 december geen mist verwacht. Het rapport geeft geen "Let op".

_Mistregel uit app.js (werkmap): FOG_VIS = 1000 m, FOG_PART_MIN = 2. Gerekend t/m 1 jan 23:00 (lokale tijd). Opgehaald: HARMONIE, KNMI, METAR._

### Stand

- Dagen: 34 (zo 29 november 2026 t/m vr 1 januari 2027), met gemeten mist: 5; met mist in HARMONIE kort tevoren: 5, een dag vooraf: 3.
- HARMONIE kort tevoren: per uur 19 van 25 gemeten misturen geraakt (76 %), 6 uur vals alarm; dagdelen 34 van 34 hele dagen goed (136 van 136 dagdelen).
- HARMONIE een dag vooraf: per uur 17 van 25 gemeten misturen geraakt (68 %), 5 uur vals alarm; dagdelen 33 van 34 hele dagen goed (134 van 136 dagdelen).
- Mistperiodes, kort tevoren: begin gemiddeld +1 u (2 periodes), einde gemiddeld 0 u (2 periodes: 1 te laat opgetrokken, 1 te vroeg, 0 binnen het uur).
- Mistperiodes, een dag vooraf: begin gemiddeld +2 u (2 periodes), einde gemiddeld +1,5 u (2 periodes: 1 te laat opgetrokken, 1 te vroeg, 0 binnen het uur).
- Mistperiodes: 4 gemeten, 2 door beide runs gemist; vals alarm (mist in het model, niet gemeten): kort tevoren 1, een dag vooraf 0.

### Mistperiodes

Begin en einde = het eerste en laatste hele uur met zicht onder 1 km (meting op het hele uur, model met medianAt). Verschil = model − meting: + is later dan gemeten. "loopt" = loopt nog door na het laatste gerekende uur.

| Periode | Schiphol | Kort tevoren | Verschil begin / einde | Een dag vooraf | Verschil begin / einde |
|---|---|---|---|---|---|
| 29–30 nov | 29 nov 18:00 – 30 nov 09:00 | 29 nov 20:00 – 30 nov 11:00 | +2 u / +2 u | 29 nov 17:00 – 30 nov 13:00 | −1 u / +4 u |
| 3 dec (gemist) | 3 dec 22:00 – 22:00 | geen mist | – | geen mist | – |
| 7 dec | 7 dec 03:00 – 09:00 | 7 dec 03:00 – 07:00 | 0 u / −2 u | 7 dec 08:00 – 08:00 | +5 u / −1 u |
| 8–9 dec (vals alarm) | geen mist | 8 dec 22:00 – 9 dec 01:00 | – | geen mist | – |
| 21 dec (gemist) | 21 dec 09:00 – 09:00 | geen mist | – | geen mist | – |

Precieze tijden uit de METARs (elk half uur):

- 29 nov 18:00: eerste METAR onder 1 km 29 nov 17:55 (650 m), laatste 30 nov 08:55 (400 m), daarna 09:25 1,5 km.
- 3 dec 22:00: eerste METAR onder 1 km 3 dec 21:55 (700 m), laatste 3 dec 21:55 (700 m), daarna 22:25 1,1 km.
- 7 dec 03:00: eerste METAR onder 1 km 7 dec 04:25 (800 m), laatste 7 dec 09:25 (700 m), daarna 09:55 3,8 km.

### Gevoeligheid van de modelregel

De meting houdt 1 km vast; alleen de regel voor HARMONIE verandert. Raak / gemist / vals alarm in uren, dagdelen = hele dagen goed, einde = gemiddeld verschil bij het optrekken.

| Regel voor HARMONIE | Kort tevoren: raak / gemist / vals | dagdelen | einde | Dag vooraf: raak / gemist / vals | dagdelen | einde |
|---|---|---|---|---|---|---|
| mediaan, onder 1 km (de app) | 19 / 6 / 6 | 34 van 34 | 0 u | 17 / 8 / 5 | 33 van 34 | +1,5 u |
| mediaan, onder 500 m | 14 / 11 / 5 | 33 van 34 | +2 u | 15 / 10 / 4 | 33 van 34 | +1,5 u |
| mediaan, onder 750 m | 17 / 8 / 5 | 33 van 34 | −1 u | 16 / 9 / 5 | 33 van 34 | +1,5 u |
| mediaan, onder 1,5 km | 19 / 6 / 6 | 34 van 34 | 0 u | 17 / 8 / 5 | 33 van 34 | +1,5 u |
| zonder mediaan, onder 1 km | 17 / 8 / 8 | 34 van 34 | +0,5 u | 18 / 7 / 6 | 33 van 34 | +2 u |
| dagdeel vanaf 1 mistuur | 19 / 6 / 6 | 34 van 34 | 0 u | 17 / 8 / 5 | 31 van 34 | +1,5 u |
| dagdeel vanaf 3 misturen | 19 / 6 / 6 | 33 van 34 | 0 u | 17 / 8 / 5 | 33 van 34 | +1,5 u |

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
- **za 5 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 4,2 km, HARMONIE kort tevoren 8,5 km, een dag vooraf 8,2 km; meting: KNMI).
- **zo 6 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 1,2 km, HARMONIE kort tevoren 8,4 km, een dag vooraf 6,9 km; meting: KNMI).

#### ma 7 december 2026

Meting: KNMI.

| | Misturen | Mist (lokaal) | Zicht in de mist | Dagdelen | Per uur: raak / gemist / vals |
|---|---|---|---|---|---|
| Schiphol | 7 | 03:00–09:00 | 50–850 m | nacht en ochtend | |
| HARMONIE kort tevoren | 5 | 03:00–07:00 | 680–760 m | nacht en ochtend ✓ | 5 / 2 / 0 |
| HARMONIE een dag vooraf | 1 | 08:00 | 420 m | geen ✗ | 1 / 6 / 0 |

- Begin van de mist: Schiphol 03:00, kort tevoren 03:00 (0 u), een dag vooraf 08:00 (+5 u).
- Einde van de mist: Schiphol 09:00, kort tevoren 07:00 (−2 u), een dag vooraf 08:00 (−1 u).

#### di 8 december 2026

Meting: KNMI.

| | Misturen | Mist (lokaal) | Zicht in de mist | Dagdelen | Per uur: raak / gemist / vals |
|---|---|---|---|---|---|
| Schiphol | 0 | – | – | geen | |
| HARMONIE kort tevoren | 2 (0 icoon) | 22:00 → | 120–840 m | geen ✓ | 0 / 0 / 2 |
| HARMONIE een dag vooraf | 0 | – | – | geen ✓ | 0 / 0 / 0 |

- Begin van de mist: Schiphol geen mist, kort tevoren 22:00, een dag vooraf geen mist.

#### wo 9 december 2026

Meting: KNMI.

| | Misturen | Mist (lokaal) | Zicht in de mist | Dagdelen | Per uur: raak / gemist / vals |
|---|---|---|---|---|---|
| Schiphol | 0 | – | – | geen | |
| HARMONIE kort tevoren | 2 (0 icoon) | → 01:00 | 120–400 m | geen ✓ | 0 / 0 / 2 |
| HARMONIE een dag vooraf | 0 | – | – | geen ✓ | 0 / 0 / 0 |

- Einde van de mist: Schiphol geen mist, kort tevoren 01:00, een dag vooraf geen mist.
- **do 10 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 3,4 km, HARMONIE kort tevoren 2,8 km, een dag vooraf 3,3 km; meting: KNMI).
- **vr 11 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 14 km, HARMONIE kort tevoren 17 km, een dag vooraf 16 km; meting: KNMI).
- **za 12 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 10 km, HARMONIE kort tevoren 13 km, een dag vooraf 15 km; meting: KNMI).
- **zo 13 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 2,6 km, HARMONIE kort tevoren 2,4 km, een dag vooraf 3,3 km; meting: KNMI).
- **ma 14 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 17 km, HARMONIE kort tevoren 7,4 km, een dag vooraf 9,6 km; meting: KNMI).
- **di 15 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 8,0 km, HARMONIE kort tevoren 8,8 km, een dag vooraf 8,2 km; meting: KNMI).
- **wo 16 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 13 km, HARMONIE kort tevoren 9,0 km, een dag vooraf 12 km; meting: KNMI).
- **do 17 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 7,0 km, HARMONIE kort tevoren 7,3 km, een dag vooraf 11 km; meting: KNMI).
- **vr 18 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 15 km, HARMONIE kort tevoren 7,3 km, een dag vooraf 8,0 km; meting: KNMI).
- **za 19 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 10 km, HARMONIE kort tevoren 7,7 km, een dag vooraf 8,0 km; meting: KNMI).
- **zo 20 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 6,0 km, HARMONIE kort tevoren 9,8 km, een dag vooraf 9,7 km; meting: KNMI).

#### ma 21 december 2026

Meting: KNMI.

| | Misturen | Mist (lokaal) | Zicht in de mist | Dagdelen | Per uur: raak / gemist / vals |
|---|---|---|---|---|---|
| Schiphol | 1 | 09:00 | 750 m | geen | |
| HARMONIE kort tevoren | 0 | – | – | geen ✓ | 0 / 1 / 0 |
| HARMONIE een dag vooraf | 0 | – | – | geen ✓ | 0 / 1 / 0 |

- Begin van de mist: Schiphol 09:00, kort tevoren geen mist, een dag vooraf geen mist.
- Einde van de mist: Schiphol 09:00, kort tevoren geen mist, een dag vooraf geen mist.
- **di 22 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 3,2 km, HARMONIE kort tevoren 9,4 km, een dag vooraf 6,8 km; meting: KNMI).
- **wo 23 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 4,2 km, HARMONIE kort tevoren 8,4 km, een dag vooraf 8,8 km; meting: KNMI).
- **do 24 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 5,0 km, HARMONIE kort tevoren 3,3 km, een dag vooraf 3,9 km; meting: KNMI).
- **vr 25 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 12 km, HARMONIE kort tevoren 5,1 km, een dag vooraf 5,2 km; meting: KNMI).
- **za 26 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 3,8 km, HARMONIE kort tevoren 8,0 km, een dag vooraf 6,7 km; meting: KNMI).
- **zo 27 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 40 km, HARMONIE kort tevoren 15 km, een dag vooraf 12 km; meting: KNMI).
- **ma 28 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 23 km, HARMONIE kort tevoren 7,7 km, een dag vooraf 9,8 km; meting: KNMI).
- **di 29 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 11 km, HARMONIE kort tevoren 13 km, een dag vooraf 18 km; meting: KNMI).
- **wo 30 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 12 km, HARMONIE kort tevoren 8,9 km, een dag vooraf 6,9 km; meting: KNMI).
- **do 31 december 2026:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 4,0 km, HARMONIE kort tevoren 9,2 km, een dag vooraf 10 km; meting: KNMI (2 uur) en METAR (22 uur), KNMI volgt).
- **vr 1 januari 2027:** geen mist, niet gemeten en niet verwacht (laagste zicht Schiphol 6,0 km, HARMONIE kort tevoren 14 km, een dag vooraf 9,3 km; meting: METAR, KNMI volgt).
