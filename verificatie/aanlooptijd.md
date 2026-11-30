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

---

## Lopende stand

_Bijgewerkt op 23 november 2026, 126 dagen (2026-04-22 t/m 2026-11-20)._

- **Spin-up (F7): nog steeds niet bevestigd voor wat de app toont.** De indicator van HARMONIE is 0,98 (BI 0,88 – 1,08) op 4–6 u en 0,96 (BI 0,87 – 1,05) op 7–9 u: minder dan 15 % van 1 af en het BI bevat 1. Op 1–3 u 0,97 (0,86 – 1,06). Met 29 dagen extra (eind juli, eerste helft augustus) is het beeld vrijwel gelijk aan gisteren.
- **Per maand nog steeds geen vaste kant, en de zomer wijst eerder naar te droog vlak na de start.** H-ratio 4–6 u gedeeld door 25–48 u: mei 0,81, juni 1,20, juli 0,87, augustus 0,52, november 0,94. Augustus (16 dagen) is HARMONIE op 1–6 u veel te droog (0,34–0,38) en op 25–48 u ook (0,73); waarschijnlijk een paar buiendagen met weinig regen in totaal, dus nog niet te zeggen of dat een zomerpatroon is. Het patroon "te nat vlak na de start" uit de oktobermeting ziet geen enkele maand.
- **HARMONIE is in hoeveelheid vrijwel zuiver (0,96–1,01 op alle aanlooptijden) maar geeft te vaak regen** (1,22–1,35 keer zoveel natte uren). ICON-D2 wordt na 6 uur te droog: 0,84 (0,74 – 0,94) op 7–9 u en 0,74 (0,66 – 0,82) op 13–24 u; zijn indicator op 10–24 u (0,83–0,85) sluit 1 wel uit, maar dat speelt na het venster dat de app van HARMONIE toont.
- **Temperatuur: ICON-D2 blijft op elke aanlooptijd significant beter.** MAE HARMONIE 1,18–1,50 °C tegen ICON-D2 0,73–1,06 °C; verschil 0,41–0,44 °C (bijv. 4–6 u: 0,41; BI 0,37 – 0,44). Overdag 0,41 (0,36 – 0,45), 's nachts 0,46 (0,42 – 0,50). In elke maand is ICON-D2 beter.
- **De warme bias van HARMONIE is in de zomer het grootst:** +0,93 °C in juli en +1,49 °C in augustus (MAE 1,82 tegen 1,13), tegen +0,24 °C in november. Het verschil 's nachts is groter geworden door de zomernachten. Of HARMONIE in herfst en winter dichterbij komt, moet blijken als september–oktober en de winter binnen zijn.
- **Nog voorlopig:** 17 augustus t/m 11 november ontbreekt nog (87 dagen), dus de herfst en de periode van de oktobermeting zitten er nog niet in.

Periode 2026-04-22 t/m 2026-11-20: 126 dagen, 1134 station-dagen, 9 stations. Paren: elk uur dat beide modellen (zelfde run, zelfde aanlooptijd) en de KNMI-waarneming hebben.

### Neerslag per aanlooptijd (verwacht ÷ gemeten; 1,00 = zuiver)

| Aanlooptijd | Paren | Gemeten natte uren | HARMONIE ratio (95%-BI) | ICON-D2 ratio (95%-BI) | HARMONIE natte uren ÷ gemeten | ICON-D2 natte uren ÷ gemeten |
|---|---|---|---|---|---|---|
| 1–3 u | 26946 | 1859 | 0,98 (0,86 – 1,09) | 0,95 (0,87 – 1,05) | 1,22 | 1,15 |
| 4–6 u | 26946 | 1847 | 0,99 (0,87 – 1,11) | 0,97 (0,87 – 1,06) | 1,28 | 1,19 |
| 7–9 u | 26946 | 1839 | 0,97 (0,87 – 1,07) | 0,84 (0,74 – 0,94) | 1,33 | 1,10 |
| 10–12 u | 26946 | 1851 | 0,96 (0,86 – 1,09) | 0,75 (0,67 – 0,85) | 1,33 | 1,04 |
| 13–24 u | 107784 | 7259 | 0,97 (0,87 – 1,07) | 0,74 (0,66 – 0,82) | 1,35 | 1,05 |
| 25–48 u | 215568 | 14702 | 1,01 (0,91 – 1,12) | 0,89 (0,80 – 0,99) | 1,34 | 1,15 |

### Spin-up-indicator: ratio op korte aanlooptijd ÷ ratio op 25–48 u

Boven 1: het model geeft vlak na de start relatief meer regen dan een dag later; onder 1: minder. Het BI sluit 1 uit = significant.

