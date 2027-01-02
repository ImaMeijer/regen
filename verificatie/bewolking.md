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
- **2 januari 2027:** de momentopnames voor 1 en 2 januari ontbreken, omdat de taak op 31 december en 1 januari niet draaide. Die twee dagen tellen niet mee voor "een dag vooraf" en zijn niet meer in te halen. De momentopname voor 3 januari is bewaard.

---

## Stand

_Bijgewerkt door het script op 2-1-2027._

**Oordeel (een dag vooraf):** nog niet te zeggen: 6 van de 28 dagen voor het tussenoordeel.

Momentopnames: 8 bewaard, 6 met meting; nog zonder meting: 2026-12-31, 2027-01-03.

### Een dag vooraf

Dagen: 6. Lichte uren: 121, zonder de uren waarin HARMONIE neerslag of mist geeft.

| | Uren | HARMONIE goed | ECMWF goed | Altijd "bewolkt" goed | HARMONIE grof fout | ECMWF grof fout |
|---|---|---|---|---|---|---|
| Alle stations | 121 | 91 (75 %) | 73 (60 %) | 93 (77 %) | 15 (12 %) | 19 (16 %) |
| Vlissingen (kust) | 43 | 31 (72 %) | 24 (56 %) | 31 (72 %) | 5 (12 %) | 8 (19 %) |
| De Bilt (midden) | 45 | 34 (76 %) | 30 (67 %) | 34 (76 %) | 5 (11 %) | 4 (9 %) |
| Maastricht (zuidoost) | 33 | 26 (79 %) | 19 (58 %) | 28 (85 %) | 5 (15 %) | 7 (21 %) |
| Gemeten bewolkt | 93 | 82 (88 %) | 61 (66 %) | 93 (100 %) | 9 (10 %) | 19 (20 %) |
| Gemeten niet bewolkt | 28 | 9 (32 %) | 12 (43 %) | 0 (0 %) | 6 (21 %) | 0 (0 %) |

- Verschil ECMWF − HARMONIE: −14,9 procentpunt (95%-interval −33,3 tot +2,1).
- Dagicoon goed (dagen zonder regenicoon): HARMONIE 14 van 15 (93 %), ECMWF 10 van 15 (67 %).

| Dag | Vlissingen | De Bilt | Maastricht |
|---|---|---|---|
| 30-12 | bewolkt; uren goed H 3, E 3 van 3; dag H regen ✗, E regen ✗ | bewolkt; uren goed H 7, E 7 van 7; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 0, E 0 van 0; dag H regen ✗, E regen ✗ |
| 29-12 | bewolkt; uren goed H 6, E 2 van 8; dag H bewolkt ✓, E half bewolkt ✗ | bewolkt; uren goed H 6, E 3 van 6; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 6, E 2 van 6; dag H bewolkt ✓, E bewolkt ✓ |
| 28-12 | half bewolkt; uren goed H 4, E 2 van 8; dag H half bewolkt ✓, E half bewolkt ✓ | bewolkt; uren goed H 2, E 1 van 8; dag H bewolkt ✓, E half bewolkt ✗ | bewolkt; uren goed H 2, E 1 van 3; dag H regen ✗, E regen ✗ |
| 27-12 | half bewolkt; uren goed H 2, E 3 van 8; dag H half bewolkt ✓, E dunne bewolking ✗ | half bewolkt; uren goed H 3, E 3 van 8; dag H half bewolkt ✓, E dunne bewolking ✗ | bewolkt; uren goed H 2, E 4 van 8; dag H half bewolkt ✗, E dunne bewolking ✗ |
| 26-12 | bewolkt; uren goed H 8, E 7 van 8; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 8, E 8 van 8; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 8, E 4 van 8; dag H bewolkt ✓, E bewolkt ✓ |
| 25-12 | bewolkt; uren goed H 8, E 7 van 8; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 8, E 8 van 8; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 8, E 8 van 8; dag H bewolkt ✓, E bewolkt ✓ |

### Kort tevoren

Dagen: 11. Lichte uren: 186, zonder de uren waarin HARMONIE neerslag of mist geeft.

