# Verificatie per aanlooptijd: spin-up (F7) en temperatuur HARMONIE vs ICON-D2

Twee vragen uit de audit van 1 november 2026:
1. **F7, spin-up:** geeft HARMONIE in de eerste uren van een run structureel te veel (of te weinig) neerslag? De verificatie van 31 oktober zag verwacht ÷ gemeten 1,2–2,1 op de kortste aanlooptijd, maar mat niets tussen 1 en 24 uur.
2. **Temperatuur:** is ICON-D2 echt beter dan HARMONIE? De app gebruikte van 31 oktober tot versie 53 (3 december 2026) ICON-D2 voor temperatuur; sindsdien HARMONIE, zodat alles van het KNMI komt (besluit van Ima). Dit meet wat die keuze kost, per aanlooptijd, overdag en 's nachts.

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
- **ICON-D2 is het betere temperatuurmodel** als het verschil in MAE (H − I) op de aanlooptijden 1–48 u significant positief is. Is HARMONIE in een seizoen, deel van de dag of aanlooptijdklasse significant beter, dan staat dat in de conclusie.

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
- **19 december 2026:** erbij gekomen 15, 16 en 17 december (elk 23 van de 23 runs van beide modellen; 3456 paren per dag). De stand telt nu 240 dagen (22 april t/m 17 december, zonder gaten); 18 december is bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (48 Open-Meteo-verzoeken, ≈ 432 aanroepen; 5 KNMI-verzoeken). Script niet aangepast.
- **20 december 2026:** geen dagen erbij (18 en 19 december zijn bij het KNMI nog niet compleet); de stand blijft 240 dagen (22 april t/m 17 december, zonder gaten). Terugblik klaar, de stap kostte niets. Limiet niet geraakt (0 Open-Meteo-verzoeken, 4 KNMI-verzoeken). Rapport opnieuw gemaakt en gelijk aan dat van 19 december, dus Lopende stand ongewijzigd. Script niet aangepast.
- **21 december 2026:** erbij gekomen 18 december (23 van de 23 runs van beide modellen; 3456 paren). De stand telt nu 241 dagen (22 april t/m 18 december, zonder gaten); 19 en 20 december zijn bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (16 Open-Meteo-verzoeken, ≈ 144 aanroepen; 5 KNMI-verzoeken). Script niet aangepast.
- **22 december 2026:** erbij gekomen 19 december (23 van de 23 runs van beide modellen; 3456 paren). De stand telt nu 242 dagen (22 april t/m 19 december, zonder gaten); 20 en 21 december zijn bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (16 Open-Meteo-verzoeken, ≈ 144 aanroepen; 5 KNMI-verzoeken). Script niet aangepast.
- **23 december 2026:** erbij gekomen 20 en 21 december (elk 23 van de 23 runs van beide modellen; 3456 paren per dag). De stand telt nu 244 dagen (22 april t/m 21 december, zonder gaten); 22 december is bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (32 Open-Meteo-verzoeken, ≈ 288 aanroepen; 4 KNMI-verzoeken). Script niet aangepast.
- **24 december 2026:** geen dagen erbij (22 en 23 december zijn bij het KNMI nog niet compleet); de stand blijft 244 dagen (22 april t/m 21 december, zonder gaten). Terugblik klaar, de stap kostte niets. Limiet niet geraakt (0 Open-Meteo-verzoeken, 4 KNMI-verzoeken). Rapport opnieuw gemaakt en gelijk aan dat van 23 december, dus Lopende stand ongewijzigd. Script niet aangepast.
- **24 december 2026 (handmatig, tekst):** de inleiding zei nog dat de app ICON-D2 voor temperatuur gebruikt; dat is sinds versie 53 HARMONIE. "ICON-D2 blijft het temperatuurmodel" in de tussenconclusie van 2 december lees je dus als "ICON-D2 is het betere model". Metingen en cijfers zijn niet veranderd.
- **25 december 2026:** erbij gekomen 22 december (23 van de 23 runs van beide modellen; 3456 paren). De stand telt nu 245 dagen (22 april t/m 22 december, zonder gaten); 23 en 24 december zijn bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (16 Open-Meteo-verzoeken, ≈ 144 aanroepen; 5 KNMI-verzoeken). Script niet aangepast.
- **26 december 2026:** erbij gekomen 23 en 24 december (elk 23 van de 23 runs van beide modellen; 3456 paren per dag). De stand telt nu 247 dagen (22 april t/m 24 december, zonder gaten); 25 december is bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (32 Open-Meteo-verzoeken, ≈ 288 aanroepen; 4 KNMI-verzoeken). Script niet aangepast. De run was gepland om 10:00 en liep om 10:46.
- **27 december 2026:** erbij gekomen 25 december (23 van de 23 runs van beide modellen; 3456 paren). De stand telt nu 248 dagen (22 april t/m 25 december, zonder gaten); 26 december is bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (16 Open-Meteo-verzoeken, ≈ 144 aanroepen; 3 KNMI-verzoeken). Script niet aangepast. De run was gepland om 10:00 maar liep pas om 17:27.
- **28 december 2026:** geen dagen erbij (26 en 27 december zijn bij het KNMI nog niet compleet); de stand blijft 248 dagen (22 april t/m 25 december, zonder gaten). Terugblik klaar, de stap kostte niets. Limiet niet geraakt (0 Open-Meteo-verzoeken, 4 KNMI-verzoeken). Rapport opnieuw gemaakt en gelijk aan dat van 27 december, dus Lopende stand ongewijzigd. Script niet aangepast.
- **29 december 2026:** erbij gekomen 26 en 27 december (elk 23 van de 23 runs van beide modellen; 3456 paren per dag). De stand telt nu 250 dagen (22 april t/m 27 december, zonder gaten); 28 december is bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (32 Open-Meteo-verzoeken, ≈ 288 aanroepen; 4 KNMI-verzoeken). Script niet aangepast. De run was gepland om 10:00 maar liep pas om 14:03.
- **30 december 2026:** erbij gekomen 28 december (23 van de 23 runs van beide modellen; 3456 paren). De stand telt nu 251 dagen (22 april t/m 28 december, zonder gaten); 29 december is bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (16 Open-Meteo-verzoeken, ≈ 144 aanroepen; 3 KNMI-verzoeken). Script niet aangepast.
- **2 januari 2027:** erbij gekomen 29 en 30 december (elk 23 van de 23 runs van beide modellen; 3456 paren per dag). De stand telt nu 253 dagen (22 april t/m 30 december, zonder gaten); 31 december en 1 januari zijn bij het KNMI nog niet compleet. Terugblik klaar, de stap kostte niets. Limiet niet geraakt (32 Open-Meteo-verzoeken, ≈ 288 aanroepen; 6 KNMI-verzoeken). Script niet aangepast. Van 31 december en 1 januari staat geen regel in dit logboek; er is geen dag verloren gegaan. De run was gepland om 10:00 maar liep pas om 16:09.

