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

---

## Lopende stand

_Bijgewerkt op 30 november 2026, 190 dagen (2026-04-22 t/m 2026-11-28; 12 oktober t/m 11 november ontbreekt nog)._

- **Spin-up (F7): nog steeds niet bevestigd voor wat de app toont.** De indicator van HARMONIE is 1,02 (BI 0,95 – 1,10) op 4–6 u en 1,00 (BI 0,94 – 1,07) op 7–9 u: ver binnen 15 % van 1 en het BI bevat 1. Op 1–3 u 1,00 (0,92 – 1,08). Met eind augustus, september en begin oktober erbij is het beeld van 23 november (0,98 en 0,96) iets naar 1 opgeschoven, niet naar "te nat vlak na de start".
- **Per maand nog steeds geen vaste kant.** H-ratio 4–6 u gedeeld door 25–48 u: mei 0,81, juni 1,20, juli 0,87, augustus 1,15, september 1,10, oktober 0,86 (11 dagen), november 0,92. Augustus is met de tweede helft erbij omgeslagen van veel te droog (0,52 bij 16 dagen) naar iets te nat: één natte tweede maandhelft kleurt de hele maand, wat laat zien hoe gevoelig een maandcijfer is. Drie maanden boven 1, vier eronder.
- **HARMONIE geeft in totaal iets te veel regen, maar op elke aanlooptijd evenveel:** 1,10 (1,02 – 1,19) op 4–6 u en 1,08 (0,99 – 1,17) op 25–48 u, met 1,23–1,35 keer zoveel natte uren als gemeten. Dat is een algemene natte bias van het model, geen spin-up. ICON-D2 blijft na 6 uur te droog: 0,83 (0,76 – 0,89) op 7–9 u en 0,78 (0,71 – 0,84) op 13–24 u.
- **Temperatuur: ICON-D2 blijft op elke aanlooptijd significant beter.** MAE HARMONIE 1,12–1,42 °C tegen ICON-D2 0,71–1,03 °C; verschil 0,36–0,40 °C (bijv. 4–6 u: 0,36; BI 0,34 – 0,39). Overdag 0,32 (0,29 – 0,36), 's nachts 0,43 (0,40 – 0,46). In elke maand is ICON-D2 beter.
- **De warme bias van HARMONIE wisselt per maand, zonder duidelijke seizoenslijn:** +0,87 °C in augustus (de +1,49 van de eerste helft is met de tweede helft gezakt), +0,37 °C in september, +0,87 °C in begin oktober, +0,39 °C in november. September komt het dichtst bij ICON-D2 (MAE 1,14 tegen 0,87), maar ook daar is het verschil groot.
- **Nog voorlopig:** de rest van oktober en begin november ontbreekt nog; dan is de terugblik klaar en volgt de tussenconclusie.

Periode 2026-04-22 t/m 2026-11-28: 190 dagen, 1710 station-dagen, 9 stations. Paren: elk uur dat beide modellen (zelfde run, zelfde aanlooptijd) en de KNMI-waarneming hebben.

### Neerslag per aanlooptijd (verwacht ÷ gemeten; 1,00 = zuiver)

| Aanlooptijd | Paren | Gemeten natte uren | HARMONIE ratio (95%-BI) | ICON-D2 ratio (95%-BI) | HARMONIE natte uren ÷ gemeten | ICON-D2 natte uren ÷ gemeten |
|---|---|---|---|---|---|---|
| 1–3 u | 40554 | 3289 | 1,08 (0,99 – 1,17) | 0,96 (0,90 – 1,04) | 1,23 | 1,11 |
| 4–6 u | 40554 | 3284 | 1,10 (1,02 – 1,19) | 0,95 (0,89 – 1,03) | 1,30 | 1,16 |
| 7–9 u | 40554 | 3274 | 1,08 (1,00 – 1,17) | 0,83 (0,76 – 0,89) | 1,33 | 1,08 |
| 10–12 u | 40554 | 3284 | 1,06 (0,96 – 1,15) | 0,79 (0,72 – 0,86) | 1,34 | 1,02 |
| 13–24 u | 162216 | 12978 | 1,04 (0,96 – 1,12) | 0,78 (0,71 – 0,84) | 1,35 | 1,02 |
| 25–48 u | 324432 | 26044 | 1,08 (0,99 – 1,17) | 0,89 (0,81 – 0,98) | 1,34 | 1,09 |

### Spin-up-indicator: ratio op korte aanlooptijd ÷ ratio op 25–48 u

Boven 1: het model geeft vlak na de start relatief meer regen dan een dag later; onder 1: minder. Het BI sluit 1 uit = significant.

| Aanlooptijd | HARMONIE (95%-BI) | ICON-D2 (95%-BI) |
|---|---|---|
| 1–3 u | 1,00 (0,92 – 1,08) | 1,08 (0,99 – 1,18) |
| 4–6 u | 1,02 (0,95 – 1,10) | 1,07 (0,98 – 1,15) |
| 7–9 u | 1,00 (0,94 – 1,07) | 0,93 (0,85 – 1,01) |
| 10–12 u | 0,98 (0,91 – 1,05) | 0,88 (0,82 – 0,95) |
| 13–24 u | 0,96 (0,91 – 1,01) | 0,87 (0,82 – 0,92) |