| | Uren | HARMONIE goed | ECMWF goed | Altijd "bewolkt" goed | HARMONIE grof fout | ECMWF grof fout |
|---|---|---|---|---|---|---|
| Alle stations | 186 | 128 (69 %) | 139 (75 %) | 145 (78 %) | 19 (10 %) | 12 (6 %) |
| Vlissingen (kust) | 59 | 41 (69 %) | 40 (68 %) | 41 (69 %) | 5 (8 %) | 4 (7 %) |
| De Bilt (midden) | 66 | 45 (68 %) | 54 (82 %) | 54 (82 %) | 8 (12 %) | 2 (3 %) |
| Maastricht (zuidoost) | 61 | 42 (69 %) | 45 (74 %) | 50 (82 %) | 6 (10 %) | 6 (10 %) |
| Gemeten bewolkt | 145 | 116 (80 %) | 127 (88 %) | 145 (100 %) | 16 (11 %) | 9 (6 %) |
| Gemeten niet bewolkt | 41 | 12 (29 %) | 12 (29 %) | 0 (0 %) | 3 (7 %) | 3 (7 %) |

- Verschil ECMWF − HARMONIE: +5,9 procentpunt (95%-interval −7,4 tot +20,2).
- Dagicoon goed (dagen zonder regenicoon): HARMONIE 22 van 26 (85 %), ECMWF 21 van 26 (81 %).

| Dag | Vlissingen | De Bilt | Maastricht |
|---|---|---|---|
| 30-12 | bewolkt; uren goed H 0, E 0 van 0; dag H regen ✗, E regen ✗ | bewolkt; uren goed H 0, E 0 van 0; dag H regen ✗, E regen ✗ | bewolkt; uren goed H 1, E 1 van 1; dag H regen ✗, E regen ✗ |
| 29-12 | bewolkt; uren goed H 3, E 3 van 5; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 5, E 5 van 5; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 1, E 1 van 1; dag H regen ✗, E regen ✗ |
| 28-12 | half bewolkt; uren goed H 5, E 1 van 7; dag H bewolkt ✗, E dunne bewolking ✗ | bewolkt; uren goed H 2, E 2 van 6; dag H bewolkt ✓, E half bewolkt ✗ | bewolkt; uren goed H 3, E 0 van 3; dag H regen ✗, E regen ✗ |
| 27-12 | half bewolkt; uren goed H 3, E 3 van 8; dag H bewolkt ✗, E bewolkt ✗ | half bewolkt; uren goed H 5, E 3 van 8; dag H half bewolkt ✓, E dunne bewolking ✗ | bewolkt; uren goed H 2, E 4 van 8; dag H half bewolkt ✗, E half bewolkt ✗ |
| 26-12 | bewolkt; uren goed H 8, E 6 van 8; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 8, E 7 van 8; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 8, E 8 van 8; dag H bewolkt ✓, E bewolkt ✓ |
| 25-12 | bewolkt; uren goed H 4, E 5 van 5; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 7, E 7 van 7; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 4, E 4 van 4; dag H bewolkt ✓, E bewolkt ✓ |
| 24-12 | bewolkt; uren goed H 5, E 5 van 7; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 3, E 4 van 6; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 7, E 7 van 8; dag H bewolkt ✓, E bewolkt ✓ |
| 23-12 | bewolkt; uren goed H 6, E 6 van 7; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 8, E 8 van 8; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 4, E 5 van 6; dag H bewolkt ✓, E bewolkt ✓ |
| 22-12 | bewolkt; uren goed H 1, E 1 van 1; dag H regen ✗, E regen ✗ | bewolkt; uren goed H 3, E 7 van 7; dag H half bewolkt ✗, E bewolkt ✓ | bewolkt; uren goed H 3, E 7 van 8; dag H bewolkt ✓, E bewolkt ✓ |
| 21-12 | bewolkt; uren goed H 2, E 6 van 7; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 1, E 5 van 5; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 6, E 4 van 6; dag H bewolkt ✓, E bewolkt ✓ |
| 20-12 | bewolkt; uren goed H 4, E 4 van 4; dag H regen ✗, E regen ✗ | bewolkt; uren goed H 3, E 6 van 6; dag H bewolkt ✓, E bewolkt ✓ | bewolkt; uren goed H 3, E 4 van 8; dag H bewolkt ✓, E bewolkt ✓ |