---

## Lopende stand

_Bijgewerkt op 2 januari 2027, 253 dagen (2026-04-22 t/m 2026-12-30)._

### Tussenconclusie (2 december 2026)

Over de hele terugblik (22 april t/m 30 november, 223 dagen) is **F7 niet bevestigd** voor wat de app toont: de spin-up-indicator van HARMONIE is 1,02 (BI 0,96 – 1,09) op 4–6 u en 1,01 (BI 0,95 – 1,07) op 7–9 u, ver binnen 15 % van 1, en per maand wisselt de richting (vier maanden boven 1, vier eronder). HARMONIE geeft op elke aanlooptijd ongeveer 10 % te veel regen en ~1,3 keer te veel natte uren; dat is een algemene natte bias, geen spin-up, dus de eerste uren van een run overslaan levert niets op. **ICON-D2 blijft het temperatuurmodel**: op elke aanlooptijd, overdag, 's nachts en in elke maand significant beter dan HARMONIE (verschil MAE 0,34–0,39 °C). De winter ontbreekt nog; die komt in de eindconclusie na 1 maart 2027.

- **Spin-up (F7): niet bevestigd.** HARMONIE-indicator 1,05 (1,00 – 1,11) op 4–6 u en 1,03 (0,98 – 1,08) op 7–9 u; op 1–3 u 1,04 (0,99 – 1,10). Op 4–6 u raakt de ondergrens van het BI nu 1,00, maar de afwijking is 5 %, ver onder de 15 % van de beslisregel. Het oordeel van de tussenconclusie blijft staan.
- **December blijft hoog, en 30 december lijkt voor het eerst op echte spin-up.** Met 30 dagen: H-ratio 1,62 op 1–3 u en 1,54 op 4–6 u tegen 1,23 op 25–48 u, een indicator van ~1,25 op 4–6 u (was 1,23). Op 30 december, een natte dag (107 van de 216 uren nat), liep de H-ratio netjes af met de aanlooptijd, van 1,58 op 1–3 u naar 0,96 op 25–48 u; de indicator was die dag 1,40 (1,16 – 1,67) op 4–6 u en 1,34 (1,04 – 1,66) op 7–9 u. Op 29 december was hij niet significant: 1,28 (0,70 – 1,94) en 1,09 (0,72 – 1,58). Eén dag is ruis en de maand heeft hier geen eigen BI, dus of de winter een echt spin-up-patroon heeft is nog niet te zeggen. Dit blijft het punt om in januari en februari te volgen.
- **Per maand geen vaste kant (oudere maanden).** H-ratio 4–6 u gedeeld door 25–48 u: mei 0,81, juni 1,20, juli 0,87, augustus 1,15, september 1,10, oktober 0,98, november 0,93 (april 2,9, maar dat zijn 9 vrij droge dagen).
- **Natte bias van HARMONIE, geen spin-up:** 1,16 (1,10 – 1,23) op 4–6 u en 1,10 (1,04 – 1,17) op 25–48 u, met 1,32–1,36 keer zoveel natte uren als gemeten vanaf 4 u. ICON-D2 is op 7–24 u te droog: 0,87 (0,82 – 0,93) op 7–9 u; zijn indicator op 7–9 u is 0,92 (0,87 – 0,98), op 10–12 u 0,88 (0,83 – 0,93). ICON-D2 levert in de app geen neerslag.
- **Temperatuur: ICON-D2 houdt stand over het geheel.** MAE HARMONIE 1,03–1,32 °C tegen ICON-D2 0,66–0,99 °C; verschil op 4–6 u 0,33 (0,31 – 0,35), op 7–9 u 0,32 (0,30 – 0,34), op 25–48 u 0,33 (0,30 – 0,36). Overdag 0,28 (0,25 – 0,31), 's nachts 0,37 (0,34 – 0,40). In elke maand is ICON-D2 beter.
- **December: beide modellen dicht bij elkaar, ICON-D2 nog voor.** Op 1–30 december MAE 0,81 tegen 0,68 (ICON-D2 0,13 °C beter; zomer 0,43–0,46). Bias HARMONIE −0,02, ICON-D2 −0,15: gemiddeld is HARMONIE in december niet te warm. Op 29 december was er op 4–24 u geen significant verschil (op 7–12 u stond HARMONIE zelfs iets voor, −0,03 en −0,05, niet significant); op 30 december was ICON-D2 op elke aanlooptijd beter (0,06–0,17), alleen 's nachts (0,14; 0,07 – 0,23), overdag niet (0,00; −0,03 – 0,04). De winter apart beoordelen blijft voor de eindconclusie na 1 maart.