| Aanlooptijd | HARMONIE (95%-BI) | ICON-D2 (95%-BI) |
|---|---|---|
| 1–3 u | 0,97 (0,86 – 1,06) | 1,06 (0,96 – 1,19) |
| 4–6 u | 0,98 (0,88 – 1,08) | 1,08 (0,98 – 1,21) |
| 7–9 u | 0,96 (0,87 – 1,05) | 0,94 (0,83 – 1,06) |
| 10–12 u | 0,95 (0,86 – 1,06) | 0,85 (0,77 – 0,94) |
| 13–24 u | 0,96 (0,90 – 1,02) | 0,83 (0,77 – 0,89) |

### HARMONIE-neerslag per uur aanlooptijd (ratio verwacht ÷ gemeten)

| Model | 1 u | 2 u | 3 u | 4 u | 5 u | 6 u | 7 u | 8 u | 9 u | 10 u | 11 u | 12 u |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HARMONIE | 0,95 | 1,00 | 0,98 | 0,98 | 1,05 | 0,94 | 1,02 | 1,01 | 0,88 | 1,05 | 0,90 | 0,93 |
| ICON-D2 | 0,95 | 1,00 | 0,89 | 1,07 | 0,93 | 0,90 | 0,87 | 0,84 | 0,80 | 0,74 | 0,83 | 0,69 |

Runs zijn er om de 3 uur; aanlooptijd 1, 4, 7 en 10 u is dus steeds het uur na de start van een run om 00, 03, ... UTC +1 u, enzovoort. Per uur is de steekproef een derde van die per klasse.

### Temperatuur per aanlooptijd

| Aanlooptijd | Paren | HARMONIE bias | ICON-D2 bias | HARMONIE MAE | ICON-D2 MAE | Verschil MAE H − I (95%-BI) | Oordeel |
|---|---|---|---|---|---|---|---|
| 1–3 u | 26946 | 0,69 | −0,11 | 1,18 | 0,73 | 0,44 (0,41 – 0,48) | ICON-D2 beter |
| 4–6 u | 26946 | 0,72 | −0,16 | 1,24 | 0,84 | 0,41 (0,37 – 0,44) | ICON-D2 beter |
| 7–9 u | 26946 | 0,76 | −0,17 | 1,29 | 0,88 | 0,41 (0,37 – 0,45) | ICON-D2 beter |
| 10–12 u | 26946 | 0,79 | −0,15 | 1,32 | 0,89 | 0,42 (0,38 – 0,46) | ICON-D2 beter |
| 13–24 u | 107784 | 0,82 | −0,10 | 1,37 | 0,94 | 0,43 (0,39 – 0,47) | ICON-D2 beter |
| 25–48 u | 215568 | 0,88 | −0,05 | 1,50 | 1,06 | 0,44 (0,40 – 0,49) | ICON-D2 beter |

HARMONIE met zijn gemiddelde bias per aanlooptijd eraf (in-sample, dus een bovengrens van wat een vaste correctie oplevert):

1–3 u: RMSE 1,65 → 1,50 (ICON-D2 1,01); 4–6 u: RMSE 1,73 → 1,57 (ICON-D2 1,15); 7–9 u: RMSE 1,79 → 1,62 (ICON-D2 1,20); 10–12 u: RMSE 1,82 → 1,64 (ICON-D2 1,21); 13–24 u: RMSE 1,87 → 1,69 (ICON-D2 1,27); 25–48 u: RMSE 2,05 → 1,85 (ICON-D2 1,42).

### Temperatuur overdag en ’s nachts (aanlooptijd 1–48 u)

| Deel | HARMONIE bias | ICON-D2 bias | HARMONIE MAE | ICON-D2 MAE | Verschil H − I (95%-BI) |
|---|---|---|---|---|---|
| overdag (7–16 UTC) | 0,70 | −0,24 | 1,38 | 0,97 | 0,41 (0,36 – 0,45) |
| nacht | 0,92 | 0,03 | 1,43 | 0,97 | 0,46 (0,42 – 0,50) |

### Per maand

| Maand | Dagen | H-ratio 1–3 u | H-ratio 4–6 u | H-ratio 25–48 u | I-ratio 4–6 u | Temp-MAE H (1–48 u) | Temp-MAE I | Bias H | Bias I |
|---|---|---|---|---|---|---|---|---|---|
| 2026-04 | 9 | 0,64 | 1,18 | 0,41 | 2,82 | 1,23 | 0,82 | 0,89 | −0,27 |
| 2026-05 | 31 | 1,02 | 0,95 | 1,17 | 1,14 | 1,43 | 1,03 | 0,77 | −0,16 |
| 2026-06 | 30 | 1,04 | 1,06 | 0,88 | 0,93 | 1,39 | 0,96 | 0,59 | −0,12 |
| 2026-07 | 31 | 0,64 | 0,75 | 0,86 | 0,34 | 1,38 | 0,94 | 0,93 | 0,01 |
| 2026-08 | 16 | 0,34 | 0,38 | 0,73 | 1,35 | 1,82 | 1,13 | 1,49 | −0,11 |
| 2026-11 | 9 | 0,98 | 1,05 | 1,12 | 0,97 | 0,97 | 0,81 | 0,24 | 0,17 |
