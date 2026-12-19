# Verificatie per aanlooptijd: spin-up (F7) en temperatuur HARMONIE vs ICON-D2

Twee vragen uit de audit van 1 november 2026:
1. **F7, spin-up:** geeft HARMONIE in de eerste uren van een run structureel te veel (of te weinig) neerslag? De verificatie van 31 oktober zag verwacht ÷ gemeten 1,2–2,1 op de kortste aanlooptijd, maar mat niets tussen 1 en 24 uur.
2. **Temperatuur:** is ICON-D2 echt beter dan HARMONIE? De app gebruikt sinds de verificatie van 31 oktober ICON-D2 voor temperatuur (`TEMP_MODEL` in app.js); dit toetst die keuze op meer data, per aanlooptijd, overdag en 's nachts.

De taak `regen-aanlooptijd-check` vult dit bestand: per run een regel onder Logboek en een nieuwe Lopende stand (altijd de laatste sectie).

**Script en ruwe data:** `C:\Users\ImaMeijer\Documents\Brain\Prive\Regenapp\verificatie\aanlooptijd\aanlooptijd.py`, met alle opgehaalde runs en waarnemingen in `data\` ernaast, zodat elke maat later opnieuw te berekenen is.

**Wat het script doet**
- Modelruns uit de single-runs-API van Open-Meteo: HARMONIE (`knmi_harmonie_arome_netherlands`) en ICON-D2 (`icon_d2`), elke run van 00, 03, … 21 UTC, aanlooptijd 1–48 uur, op 9 KNMI-stations (De Kooy, Schiphol, De Bilt, Leeuwarden, Eelde, Twenthe, Vlissingen, Eindhoven, Maastricht). Het archief begint rond 20 april 2026.
- Waarnemingen: KNMI-uurgegevens, neerslag RH (−1 = spoor telt als 0) en temperatuur T. Uur H = periode (H−1, H] UT.
- Alleen paren waarin beide modellen (zelfde run, zelfde aanlooptijd) en de waarneming een waarde hebben. Zo vergelijken de modellen op exact dezelfde momenten.
- Neerslag: verwacht ÷ gemeten per aanlooptijd en de verhouding natte uren (≥ 0,1 mm). **Spin-up-indicator** = ratio op korte aanlooptijd ÷ ratio op 25–48 u (het model ten opzichte van zichzelf een dag later).
- Temperatuur: bias en MAE per aanlooptijd, verschil H − I met 95%-BI.
- Betrouwbaarheidsintervallen: blok-bootstrap per station-dag (1000 keer).

**Wat de app werkelijk toont (bepaalt welke aanlooptijden ertoe doen)**
- Een HARMONIE-run staat volgens de metadata van Open-Meteo pas ~2,6 uur na de starttijd klaar. Het uur "nu" in de app heeft dus al ~3 uur aanlooptijd, en de radar-nowcast dekt de 2 uur daarna. **Voor de app tellen aanlooptijden van ongeveer 3–9 uur**, niet 0–1 uur.
- Temperatuur toont de app tot 48 uur vooruit.

**Beperkingen**
- HARMONIE draait elk uur en de app neemt de nieuwste run, maar het archief bewaart alleen de runs van elke 3 uur. Spin-up hangt van de aanlooptijd af, niet van het startuur, dus de meting is bruikbaar; dat de tussenliggende runs zich hetzelfde gedragen is wel een aanname.
- Puntverificatie op 9 stations tegen een gridcel; neerslag per uur is een lastige maat (één bui kan een maand kleuren). Kijk daarom naar het totaal én per maand.
- De Open-Meteo-limiet (5000 aanroepen per uur, 10.000 per dag; een verzoek met 9 stations telt als 9) begrenst hoe snel de terugblik binnenkomt: ~30 dagen per run.

**Beslisregels**
- **F7 bevestigd** als de spin-up-indicator van HARMONIE op 4–6 u of 7–9 u meer dan 15 % van 1 afwijkt, het 95%-BI 1 uitsluit en het in de meeste maanden dezelfde kant op wijst. Anders: niet bevestigd voor wat de app toont. Aanlooptijd 1–3 u wordt gerapporteerd maar telt voor de app nauwelijks.
- **ICON-D2 blijft het temperatuurmodel** als het verschil in MAE (H − I) op de aanlooptijden 1–48 u significant positief is. Is HARMONIE in een seizoen, deel van de dag of aanlooptijdklasse significant beter, dan staat dat in de conclusie.

---

## Logboek

- **21 november 2026 (opzet):** script geschreven, getest op 16–19 november en terugblik gestart vanaf 22 april. Na 26 dagen stopte die op de uurlimiet van Open-Meteo; de taak werkt de rest af (~30 dagen per run, klaar rond 27 november). Stand hieronder: 30 dagen (eind april, mei, 16–19 november). Voorlopig, want zomer en herfst ontbreken nog.
- **22 november 2026:** erbij gekomen 12–15 en 20 november (nieuwe dagen) en 20 juni t/m 18 juli (terugblik, 29 dagen). De stand telt nu 97 dagen (22 april t/m 18 juli, 12–20 november). In data\ stonden al 33 dagen (18 mei t/m 19 juni) die bij de opzet zijn opgehaald maar nog niet in dit logboek stonden. Terugblik niet klaar: 19 juli t/m 11 november ontbreekt nog (116 dagen, ~4 runs), plus 21 november die bij het KNMI nog niet compleet is. Limiet niet geraakt; de terugblik stopte op het budget van 450 verzoeken.
- **23 november 2026:** geen nieuwe dagen (21 en 22 november zijn bij het KNMI nog niet compleet). Terugblik: 19 juli t/m 16 augustus erbij (29 dagen). De stand telt nu 126 dagen (22 april t/m 16 augustus, 12–20 november). Terugblik niet klaar: 17 augustus t/m 11 november ontbreekt nog (87 dagen, ~3 runs). Limiet niet geraakt (464 verzoeken, ≈ 4176 aanroepen); de terugblik stopte op het budget van 450 verzoeken.
- **24 t/m 30 november 2026 (storing):** de runs van de taak bleven elke dag hangen op een toestemmingsvraag voor het script (een commando met `cd` naar de scriptmap), die niemand beantwoordde omdat de taak onbewaakt draait. Een deel van die runs haalde nog wel data op (17 augustus t/m 12 september en 21–28 november), maar rapport en logboek bleven staan op 23 november. Opgelost op 30 november: het script heeft een vaste toestemming in de gebruikersinstellingen en de taak roept het nu aan met het volledige pad, zonder `cd`.
- **30 november 2026 (handmatig, vanuit een gewone sessie):** erbij gekomen 21–28 november (nieuwe dagen) en 17 augustus t/m 11 oktober (terugblik). De stand telt nu 190 dagen (22 april t/m 11 oktober, 12–28 november). Terugblik niet klaar: 12 oktober t/m 11 november ontbreekt nog (31 dagen, ~1–2 runs), plus 29 november die bij het KNMI nog niet compleet is. Limiet niet geraakt (461 verzoeken, ≈ 4149 aanroepen); de terugblik stopte op het budget van 450 verzoeken.
- **1 december 2026 (KNMI-storing):** geen dagen erbij; de stand blijft 190 dagen. Het KNMI-uurgegevensloket (`daggegevens.knmi.nl/klimatologie/uurgegevens`) gaf vandaag voor elke datum een lege lijst (`[]`, HTTP 200), ook voor dagen die eerder wel binnenkwamen (11 oktober, 12 november) en voor 2025. Het daggegevensloket werkte wel. Het script zag daardoor 12 oktober t/m 11 november en 29–30 november als "KNMI nog niet compleet" en haalde niets bij Open-Meteo op (0 verzoeken, 35 KNMI-verzoeken). Script niet aangepast, rapport niet opnieuw gemaakt; Lopende stand ongewijzigd. Terugblik niet klaar (31 dagen te gaan).
- **2 december 2026:** erbij gekomen 29–30 november (nieuwe dagen) en 12 oktober t/m 11 november (terugblik; 12–26 oktober kwam binnen in een eerste poging die daarna stopte op een DNS-fout bij Open-Meteo, `getaddrinfo failed`; de herhaling liep goed). De stand telt nu 223 dagen (22 april t/m 30 november). **Terugblik klaar:** alleen 1 december ontbreekt, die bij het KNMI nog niet compleet is; tussenconclusie toegevoegd. Limiet niet geraakt (252 Open-Meteo-verzoeken, ≈ 2268 aanroepen, plus wat de afgebroken poging gebruikte). Script niet aangepast.
- **3 december 2026:** geen dagen erbij (1 en 2 december zijn bij het KNMI nog niet compleet); de stand blijft 223 dagen (22 april t/m 30 november). Terugblik klaar, de stap kostte niets. Limiet niet geraakt (0 Open-Meteo-verzoeken, 4 KNMI-verzoeken). Rapport opnieuw gemaakt en gelijk aan dat van 2 december, dus Lopende stand ongewijzigd. Script niet aangepast.
- **4 december 2026:** erbij gekomen 2 december (kwam bij het KNMI binnen tussen stap 1 en stap 2 van deze run; 23 van de 23 runs van beide modellen). De stand telt nu 224 dagen (22 april t/m 2 december); 1 december ontbreekt daarin nog, want die is net als 3 december bij het KNMI nog niet compleet. Terugblik klaar. Limiet niet geraakt (32 Open-Meteo-verzoeken, ≈ 288 aanroepen; 6 KNMI-verzoeken). Script niet aangepast.
- **6 december 2026:** erbij gekomen 1 en 3 december (elk 23 van de 23 runs van beide modellen). De stand telt nu 226 dagen (22 april t/m 3 december, zonder gaten); 4 en 5 december zijn bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (16 Open-Meteo-verzoeken, ≈ 144 aanroepen; 6 KNMI-verzoeken). Script niet aangepast.
- **7 december 2026:** erbij gekomen 4 december (23 van de 23 runs van beide modellen). De stand telt nu 227 dagen (22 april t/m 4 december, zonder gaten); 5 en 6 december zijn bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (16 Open-Meteo-verzoeken, ≈ 144 aanroepen; 5 KNMI-verzoeken). Script niet aangepast.
- **8 december 2026:** erbij gekomen 5 en 6 december (elk 23 van de 23 runs van beide modellen). De stand telt nu 229 dagen (22 april t/m 6 december, zonder gaten); 7 december is bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (32 Open-Meteo-verzoeken, ≈ 288 aanroepen; 4 KNMI-verzoeken). Script niet aangepast.
- **9 december 2026:** geen dagen erbij (7 en 8 december zijn bij het KNMI nog niet compleet); de stand blijft 229 dagen (22 april t/m 6 december, zonder gaten). Terugblik klaar, de stap kostte niets. Limiet niet geraakt (0 Open-Meteo-verzoeken, 4 KNMI-verzoeken). Rapport opnieuw gemaakt en inhoudelijk gelijk aan dat van 8 december, dus Lopende stand ongewijzigd. Script niet aangepast.
- **10 december 2026:** erbij gekomen 7 en 8 december (elk 23 van de 23 runs van beide modellen). De stand telt nu 231 dagen (22 april t/m 8 december, zonder gaten); 9 december is bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (32 Open-Meteo-verzoeken, ≈ 288 aanroepen; 4 KNMI-verzoeken). Script niet aangepast.
- **11 december 2026:** erbij gekomen 9 december (23 van de 23 runs van beide modellen). De stand telt nu 232 dagen (22 april t/m 9 december, zonder gaten); 10 december is bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (16 Open-Meteo-verzoeken, ≈ 144 aanroepen; 3 KNMI-verzoeken). Script niet aangepast.
- **12 december 2026:** erbij gekomen 10 december (HARMONIE 22 van de 23 runs, ICON-D2 23 van de 23; 3348 paren). De stand telt nu 233 dagen (22 april t/m 10 december, zonder gaten); 11 december is bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (16 Open-Meteo-verzoeken, ≈ 144 aanroepen; 3 KNMI-verzoeken). Script niet aangepast. De run was gepland om 10:00 maar liep pas om 15:53.
- **13 december 2026:** erbij gekomen 11 december (HARMONIE 22 van de 23 runs, ICON-D2 23 van de 23; 3240 paren). De stand telt nu 234 dagen (22 april t/m 11 december, zonder gaten); 12 december is bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (16 Open-Meteo-verzoeken, ≈ 144 aanroepen; 3 KNMI-verzoeken). Script niet aangepast. De run was gepland om 10:00 maar liep pas om 21:59.
- **14 december 2026:** geen dagen erbij (12 en 13 december zijn bij het KNMI nog niet compleet); de stand blijft 234 dagen (22 april t/m 11 december, zonder gaten). Terugblik klaar, de stap kostte niets. Limiet niet geraakt (0 Open-Meteo-verzoeken, 4 KNMI-verzoeken). Rapport opnieuw gemaakt en inhoudelijk gelijk aan dat van 13 december, dus Lopende stand ongewijzigd. Script niet aangepast.
- **15 december 2026:** erbij gekomen 12 december (HARMONIE 22 van de 23 runs, ICON-D2 23 van de 23; 3348 paren). De stand telt nu 235 dagen (22 april t/m 12 december, zonder gaten); 13 en 14 december zijn bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (16 Open-Meteo-verzoeken, ≈ 144 aanroepen; 5 KNMI-verzoeken). Script niet aangepast.
- **16 december 2026:** erbij gekomen 13 en 14 december (elk 23 van de 23 runs van beide modellen; 3456 paren per dag). De stand telt nu 237 dagen (22 april t/m 14 december, zonder gaten); 15 december is bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (32 Open-Meteo-verzoeken, ≈ 288 aanroepen; 4 KNMI-verzoeken). Script niet aangepast.
- **17 december 2026:** geen dagen erbij (15 en 16 december zijn bij het KNMI nog niet compleet); de stand blijft 237 dagen (22 april t/m 14 december, zonder gaten). Terugblik klaar, de stap kostte niets. Limiet niet geraakt (0 Open-Meteo-verzoeken, 4 KNMI-verzoeken). Rapport opnieuw gemaakt en inhoudelijk gelijk aan dat van 16 december, dus Lopende stand ongewijzigd. Script niet aangepast.
- **18 december 2026:** geen dagen erbij (15, 16 en 17 december zijn bij het KNMI nog niet compleet; 15 december is daarmee een dag later dan gewoonlijk); de stand blijft 237 dagen (22 april t/m 14 december, zonder gaten). Terugblik klaar, de stap kostte niets. Limiet niet geraakt (0 Open-Meteo-verzoeken, 6 KNMI-verzoeken). Rapport opnieuw gemaakt en gelijk aan dat van 16 december, dus Lopende stand ongewijzigd. Script niet aangepast.

---

## Lopende stand

_Bijgewerkt op 16 december 2026, 237 dagen (2026-04-22 t/m 2026-12-14)._

### Tussenconclusie (2 december 2026)

Over de hele terugblik (22 april t/m 30 november, 223 dagen) is **F7 niet bevestigd** voor wat de app toont: de spin-up-indicator van HARMONIE is 1,02 (BI 0,96 – 1,09) op 4–6 u en 1,01 (BI 0,95 – 1,07) op 7–9 u, ver binnen 15 % van 1, en per maand wisselt de richting (vier maanden boven 1, vier eronder). HARMONIE geeft op elke aanlooptijd ongeveer 10 % te veel regen en ~1,3 keer te veel natte uren; dat is een algemene natte bias, geen spin-up, dus de eerste uren van een run overslaan levert niets op. **ICON-D2 blijft het temperatuurmodel**: op elke aanlooptijd, overdag, 's nachts en in elke maand significant beter dan HARMONIE (verschil MAE 0,34–0,39 °C). De winter ontbreekt nog; die komt in de eindconclusie na 1 maart 2027.

- **Spin-up (F7): niet bevestigd.** HARMONIE-indicator 1,04 (0,98 – 1,10) op 4–6 u en 1,02 (0,97 – 1,08) op 7–9 u; op 1–3 u 1,02 (0,96 – 1,08). Het BI bevat steeds 1 en de afwijking blijft ver binnen 15 %. 13 en 14 december verschuiven de indicator op 7–9 u met 0,01 en veranderen niets aan het oordeel van de tussenconclusie.
- **Per maand geen vaste kant.** H-ratio 4–6 u gedeeld door 25–48 u: mei 0,81, juni 1,20, juli 0,87, augustus 1,15, september 1,10, oktober 0,98, november 0,93 (april 2,9, maar dat zijn 9 vrij droge dagen). December telt nu veertien dagen: H-ratio 1,55 op 1–3 u en 1,58 op 4–6 u tegen 1,24 op 25–48 u, dus op 4–6 u nog steeds 1,3 keer zoveel regen als een dag later. Dat komt van een paar natte dagen: op 12 en 14 december gaf HARMONIE op bijna elke aanlooptijd twee tot drie keer te veel regen (14 december: 2,79 op 4–6 u tegen 2,02 op 25–48 u, 38 gemeten natte uren per klasse), terwijl het op 13 december, de natste van de drie (58 natte uren per klasse), vrijwel zuiver was (1,04 op 4–6 u, 0,87 op 25–48 u). Op beide nieuwe dagen was de indicator op 4–6 u apart boven 1 (1,19 en 1,38), maar losse dagen zijn ruis. Met veertien dagen is een winterpatroon nog niet te zeggen; als december zo blijft, is dat het eerste teken van spin-up in een seizoen.
- **Natte bias van HARMONIE, geen spin-up:** 1,14 (1,07 – 1,22) op 4–6 u en 1,10 (1,03 – 1,17) op 25–48 u, met 1,31–1,36 keer zoveel natte uren als gemeten. ICON-D2 blijft na 6 uur te droog: 0,87 (0,81 – 0,93) op 7–9 u; zijn indicator op 7–9 u is 0,93 (0,87 – 0,99) en sluit 1 nu net uit, op 10–12 u ruimer (0,89, BI 0,84 – 0,94). ICON-D2 levert in de app geen neerslag.
- **Temperatuur: ICON-D2 houdt stand.** MAE HARMONIE 1,05–1,36 °C tegen ICON-D2 0,67–1,00 °C; verschil op 4–6 u 0,34 (0,31 – 0,36), op 7–9 u 0,33 (0,31 – 0,36), op 25–48 u 0,35 (0,32 – 0,38). Overdag 0,29 (0,26 – 0,32), 's nachts 0,39 (0,36 – 0,41). In elke volle maand is ICON-D2 beter.
- **De warme bias van HARMONIE is in december bijna weg:** +0,93 °C in juli, +0,87 in augustus, +0,37 in september, +0,43 in oktober, +0,27 in november, en op 1–14 december +0,04 (ICON-D2 −0,07). De MAE is 0,87 tegen 0,67: ICON-D2 nog 0,20 °C beter, minder dan de 0,44–0,46 van de zomer. Op 13 en 14 december was het verschil klein: op 13 december vanaf 10 u niet significant, op 14 december op 13–48 u zelfs 0,02 in het voordeel van HARMONIE (niet significant) en 's nachts −0,07 (−0,16 – 0,04); losse dagen zijn ruis. Of HARMONIE in de winter dichterbij komt, is nog niet te zeggen.

Periode 2026-04-22 t/m 2026-12-14: 237 dagen, 2133 station-dagen, 9 stations. Paren: elk uur dat beide modellen (zelfde run, zelfde aanlooptijd) en de KNMI-waarneming hebben.

### Neerslag per aanlooptijd (verwacht ÷ gemeten; 1,00 = zuiver)

| Aanlooptijd | Paren | Gemeten natte uren | HARMONIE ratio (95%-BI) | ICON-D2 ratio (95%-BI) | HARMONIE natte uren ÷ gemeten | ICON-D2 natte uren ÷ gemeten |
|---|---|---|---|---|---|---|
| 1–3 u | 50679 | 4763 | 1,12 (1,05 – 1,20) | 0,98 (0,93 – 1,04) | 1,24 | 1,09 |
| 4–6 u | 50679 | 4758 | 1,14 (1,07 – 1,22) | 0,96 (0,91 – 1,02) | 1,31 | 1,12 |
| 7–9 u | 50679 | 4744 | 1,13 (1,06 – 1,21) | 0,87 (0,81 – 0,93) | 1,34 | 1,04 |
| 10–12 u | 50679 | 4761 | 1,10 (1,03 – 1,19) | 0,83 (0,77 – 0,89) | 1,36 | 1,00 |
| 13–24 u | 202716 | 18899 | 1,08 (1,02 – 1,15) | 0,84 (0,78 – 0,89) | 1,34 | 1,02 |
| 25–48 u | 405432 | 37896 | 1,10 (1,03 – 1,17) | 0,93 (0,87 – 1,00) | 1,31 | 1,06 |

### Spin-up-indicator: ratio op korte aanlooptijd ÷ ratio op 25–48 u

Boven 1: het model geeft vlak na de start relatief meer regen dan een dag later; onder 1: minder. Het BI sluit 1 uit = significant.

| Aanlooptijd | HARMONIE (95%-BI) | ICON-D2 (95%-BI) |
|---|---|---|
| 1–3 u | 1,02 (0,96 – 1,08) | 1,05 (0,99 – 1,12) |
| 4–6 u | 1,04 (0,98 – 1,10) | 1,04 (0,97 – 1,11) |
| 7–9 u | 1,03 (0,97 – 1,08) | 0,93 (0,87 – 0,99) |
| 10–12 u | 1,01 (0,95 – 1,07) | 0,89 (0,84 – 0,94) |
| 13–24 u | 0,99 (0,95 – 1,03) | 0,90 (0,86 – 0,94) |

### HARMONIE-neerslag per uur aanlooptijd (ratio verwacht ÷ gemeten)

| Model | 1 u | 2 u | 3 u | 4 u | 5 u | 6 u | 7 u | 8 u | 9 u | 10 u | 11 u | 12 u |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HARMONIE | 1,13 | 1,12 | 1,12 | 1,15 | 1,15 | 1,13 | 1,20 | 1,15 | 1,03 | 1,20 | 1,06 | 1,05 |
| ICON-D2 | 0,95 | 1,03 | 0,95 | 1,02 | 0,94 | 0,94 | 0,87 | 0,85 | 0,87 | 0,82 | 0,88 | 0,78 |

Runs zijn er om de 3 uur; aanlooptijd 1, 4, 7 en 10 u is dus steeds het uur na de start van een run om 00, 03, ... UTC +1 u, enzovoort. Per uur is de steekproef een derde van die per klasse.

### Temperatuur per aanlooptijd

| Aanlooptijd | Paren | HARMONIE bias | ICON-D2 bias | HARMONIE MAE | ICON-D2 MAE | Verschil MAE H − I (95%-BI) | Oordeel |
|---|---|---|---|---|---|---|---|
| 1–3 u | 50679 | 0,49 | −0,07 | 1,05 | 0,67 | 0,38 (0,36 – 0,40) | ICON-D2 beter |
| 4–6 u | 50679 | 0,51 | −0,10 | 1,11 | 0,78 | 0,34 (0,31 – 0,36) | ICON-D2 beter |
| 7–9 u | 50679 | 0,54 | −0,11 | 1,15 | 0,82 | 0,33 (0,31 – 0,36) | ICON-D2 beter |
| 10–12 u | 50679 | 0,56 | −0,09 | 1,18 | 0,84 | 0,33 (0,31 – 0,36) | ICON-D2 beter |
| 13–24 u | 202716 | 0,59 | −0,06 | 1,23 | 0,89 | 0,34 (0,31 – 0,37) | ICON-D2 beter |
| 25–48 u | 405432 | 0,61 | −0,02 | 1,36 | 1,00 | 0,35 (0,32 – 0,38) | ICON-D2 beter |

HARMONIE met zijn gemiddelde bias per aanlooptijd eraf (in-sample, dus een bovengrens van wat een vaste correctie oplevert):

1–3 u: RMSE 1,50 → 1,42 (ICON-D2 0,94); 4–6 u: RMSE 1,58 → 1,50 (ICON-D2 1,07); 7–9 u: RMSE 1,63 → 1,54 (ICON-D2 1,13); 10–12 u: RMSE 1,66 → 1,56 (ICON-D2 1,14); 13–24 u: RMSE 1,72 → 1,61 (ICON-D2 1,21); 25–48 u: RMSE 1,88 → 1,77 (ICON-D2 1,35).

### Temperatuur overdag en ’s nachts (aanlooptijd 1–48 u)

| Deel | HARMONIE bias | ICON-D2 bias | HARMONIE MAE | ICON-D2 MAE | Verschil H − I (95%-BI) |
|---|---|---|---|---|---|
| overdag (7–16 UTC) | 0,36 | −0,22 | 1,19 | 0,90 | 0,29 (0,26 – 0,32) |
| nacht | 0,74 | 0,08 | 1,32 | 0,94 | 0,39 (0,36 – 0,41) |

### Per maand

| Maand | Dagen | H-ratio 1–3 u | H-ratio 4–6 u | H-ratio 25–48 u | I-ratio 4–6 u | Temp-MAE H (1–48 u) | Temp-MAE I | Bias H | Bias I |
|---|---|---|---|---|---|---|---|---|---|
| 2026-04 | 9 | 0,64 | 1,18 | 0,41 | 2,82 | 1,23 | 0,82 | 0,89 | −0,27 |
| 2026-05 | 31 | 1,02 | 0,95 | 1,17 | 1,14 | 1,43 | 1,03 | 0,77 | −0,16 |
| 2026-06 | 30 | 1,04 | 1,06 | 0,88 | 0,93 | 1,39 | 0,96 | 0,59 | −0,12 |
| 2026-07 | 31 | 0,64 | 0,75 | 0,86 | 0,34 | 1,38 | 0,94 | 0,93 | 0,01 |
| 2026-08 | 31 | 1,23 | 1,25 | 1,09 | 0,95 | 1,48 | 1,02 | 0,87 | −0,02 |
| 2026-09 | 30 | 1,09 | 1,16 | 1,05 | 0,86 | 1,14 | 0,87 | 0,37 | −0,11 |
| 2026-10 | 31 | 1,20 | 1,19 | 1,22 | 0,98 | 1,16 | 0,86 | 0,43 | 0,08 |
| 2026-11 | 30 | 1,03 | 1,09 | 1,17 | 1,01 | 1,07 | 0,89 | 0,27 | 0,06 |
| 2026-12 | 14 | 1,55 | 1,58 | 1,24 | 1,12 | 0,87 | 0,67 | 0,04 | −0,07 |
