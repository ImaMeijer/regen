# Verificatie bewolking: HARMONIE tegen het ECMWF-ensemble

Sinds 24 december 2026. Opvolger van de iconen-check (`iconen.md`, afgesloten). De taak `regen-iconen-check` draait elke dag het script en vult dit bestand, tot 1 maart 2027.

**De vraag.** De app haalt de bewolkingsicoontjes van de eerste dagen uit HARMONIE. Zouden ze vaker kloppen als de bewolking uit het ECMWF-ensemble kwam, terwijl regen en mist van HARMONIE blijven?

**Aanleiding.** In de iconen-check (Schiphol, 19 november t/m 21 december) had HARMONIE 109 en ECMWF 133 goed van de 194 uren waarin geen van beide regen of mist gaf. Altijd "bewolkt" zeggen gaf er 115 goed. Dat was één station in een donkere maand, met verwachtingen die korter van tevoren kwamen dan de app ze heeft. Schiphol doet daarom hier niet mee: het vermoeden komt daarvandaan en moet ergens anders kloppen.

**Script en ruwe data:** `C:\Users\ImaMeijer\Documents\Brain\Prive\Regenapp\verificatie\bewolking\bewolking.py`, met alles wat het ophaalt in `data\` ernaast.

**Wat er gemeten wordt**
- Drie stations: Vlissingen (kust), De Bilt (midden) en Maastricht (zuidoost).
- **Een dag vooraf** (telt voor het oordeel): elke ochtend bewaart het script de verwachting voor morgen van de eigen server, dus wat de app op dat moment zou tonen. Zo'n momentopname is achteraf niet meer op te halen; een dag waarop de taak niet draait, ontbreekt.
- **Kort tevoren** (tweede blik): de laatste run uit Open-Meteo, vanaf 20 december. Die is verser dan wat de app ooit heeft, vooral bij ECMWF.
- Per licht uur het icoon volgens de regels van app.js. Bij ECMWF de middelste van de leden. Uren waarin HARMONIE neerslag of mist geeft tellen niet mee: daar verandert het icoon niet.
- Het dagicoon: `dayKindOf` over de lichte uren, met in beide gevallen de regen en mist van HARMONIE.
- De meting is die van de iconen-check: N ≤ 2 zonnig, 3–5 half bewolkt, ≥ 6 dunne bewolking bij zon ≥ 0,60 van een heldere hemel (satelliet) en minstens 0,3 uur zon, anders bewolkt.
- Grof fout: open lucht (zonnig of half bewolkt) tegen een dicht dek, of andersom.
- Het KNMI-ensemble wordt in de momentopname bewaard maar niet beoordeeld. Wint ECMWF, dan is daarmee na te gaan of een ensemble van het KNMI zelf hetzelfde oplevert.

**Beslisregel** (vastgelegd op 24 december 2026, vóór de eerste momentopname een meting had)

ECMWF is beter voor de bewolking als op de momentopnames van een dag vooraf alle vier gelden:
1. vaker goed dan HARMONIE, met een betrouwbaarheidsinterval helemaal boven 0 (bootstrap per dag);
2. beter op minstens twee van de drie stations;
3. minder grove fouten dan HARMONIE;
4. niet slechter op de uren die niet bewolkt waren (minstens 30 uren), zodat een model niet wint door altijd grijs te zijn.

De stand noemt ook hoeveel uren "altijd bewolkt" goed zou hebben. Dat is een ijkpunt en geen voorwaarde: in een grijze periode wint dat van elk model.

Er zijn twee momenten: een tussenoordeel na 28 dagen met momentopname en meting (interval van 99 %, strenger omdat er dan twee keer gekeken wordt) en een eindoordeel vanaf 1 maart 2027 (95 %). Het oordeel geldt voor de winter; voor de zomer, met stapelwolken, moet het opnieuw. De app wordt hier niet aangepast: dat beslist Ima.

**Beperkingen**
- N komt van een automatische wolkenmeter recht boven het station, niet van iemand die de hele lucht bekijkt.
- Verandert een icoonregel in app.js, dan meldt het script dat met "Let op".

---

## Logboek

- **24 december 2026 (opzet):** script geschreven. De iconen zijn op 48.000 willekeurige gevallen gelijk aan die van app.js, en de iconen-check van Schiphol (19 november t/m 21 december) komt er op alle 260 vergeleken uren gelijk uit. Eerste momentopname: die voor 25 december.

---

## Stand

_Bijgewerkt door het script op 26-12-2026._

**Oordeel (een dag vooraf):** nog niet te zeggen: 0 van de 28 dagen voor het tussenoordeel.

Momentopnames: 3 bewaard, 0 met meting; nog zonder meting: 2026-12-25, 2026-12-26, 2026-12-27.

### Een dag vooraf

Nog geen dagen met verwachting en meting.

### Kort tevoren

Dagen: 5. Lichte uren: 94, zonder de uren waarin HARMONIE neerslag of mist geeft.

| | Uren | HARMONIE goed | ECMWF goed | Altijd "bewolkt" goed | HARMONIE grof fout | ECMWF grof fout |
|---|---|---|---|---|---|---|
| Alle stations | 94 | 59 (63 %) | 79 (84 %) | 79 (84 %) | 11 (12 %) | 3 (3 %) |
| Vlissingen (kust) | 26 | 18 (69 %) | 22 (85 %) | 20 (77 %) | 1 (4 %) | 1 (4 %) |
| De Bilt (midden) | 32 | 18 (56 %) | 30 (94 %) | 30 (94 %) | 6 (19 %) | 0 (0 %) |
| Maastricht (zuidoost) | 36 | 23 (64 %) | 27 (75 %) | 29 (81 %) | 4 (11 %) | 2 (6 %) |
| Gemeten bewolkt | 79 | 57 (72 %) | 77 (97 %) | 79 (100 %) | 11 (14 %) | 2 (3 %) |
| Gemeten niet bewolkt | 15 | 2 (13 %) | 2 (13 %) | 0 (0 %) | 0 (0 %) | 1 (7 %) |

- Verschil ECMWF − HARMONIE: +21,3 procentpunt (95%-interval +7,8 tot +37,2).
- Dagicoon goed (dagen zonder regenicoon): HARMONIE 12 van 13 (92 %), ECMWF 13 van 13 (100 %).

| Dag | Vlissingen | De Bilt | Maastricht |
|---|---|---|---|
| 24-12 | bewolkt; uren goed H 5, E 5 van 7; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 3, E 4 van 6; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 7, E 7 van 8; dag H bewolkt ✓, E bewolkt ✓ |
| 23-12 | bewolkt; uren goed H 6, E 6 van 7; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 8, E 8 van 8; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 4, E 5 van 6; dag H bewolkt ✓, E bewolkt ✓ |
| 22-12 | bewolkt; uren goed H 1, E 1 van 1; dag H regen ✗, E regen ✗ | bewolkt; uren goed H 3, E 7 van 7; dag H half bewolkt ✗, E bewolkt ✓ | bewolkt; uren goed H 3, E 7 van 8; dag H bewolkt ✓, E bewolkt ✓ |
| 21-12 | bewolkt; uren goed H 2, E 6 van 7; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 1, E 5 van 5; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 6, E 4 van 6; dag H bewolkt ✓, E bewolkt ✓ |
| 20-12 | bewolkt; uren goed H 4, E 4 van 4; dag H regen ✗, E regen ✗ | bewolkt; uren goed H 3, E 6 van 6; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 3, E 4 van 8; dag H bewolkt ✓, E bewolkt ✓ |