Periode 2026-04-22 t/m 2026-12-30: 253 dagen, 2277 station-dagen, 9 stations. Paren: elk uur dat beide modellen (zelfde run, zelfde aanlooptijd) en de KNMI-waarneming hebben.

### Neerslag per aanlooptijd (verwacht ÷ gemeten; 1,00 = zuiver)

| Aanlooptijd | Paren | Gemeten natte uren | HARMONIE ratio (95%-BI) | ICON-D2 ratio (95%-BI) | HARMONIE natte uren ÷ gemeten | ICON-D2 natte uren ÷ gemeten |
|---|---|---|---|---|---|---|
| 1–3 u | 54135 | 5279 | 1,15 (1,09 – 1,23) | 0,98 (0,93 – 1,03) | 1,27 | 1,10 |
| 4–6 u | 54135 | 5274 | 1,16 (1,10 – 1,23) | 0,97 (0,92 – 1,03) | 1,33 | 1,13 |
| 7–9 u | 54135 | 5260 | 1,14 (1,07 – 1,22) | 0,87 (0,82 – 0,93) | 1,36 | 1,05 |
| 10–12 u | 54135 | 5277 | 1,11 (1,03 – 1,20) | 0,83 (0,78 – 0,89) | 1,36 | 1,00 |
| 13–24 u | 216540 | 20963 | 1,09 (1,03 – 1,16) | 0,85 (0,80 – 0,91) | 1,35 | 1,03 |
| 25–48 u | 433080 | 42024 | 1,10 (1,04 – 1,17) | 0,95 (0,88 – 1,01) | 1,32 | 1,06 |