### HARMONIE-neerslag per uur aanlooptijd (ratio verwacht ÷ gemeten)

| Model | 1 u | 2 u | 3 u | 4 u | 5 u | 6 u | 7 u | 8 u | 9 u | 10 u | 11 u | 12 u |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HARMONIE | 1,07 | 1,09 | 1,06 | 1,08 | 1,12 | 1,09 | 1,16 | 1,11 | 0,98 | 1,18 | 1,00 | 0,99 |
| ICON-D2 | 0,95 | 1,02 | 0,92 | 1,00 | 0,92 | 0,93 | 0,84 | 0,81 | 0,83 | 0,77 | 0,86 | 0,73 |

Runs zijn er om de 3 uur; aanlooptijd 1, 4, 7 en 10 u is dus steeds het uur na de start van een run om 00, 03, ... UTC +1 u, enzovoort. Per uur is de steekproef een derde van die per klasse.

### Temperatuur per aanlooptijd

| Aanlooptijd | Paren | HARMONIE bias | ICON-D2 bias | HARMONIE MAE | ICON-D2 MAE | Verschil MAE H − I (95%-BI) | Oordeel |
|---|---|---|---|---|---|---|---|
| 1–3 u | 40554 | 0,58 | −0,09 | 1,12 | 0,71 | 0,40 (0,38 – 0,43) | ICON-D2 beter |
| 4–6 u | 40554 | 0,61 | −0,12 | 1,18 | 0,82 | 0,36 (0,34 – 0,39) | ICON-D2 beter |
| 7–9 u | 40554 | 0,64 | −0,13 | 1,22 | 0,86 | 0,36 (0,33 – 0,39) | ICON-D2 beter |
| 10–12 u | 40554 | 0,67 | −0,11 | 1,25 | 0,88 | 0,37 (0,34 – 0,40) | ICON-D2 beter |
| 13–24 u | 162216 | 0,70 | −0,06 | 1,30 | 0,92 | 0,38 (0,35 – 0,41) | ICON-D2 beter |
| 25–48 u | 324432 | 0,74 | −0,03 | 1,42 | 1,03 | 0,39 (0,36 – 0,42) | ICON-D2 beter |

HARMONIE met zijn gemiddelde bias per aanlooptijd eraf (in-sample, dus een bovengrens van wat een vaste correctie oplevert):

1–3 u: RMSE 1,57 → 1,46 (ICON-D2 0,98); 4–6 u: RMSE 1,66 → 1,54 (ICON-D2 1,12); 7–9 u: RMSE 1,71 → 1,58 (ICON-D2 1,17); 10–12 u: RMSE 1,74 → 1,60 (ICON-D2 1,19); 13–24 u: RMSE 1,80 → 1,66 (ICON-D2 1,24); 25–48 u: RMSE 1,96 → 1,82 (ICON-D2 1,39).

### Temperatuur overdag en ’s nachts (aanlooptijd 1–48 u)

| Deel | HARMONIE bias | ICON-D2 bias | HARMONIE MAE | ICON-D2 MAE | Verschil H − I (95%-BI) |
|---|---|---|---|---|---|
| overdag (7–16 UTC) | 0,46 | −0,24 | 1,26 | 0,94 | 0,32 (0,29 – 0,36) |
| nacht | 0,87 | 0,08 | 1,39 | 0,96 | 0,43 (0,40 – 0,46) |

### Per maand

| Maand | Dagen | H-ratio 1–3 u | H-ratio 4–6 u | H-ratio 25–48 u | I-ratio 4–6 u | Temp-MAE H (1–48 u) | Temp-MAE I | Bias H | Bias I |
|---|---|---|---|---|---|---|---|---|---|
| 2026-04 | 9 | 0,64 | 1,18 | 0,41 | 2,82 | 1,23 | 0,82 | 0,89 | −0,27 |
| 2026-05 | 31 | 1,02 | 0,95 | 1,17 | 1,14 | 1,43 | 1,03 | 0,77 | −0,16 |
| 2026-06 | 30 | 1,04 | 1,06 | 0,88 | 0,93 | 1,39 | 0,96 | 0,59 | −0,12 |
| 2026-07 | 31 | 0,64 | 0,75 | 0,86 | 0,34 | 1,38 | 0,94 | 0,93 | 0,01 |
| 2026-08 | 31 | 1,23 | 1,25 | 1,09 | 0,95 | 1,48 | 1,02 | 0,87 | −0,02 |
| 2026-09 | 30 | 1,09 | 1,16 | 1,05 | 0,86 | 1,14 | 0,87 | 0,37 | −0,11 |
| 2026-10 | 11 | 1,24 | 1,22 | 1,42 | 1,05 | 1,41 | 0,93 | 0,87 | 0,19 |
| 2026-11 | 17 | 0,97 | 1,04 | 1,13 | 0,96 | 1,07 | 0,90 | 0,39 | 0,10 |