### Spin-up-indicator: ratio op korte aanlooptijd ÷ ratio op 25–48 u

Boven 1: het model geeft vlak na de start relatief meer regen dan een dag later; onder 1: minder. Het BI sluit 1 uit = significant.

| Aanlooptijd | HARMONIE (95%-BI) | ICON-D2 (95%-BI) |
|---|---|---|
| 1–3 u | 1,04 (0,99 – 1,10) | 1,04 (0,98 – 1,10) |
| 4–6 u | 1,05 (1,00 – 1,11) | 1,03 (0,97 – 1,09) |
| 7–9 u | 1,03 (0,98 – 1,08) | 0,92 (0,87 – 0,98) |
| 10–12 u | 1,01 (0,95 – 1,07) | 0,88 (0,83 – 0,93) |
| 13–24 u | 0,99 (0,95 – 1,02) | 0,90 (0,86 – 0,94) |

### HARMONIE-neerslag per uur aanlooptijd (ratio verwacht ÷ gemeten)

| Model | 1 u | 2 u | 3 u | 4 u | 5 u | 6 u | 7 u | 8 u | 9 u | 10 u | 11 u | 12 u |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HARMONIE | 1,17 | 1,15 | 1,14 | 1,18 | 1,17 | 1,14 | 1,22 | 1,17 | 1,04 | 1,21 | 1,07 | 1,06 |
| ICON-D2 | 0,95 | 1,04 | 0,96 | 1,03 | 0,95 | 0,94 | 0,88 | 0,86 | 0,88 | 0,83 | 0,88 | 0,79 |

Runs zijn er om de 3 uur; aanlooptijd 1, 4, 7 en 10 u is dus steeds het uur na de start van een run om 00, 03, ... UTC +1 u, enzovoort. Per uur is de steekproef een derde van die per klasse.

### Temperatuur per aanlooptijd

| Aanlooptijd | Paren | HARMONIE bias | ICON-D2 bias | HARMONIE MAE | ICON-D2 MAE | Verschil MAE H − I (95%-BI) | Oordeel |
|---|---|---|---|---|---|---|---|
| 1–3 u | 54135 | 0,46 | −0,07 | 1,03 | 0,66 | 0,37 (0,35 – 0,39) | ICON-D2 beter |
| 4–6 u | 54135 | 0,48 | −0,10 | 1,09 | 0,76 | 0,33 (0,31 – 0,35) | ICON-D2 beter |
| 7–9 u | 54135 | 0,51 | −0,11 | 1,12 | 0,80 | 0,32 (0,30 – 0,34) | ICON-D2 beter |
| 10–12 u | 54135 | 0,53 | −0,10 | 1,15 | 0,83 | 0,32 (0,30 – 0,35) | ICON-D2 beter |
| 13–24 u | 216540 | 0,55 | −0,07 | 1,20 | 0,87 | 0,33 (0,30 – 0,35) | ICON-D2 beter |
| 25–48 u | 433080 | 0,57 | −0,04 | 1,32 | 0,99 | 0,33 (0,30 – 0,36) | ICON-D2 beter |

HARMONIE met zijn gemiddelde bias per aanlooptijd eraf (in-sample, dus een bovengrens van wat een vaste correctie oplevert):

1–3 u: RMSE 1,47 → 1,39 (ICON-D2 0,92); 4–6 u: RMSE 1,55 → 1,47 (ICON-D2 1,05); 7–9 u: RMSE 1,59 → 1,51 (ICON-D2 1,10); 10–12 u: RMSE 1,62 → 1,53 (ICON-D2 1,12); 13–24 u: RMSE 1,68 → 1,59 (ICON-D2 1,19); 25–48 u: RMSE 1,83 → 1,75 (ICON-D2 1,34).

### Temperatuur overdag en ’s nachts (aanlooptijd 1–48 u)

| Deel | HARMONIE bias | ICON-D2 bias | HARMONIE MAE | ICON-D2 MAE | Verschil H − I (95%-BI) |
|---|---|---|---|---|---|
| overdag (7–16 UTC) | 0,33 | −0,23 | 1,16 | 0,88 | 0,28 (0,25 – 0,31) |
| nacht | 0,69 | 0,06 | 1,29 | 0,92 | 0,37 (0,34 – 0,40) |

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
| 2026-12 | 30 | 1,62 | 1,54 | 1,23 | 1,11 | 0,81 | 0,68 | −0,02 | −0,15 |
