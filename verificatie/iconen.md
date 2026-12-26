# Verificatie weericoontjes (dunne bewolking)

> **Afgesloten op 24 december 2026.** De vraag of de icoonregels van versie 37 beter zijn dan die van versie 36 is beantwoord: ja. Over 33 dagen (19 november t/m 21 december) had nieuw per uur 115 tegen 105 van 211 goed bij HARMONIE en 143 tegen 118 van 209 bij ECMWF; waar ze bij HARMONIE verschilden, had nieuw 12 keer gelijk en oud 2 keer. Het dagicoon van HARMONIE maakte geen verschil van betekenis (20 tegen 21 van 33). De grenzen blijven zoals ze zijn. Niet getoetst: een sluierdag na 1 december, en andere stations dan Schiphol.
> Wat de meeste uren kost is de bewolking van HARMONIE zelf. Daarover gaat de opvolger: `bewolking.md`.

Dagelijkse check van de icoonregel `forecastKind` (app.js, versie 20) tegen waarnemingen, 6 t/m 12 november 2026.
De taak `regen-iconen-check` vult dit bestand; per dag één sectie, onderaan een lopende stand.

**Wat er getoetst wordt**
- De grenzen `THIN_SUN` (nu 0,60 en 0,85): bij een (bijna) dichte lucht (modelbewolking ≥ 70%) het deel van de zon van een heldere hemel dat doorkomt. ≥ 0,85 half bewolkt, 0,60–0,85 dunne bewolking, < 0,60 bewolkt.
- De grenzen voor de bewolking zelf (30% en 70%).
- Of het icoon van een uur en van een dag (mediaan van de lichte uren) klopt met wat er werkelijk was.

**Waarnemingen**
- KNMI-uurgegevens Schiphol (station 240): N bewolking in achtsten (9 = hemel onzichtbaar), SQ zonneschijnduur in 0,1 uur, Q globale straling in J/cm² per uur. Komen met een paar dagen vertraging.
- Satellietstraling (Open-Meteo, EUMETSAT): globaal en direct, per uur, voor Schiphol.

**Waargenomen klasse per uur (afgesproken maat)**
- N ≤ 2: zonnig · N 3–5: half bewolkt
- N ≥ 6 en zon ≥ 0,60 van een heldere hemel (satelliet) en SQ ≥ 3: dunne bewolking
- N ≥ 6 anders: bewolkt
- Neerslag wordt hier niet getoetst.

---

## 2026-11-03 (gecheckt op 2026-11-06)

Eerste dag waarvoor de KNMI-uurgegevens compleet waren (4 en 5 november nog leeg). HARMONIE via Open-Meteo (run van kort tevoren), ECMWF-ensemble 50 leden. Lichte uren: 8 t/m 16 u lokaal (zon in het midden van het uur boven de horizon).

| Uur (lokaal) | N | SQ | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 0 | 0,55 | 0,52 | 76 (laag 75) | 0,20 | regen (0,1 mm; niet getoetst) | bewolkt | bewolkt | – |
| 9 u | 8 | 0 | 0,40 | 0,42 | 36 | 0,88 | half bewolkt | bewolkt | bewolkt | ✗ |
| 10 u | 8 | 0 | 0,35 | 0,31 | 44 | 0,82 | half bewolkt | bewolkt | bewolkt | ✗ |
| 11 u | 8 | 2 | 0,45 | 0,56 | 60 | 0,29 | half bewolkt | bewolkt | bewolkt | ✗ |
| 12 u | 8 | 1 | 0,38 | 0,45 | 25 | 0,92 | zonnig | bewolkt | bewolkt | ✗ |
| 13 u | 8 | 0 | 0,21 | 0,22 | 1 | 0,71 | zonnig | bewolkt | bewolkt | ✗ |
| 14 u | 8 | 0 | 0,23 | 0,32 | 8 | 0,77 | zonnig | bewolkt | bewolkt | ✗ |
| 15 u | 7 | 0 | 0,23 | 0,25 | 16 | 0,96 | zonnig | half bewolkt | bewolkt | ✗ |
| 16 u | 8 | 2 | 0,70 | 0,53 | 12 | – (zon 4°) | zonnig | half bewolkt | bewolkt | ✗ |

- Direct-fractie satelliet: 0,00–0,05 in elk uur, dus de hele dag geen directe zon. Bewolking ECMWF (gemiddelde van de leden): 90 % tot 13 u, 86 / 75 / 60 / 46 % daarna.
- **Dagicoon:** HARMONIE zonnig · ECMWF bewolkt · waargenomen bewolkt. ECMWF ✓, HARMONIE ✗.
- **Overeenstemming per uur:** HARMONIE 0 van 8 getoetste uren (0 %; het regenuur van 8 u niet geteld) · ECMWF 7 van 9 (78 %; de twee missers zijn de late uren 15 en 16 u, waarin het ensemble al opklaarde).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 8 van 9 uren verkeerd, ECMWF 2 van 9.
- **Gevoeligheid THIN_SUN:** geen enkel HARMONIE-uur met bewolking ≥ 70 % en zon > 6°, dus deze dag zegt niets over de grenzen. Voor ECMWF geeft elk paar uit {0,50…0,70} × {0,80…0,90} dezelfde 7 van 9: de leden met een dichte lucht hadden k 0,19–0,72 met mediaan 0,36–0,47, ruim onder elke ondergrens. Beste paar van de dag: n.v.t. (alle gelijk; huidige 0,60/0,85 scoort hetzelfde).
- **Wat opviel:** een dichte stratusdag (N = 8, k_sat 0,2–0,45, geen directe zon). HARMONIE liet het dek dat het 's nachts nog had vanaf 9 u oplossen en zag een zonnige middag (k_model 0,7–0,96); het ensemble hield de lucht dicht en had gelijk. Zo'n miss zit in de bewolking zelf, niet in de dunne-bewolkingsregel; de app zou de hele middag een zon hebben getoond.

## 2026-11-05 (gecheckt op 2026-11-07)

Laatste dag met complete KNMI-uurgegevens (6 november nog leeg; 4 november is wel compleet en kan bij een volgende check nog mee). HARMONIE via Open-Meteo (run van kort tevoren), ECMWF-ensemble 51 leden (controle + 50). Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 0 | 7 | 0,93 | 1,14 | 0 | – (zon 5°) | zonnig | zonnig | zonnig | ✓ |
| 9 u | 0 | 10 | 0,90 | 0,98 | 0 | 1,00 | zonnig | zonnig | zonnig | ✓ |
| 10 u | 0 | 10 | 0,99 | 0,94 | 0 | 1,01 | zonnig | zonnig | zonnig | ✓ |
| 11 u | 0 | 10 | 1,01 | 1,02 | 0 | 1,01 | zonnig | zonnig | zonnig | ✓ |
| 12 u | 0 | 10 | 1,00 | 1,02 | 0 | 1,03 | zonnig | zonnig | zonnig | ✓ |
| 13 u | 0 | 10 | 0,98 | 0,96 | 0 | 1,04 | zonnig | zonnig | zonnig | ✓ |
| 14 u | 0 | 10 | 0,91 | 1,00 | 0 | 1,02 | zonnig | zonnig | zonnig | ✓ |
| 15 u | 0 | 10 | 0,80 | 0,99 | 0 | 1,02 | zonnig | zonnig | zonnig | ✓ |
| 16 u | 0 | 5 | 1,01 | 1,26 | 0 | – (zon 4°) | zonnig | zonnig | zonnig | ✓ |

- Direct-fractie satelliet: 0,22–0,71 (midden van de dag ≈ 0,7), geen neerslag. Bewolking ECMWF (gemiddelde van de leden): 1–8 %, geen enkel lid met een dichte lucht.
- **Dagicoon:** HARMONIE zonnig · ECMWF zonnig · waargenomen zonnig. Beide ✓.
- **Overeenstemming per uur:** HARMONIE 9 van 9 (100 %) · ECMWF 9 van 9 (100 %).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 0 van 9 verkeerd, ECMWF 0 van 9.
- **Gevoeligheid THIN_SUN:** geen enkel uur met modelbewolking ≥ 70 %, dus alle paren scoren gelijk (HARMONIE 0/0, ECMWF 9/9). Beste paar van de dag: n.v.t.
- **Wat opviel:** een wolkenloze dag (N = 0 van zonsopkomst tot -ondergang), door beide modellen goed gezien. Bruikbaar als ijkpunt voor de maat zelf: bij een heldere hemel komt HARMONIE op k ≈ 1,00–1,04 van Haurwitz, de satelliet op 0,90–1,01 en Schiphol op 0,94–1,02 (bij zon onder ~6° schiet k_knmi door naar 1,1–1,3). Een heldere lucht zit dus ruim boven de bovengrens 0,85, en die grens ligt in het model op ≈ 83 % van de eigen heldere hemel.

## 2026-11-06 (gecheckt op 2026-11-09)

Laatste dag met complete KNMI-uurgegevens (7 en 8 november nog leeg; 4 november is nog steeds compleet en kan mee zodra er geen nieuwere dag is). HARMONIE via Open-Meteo (run van kort tevoren), ECMWF-ensemble 51 leden. Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 0 | 7 | 0,93 | 1,12 | 6 | – (zon 5°) | zonnig | zonnig | zonnig | ✓ |
| 9 u | 0 | 10 | 0,85 | 0,95 | 12 (hoog 24) | 0,98 | zonnig | zonnig | zonnig | ✓ |
| 10 u | 0 | 10 | 0,98 | 0,94 | 14 | 1,00 | zonnig | zonnig | zonnig | ✓ |
| 11 u | 0 | 10 | 1,02 | 1,00 | 17 (hoog 33) | 1,01 | zonnig | zonnig | zonnig | ✓ |
| 12 u | 0 | 10 | 1,00 | 1,00 | 24 | 1,03 | zonnig | half bewolkt | zonnig | ✓ (ECMWF ✗) |
| 13 u | 8 | 10 | 0,96 | 0,97 | 48 (hoog 64) | 0,92 | half bewolkt | half bewolkt | dunne bewolking | ✗ |
| 14 u | 3 | 10 | 0,92 | 1,05 | 72 (hoog 62) | 0,92 | half bewolkt | half bewolkt | half bewolkt | ✓ |
| 15 u | 0 | 10 | 0,80 | 0,95 | 77 (hoog 100) | 0,94 | half bewolkt | half bewolkt | zonnig | ✗ |
| 16 u | 0 | 2 | 1,14 | 0,51 | 48 (hoog 45) | – (zon 4°) | half bewolkt | zonnig | zonnig | ✗ (ECMWF ✓) |

- Direct-fractie satelliet: 0,22–0,73 (midden van de dag ≈ 0,7, 15 u 0,24), geen neerslag. Laag en midden in HARMONIE de hele dag 0 %: alles wat het model zag was hoge bewolking. Bewolking ECMWF (gemiddelde van de leden): 11–28 % tot 12 u, dan 51 / 63 / 55 / 36 / 25 %.
- **Dagicoon:** HARMONIE zonnig · ECMWF zonnig · waargenomen zonnig. Beide ✓.
- **Overeenstemming per uur:** HARMONIE 6 van 9 (67 %) · ECMWF 6 van 9 (67 %).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 4 van 9 uren verkeerd (13, 14, 15 en 16 u), ECMWF 3 van 9 (12, 13 en 14 u).
- **Gevoeligheid THIN_SUN:** twee HARMONIE-uren met bewolking ≥ 70 % en zon > 6° (14 en 15 u), allebei met k_model 0,92–0,94, dus boven elke bovengrens uit de reeks: elk paar geeft 1 van 2 (14 u goed, 15 u fout). Voor ECMWF ook alle paren gelijk (6 van 9). Beste paar van de dag: n.v.t. (alle gelijk; huidige 0,60/0,85 scoort hetzelfde).
- **Wat opviel:** een heldere ochtend met 's middags een cirrussluier. Om 13 u gaf de waarnemer N = 8 bij 10 minuten zon per 10 en k_sat 0,96: een sluier waar de zon volledig doorheen kwam, volgens de maat "dunne bewolking", terwijl beide modellen met 48–63 % bewolking op half bewolkt uitkwamen. Om 15 u zag HARMONIE 100 % hoge bewolking en de waarnemer 0 achtsten; de satelliet zat ertussenin (k_sat 0,80, direct 0,24). De regel zelf deed het goed: bij k_model ≥ 0,92 onder een dichte modelhemel is half bewolkt de beste gok, en om 14 u klopte dat ook. Ook deze dag bevestigt het ijkpunt: heldere lucht k_model 0,98–1,03, k_sat 0,85–1,02, k_knmi 0,94–1,00.

## 2026-11-04 (gecheckt op 2026-11-09)

Ingehaalde dag: 7 en 8 november zijn bij het KNMI nog leeg en 6 november stond al in het logboek, dus de oudste complete dag die nog ontbrak. HARMONIE via Open-Meteo (run van kort tevoren). **ECMWF-ensemble niet beschikbaar:** de ensemble-API bewaart het verleden maar tot 5 november (alles vóór die dag komt als leeg terug), dus deze dag alleen HARMONIE. Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 4 | 7 | 0,92 | 1,10 | 36 (hoog 36) | – (zon 6°) | half bewolkt | – | half bewolkt | ✓ |
| 9 u | 8 | 10 | 0,84 | 0,98 | 48 (hoog 46) | 0,77 | half bewolkt | – | dunne bewolking | ✗ |
| 10 u | 8 | 8 | 0,98 | 0,79 | 63 (hoog 62) | 0,91 | half bewolkt | – | dunne bewolking | ✗ |
| 11 u | 8 | 8 | 0,94 | 0,84 | 76 (hoog 75) | 0,80 | dunne bewolking | – | dunne bewolking | ✓ |
| 12 u | 8 | 3 | 0,73 | 0,59 | 78 (hoog 78) | 0,85 | half bewolkt | – | dunne bewolking | ✗ |
| 13 u | 8 | 10 | 0,94 | 0,89 | 70 (hoog 70) | 0,64 | dunne bewolking | – | dunne bewolking | ✓ |
| 14 u | 8 | 5 | 0,65 | 0,78 | 60 (laag 24, hoog 35) | 0,85 | half bewolkt | – | dunne bewolking | ✗ |
| 15 u | 3 | 7 | 0,60 | 0,66 | 54 (laag 49) | 0,48 | half bewolkt | – | half bewolkt | ✓ |
| 16 u | 0 | 3 | 1,01 | 0,86 | 24 (laag 24) | – (zon 4°) | zonnig | – | zonnig | ✓ |

- Direct-fractie satelliet: 0,56–0,62 in de uren 10–13 u (bijna zoveel als bij een heldere hemel), 0,20–0,31 in de randuren, 0,05 om 15 u. Geen neerslag, ook niet in het model. Midden in HARMONIE de hele dag 0 %; laag pas vanaf 14 u.
- **Dagicoon:** HARMONIE half bewolkt · ECMWF – · waargenomen dunne bewolking. HARMONIE ✗.
- **Overeenstemming per uur:** HARMONIE 5 van 9 (56 %) · ECMWF n.v.t.
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 3 van 9 uren verkeerd (9, 10 en 14 u: 48–63 % waar de waarnemer 8 achtsten zag).
- **Gevoeligheid THIN_SUN:** drie HARMONIE-uren met bewolking ≥ 70 % en zon > 6° (11, 12 en 13 u), alle drie waargenomen als dunne bewolking, met k_model 0,80, 0,85 en 0,64. Huidige 0,60/0,85: 2 van 3 (12 u valt met precies 0,85 op half bewolkt). Bovengrens 0,80: 1 van 3; bovengrens 0,90: 3 van 3 bij ondergrens ≤ 0,60, 2 van 3 bij 0,65–0,70 (13 u met 0,64 valt dan op bewolkt). **Beste paar van de dag: 0,50–0,60 / 0,90 (3 van 3).** Voor het eerst een dag waarop de grenzen zelf meedoen.
- **Wat opviel:** een echte sluierdag. Van 9 tot 14 u gaf de waarnemer 8 achtsten bij 3–10 minuten zon per 10 en k_sat 0,65–0,98; de satelliet zag midden op de dag bijna evenveel directe zon als bij een heldere hemel. HARMONIE zag de sluier als alleen hoge bewolking (laag en midden 0 %), oplopend van 36 naar 78 % en weer terug, met k_model 0,64–0,91. Waar het model op ≥ 70 % zat, gaf de regel twee keer terecht dunne bewolking; om 12 u lag k_model met 0,85 precies op de bovengrens en werd het half bewolkt. De drie andere missers (9, 10 en 14 u) zitten in de bewolking zelf: een sluier van 48–63 % heet in de app half bewolkt, terwijl het voor de waarnemer een gesloten dunne lucht was. Dat is hetzelfde aandachtspunt als op 6 november, nu met drie uren meer.

## 2026-11-07 (gecheckt op 2026-11-10)

Laatste dag met complete KNMI-uurgegevens (8 en 9 november nog leeg). HARMONIE via Open-Meteo (run van kort tevoren), ECMWF-ensemble 51 leden. Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 0 | 1,07 | 0,65 | 88 (laag 53, hoog 67) | – (zon 5°) | bewolkt | bewolkt | bewolkt | ✓ |
| 9 u | 8 | 2 | 0,66 | 0,60 | 99 (laag 31, hoog 88) | 0,64 | dunne bewolking | dunne bewolking | bewolkt | ✗ |
| 10 u | 8 | 7 | 0,82 | 0,92 | 80 (hoog 80) | 0,66 | dunne bewolking | dunne bewolking | dunne bewolking | ✓ |
| 11 u | 8 | 8 | 0,93 | 0,78 | 56 (hoog 56) | 0,88 | half bewolkt | dunne bewolking | dunne bewolking | ✗ (ECMWF ✓) |
| 12 u | 8 | 2 | 0,64 | 0,47 | 54 (hoog 54) | 0,80 | half bewolkt | dunne bewolking | bewolkt | ✗ |
| 13 u | 8 | 5 | 0,60 | 0,70 | 50 (hoog 50) | 0,92 | half bewolkt | dunne bewolking | dunne bewolking | ✗ (ECMWF ✓) |
| 14 u | 8 | 5 | 0,51 | 0,65 | 53 (midden 6, hoog 50) | 0,87 | half bewolkt | dunne bewolking | bewolkt | ✗ |
| 15 u | 8 | 0 | 0,31 | 0,41 | 75 (midden 17, hoog 71) | 0,57 | bewolkt | dunne bewolking | bewolkt | ✓ (ECMWF ✗) |
| 16 u | 8 | 0 | 0,64 | 0,34 | 94 (midden 32, hoog 92) | – (zon 4°) | bewolkt | bewolkt | bewolkt | ✓ |

- Direct-fractie satelliet: 0,38–0,58 om 10 en 11 u, daarna 0,00–0,09 (8 u 0,44 bij een zon van 5°). Geen neerslag, ook niet in de modellen (geen enkel ensemblelid met ≥ 0,1 mm). Laag in HARMONIE alleen in de vroege ochtend (53 en 31 %), midden pas vanaf 14 u; van 10 tot 13 u zag het model alleen hoge bewolking. Bewolking ECMWF (gemiddelde van de leden): 85–91 % de hele dag, met k_model (mediaan van de leden) 0,65–0,78.
- **Dagicoon:** HARMONIE dunne bewolking · ECMWF dunne bewolking · waargenomen bewolkt. Beide ✗.
- **Overeenstemming per uur:** HARMONIE 4 van 9 (44 %) · ECMWF 5 van 9 (56 %).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 4 van 9 uren verkeerd (11, 12, 13 en 14 u: 50–56 % waar de waarnemer 8 achtsten zag), ECMWF 0 van 9.
- **Gevoeligheid THIN_SUN:** drie HARMONIE-uren met bewolking ≥ 70 % en zon > 6° (9, 10 en 15 u) met k_model 0,64, 0,66 en 0,57, waargenomen als bewolkt, dunne bewolking en bewolkt. Huidige 0,60/0,85: 2 van 3 (9 u valt met 0,64 op dunne bewolking, terwijl de waarnemer bij 2 minuten zon per 10 en k_sat 0,66 net geen dunne bewolking haalde). Ondergrens 0,65: 3 van 3; 0,70: 2 van 3 (10 u met 0,66 valt dan op bewolkt); 0,50–0,55: 1 van 3. De bovengrens doet deze dag niet mee (geen k_model boven 0,80 onder een dichte modelhemel). **Beste paar van de dag: 0,65 / 0,80–0,90 (3 van 3).** Voor ECMWF: ondergrens ≤ 0,65 geeft 5 van 9, ondergrens 0,70 geeft 7 van 9 (14 en 15 u, k_model 0,69 en 0,65, worden dan terecht bewolkt).
- **Wat opviel:** een dag met de hele dag 8 achtsten, maar een lucht die 's ochtends dun genoeg was voor 7–8 minuten zon per 10 (k_sat 0,82–0,93, direct-fractie tot 0,58) en 's middags dichter werd (SQ 2–5, k_sat 0,5–0,65, geen directe zon). Op de grens tussen dunne bewolking en bewolkt hingen vier uren (9, 12, 13 en 14 u; 13 u haalde met k_sat 0,603 nét dunne bewolking). HARMONIE zag van 11 tot 14 u een sluier van 50–56 % met k_model 0,80–0,92, dus half bewolkt, terwijl de waarnemer een gesloten lucht had: weer vier uren voor het aandachtspunt van 4 en 6 november, nu met een sluier die het model ook nog te dun inschatte (k_model 0,80–0,87 tegen k_sat 0,51–0,64 om 12 en 14 u). Het ensemble hield de lucht wel dicht (85–91 %), maar zat met k_model 0,65–0,78 steeds net boven 0,60 en gaf de hele dag dunne bewolking, ook in de drie middaguren die in werkelijkheid bewolkt waren.

## 2026-11-08 (gecheckt op 2026-11-11)

Laatste dag met complete KNMI-uurgegevens (9 en 10 november nog leeg). HARMONIE via Open-Meteo (run van kort tevoren), ECMWF-ensemble 51 leden. Lichte uren: 8 t/m 16 u lokaal. Extra opgehaald: neerslag Schiphol (RH): alleen sporen (< 0,05 mm) om 8 en 9 u, verder droog.

| Uur (lokaal) | N | SQ | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 0 | 0,75 | 0,29 | 71 (laag 68) | – (zon 5°) | bewolkt | regen (40 van 51 leden) | bewolkt | ✓ (ECMWF –) |
| 9 u | 8 | 0 | 0,44 | 0,18 | 48 (laag 48) | 0,94 | half bewolkt | regen (40) | bewolkt | ✗ (ECMWF –) |
| 10 u | 8 | 2 | 0,25 | 0,43 | 75 (laag 72, midden 50) | 0,33 | bewolkt | regen (26) | bewolkt | ✓ (ECMWF –) |
| 11 u | 8 | 7 | 0,40 | 0,72 | 100 (laag 94) | 0,46 | bewolkt | regen (26) | bewolkt | ✓ (ECMWF –) |
| 12 u | 8 | 2 | 0,35 | 0,44 | 89 (laag 72) | 0,62 | dunne bewolking | regen (26) | bewolkt | ✗ (ECMWF –) |
| 13 u | 8 | 5 | 0,30 | 0,57 | 54 (laag 25, midden 28) | 0,84 | half bewolkt | bewolkt | bewolkt | ✗ (ECMWF ✓) |
| 14 u | 8 | 0 | 0,26 | 0,22 | 18 | 0,96 | zonnig | bewolkt | bewolkt | ✗ (ECMWF ✓) |
| 15 u | 8 | 0 | 0,23 | 0,25 | 29 (laag 28) | 0,77 | zonnig | bewolkt | bewolkt | ✗ (ECMWF ✓) |
| 16 u | 8 | 0 | 0,53 | 0,19 | 48 (laag 48) | – (zon 3°) | half bewolkt | bewolkt | bewolkt | ✗ (ECMWF ✓) |

- Direct-fractie satelliet: 0,00–0,13 de hele dag (15 u 0,27 bij een zon van 10°), dus vrijwel geen directe zon. Hoog in HARMONIE vrijwel 0 % (alleen 10 en 11 u 26–50 %): wat het model zag was lage bewolking. Bewolking ECMWF (gemiddelde van de leden): 58–68 % tot 11 u, daarna 80–91 %, met k_model (mediaan van de leden) 0,72–0,74 in de ochtend en 0,51–0,66 's middags. 24–40 van de 51 leden gaven tot 12 u ≥ 0,1 mm, terwijl Schiphol alleen sporen had.
- **Dagicoon:** HARMONIE half bewolkt · ECMWF regen · waargenomen bewolkt. Beide ✗ (ECMWF door de neerslag, die hier niet getoetst wordt maar in werkelijkheid niet viel).
- **Overeenstemming per uur:** HARMONIE 3 van 9 (33 %) · ECMWF 4 van 4 getoetste uren (100 %; de vijf regenuren 8–12 u niet geteld, zoals bij HARMONIE op 3 nov; telt men ze als fout, dan 4 van 9).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 5 van 9 uren verkeerd (9, 13, 14, 15 en 16 u: 18–54 % waar de waarnemer 8 achtsten zag), ECMWF 4 van 9 (8–11 u: 58–68 %).
- **Gevoeligheid THIN_SUN:** drie HARMONIE-uren met bewolking ≥ 70 % en zon > 6° (10, 11 en 12 u) met k_model 0,33, 0,46 en 0,62, alle drie waargenomen als bewolkt. Huidige 0,60/0,85: 2 van 3 (12 u valt met 0,62 op dunne bewolking onder een stratocumulusdek met k_sat 0,35). Ondergrens 0,65 of 0,70: 3 van 3; ≤ 0,60: 2 van 3. De bovengrens doet niet mee. **Beste paar van de dag: 0,65–0,70 / 0,80–0,90 (3 van 3).** Voor ECMWF scoren alle paren gelijk (4 van 4 getoetst).
- **Wat opviel:** een grauwe dag met de hele dag 8 achtsten lage bewolking (k_sat 0,23–0,44, geen directe zon); alleen om 11 u kwam er op Schiphol wat zon door (SQ 7, k_knmi 0,72), wat de satelliet (0,40) niet zag. HARMONIE liet het dek 's middags breken en gaf van 13 tot 16 u half bewolkt en zonnig met k_model 0,77–0,96: dezelfde fout als op 3 november, en weer niet in de dunne-bewolkingsregel maar in de bewolking zelf. Het ensemble hield de middag terecht dicht, maar zag de ochtend als regen. De dunne-bewolkingsregel ging één keer mis op een laag wolkendek (12 u, k_model 0,62): een sluier is dat niet, en de lagen (laag 72 %, hoog 0 %) hadden het verschil kunnen maken.

## 2026-11-09 (gecheckt op 2026-11-12)

Laatste dag met complete KNMI-uurgegevens (10 en 11 november nog leeg). HARMONIE via Open-Meteo (run van kort tevoren), ECMWF-ensemble 51 leden. Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 0 | 1,02 | 0,69 | 76 (laag 76) | – (zon 5°) | bewolkt | half bewolkt | bewolkt | ✓ (ECMWF ✗) |
| 9 u | 0 | 8 | 0,79 | 0,91 | 75 (laag 75) | 0,46 | bewolkt | half bewolkt | zonnig | ✗ |
| 10 u | 2 | 10 | 0,94 | 0,93 | 25 | 0,98 | zonnig | zonnig | zonnig | ✓ |
| 11 u | 0 | 10 | 0,98 | 0,89 | 21 | 0,99 | zonnig | zonnig | zonnig | ✓ |
| 12 u | 0 | 10 | 0,99 | 0,99 | 42 (laag 42) | 0,94 | half bewolkt | zonnig | zonnig | ✗ (ECMWF ✓) |
| 13 u | 0 | 10 | 0,98 | 0,93 | 21 | 0,99 | zonnig | zonnig | zonnig | ✓ |
| 14 u | 0 | 10 | 0,89 | 0,89 | 0 | 0,99 | zonnig | zonnig | zonnig | ✓ |
| 15 u | 0 | 10 | 0,74 | 0,85 | 0 | 0,98 | zonnig | zonnig | zonnig | ✓ |
| 16 u | 0 | 3 | 0,90 | 1,01 | 0 | – (zon 3°) | zonnig | zonnig | zonnig | ✓ |

- Direct-fractie satelliet: 0,25–0,34 in de randuren, 0,55–0,71 van 10 tot 13 u, 0,18 om 15 u. Geen neerslag, ook niet in de modellen (hooguit één lid met ≥ 0,1 mm). Midden en hoog in HARMONIE de hele dag 0 %: alles wat het model zag was lage bewolking. Bewolking ECMWF (gemiddelde van de leden): 49 % om 8 u, 36 % om 9 u, daarna 26 % aflopend naar 5 %.
- **Dagicoon:** HARMONIE zonnig · ECMWF zonnig · waargenomen zonnig. Beide ✓.
- **Overeenstemming per uur:** HARMONIE 7 van 9 (78 %) · ECMWF 7 van 9 (78 %).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 2 van 9 uren verkeerd (9 en 12 u), ECMWF 2 van 9 (8 en 9 u).
- **Gevoeligheid THIN_SUN:** één HARMONIE-uur met bewolking ≥ 70 % en zon > 6° (9 u, k_model 0,46, waargenomen zonnig): elk paar geeft 0 van 1, want de fout zit in de bewolking. Voor ECMWF scoren alle paren gelijk (7 van 9). Beste paar van de dag: n.v.t. (alle gelijk; huidige 0,60/0,85 scoort hetzelfde).
- **Wat opviel:** een nacht en vroege ochtend met een laag wolkendek (N = 8 tot 8 u UT), dat tussen 8 en 9 u lokaal openbrak, waarna het tot zonsondergang wolkenloos bleef. HARMONIE hield het lage dek een uur te lang vast (75 % laag om 9 u, k_model 0,46, terwijl de waarnemer 0 achtsten en 8 minuten zon per 10 had) en zag om 12 u nog 42 % lage bewolking die er niet was. Het ensemble had het opbreken iets eerder en gaf 8 en 9 u half bewolkt, de ene keer te licht en de andere te donker. Voor de dunne-bewolkingsregel zegt deze dag niets; het ijkpunt heldere hemel klopt weer (k_model 0,94–0,99, k_sat 0,89–0,99, k_knmi 0,89–0,99 rond het middaguur).

## 2026-11-10 (gecheckt op 2026-11-13)

Laatste dag met complete KNMI-uurgegevens (11 en 12 november nog leeg). HARMONIE via Open-Meteo (run van kort tevoren), ECMWF-ensemble 51 leden. Lichte uren: 8 t/m 16 u lokaal. Alle vier de bronnen kwamen in één keer binnen.

| Uur (lokaal) | N | SQ | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 0 | 5 | 1,08 | 1,48 | 0 | – (zon 4°) | zonnig | bewolkt | zonnig | ✓ (ECMWF ✗) |
| 9 u | 1 | 10 | 0,88 | 1,02 | 14 (hoog 14) | 1,02 | zonnig | bewolkt | zonnig | ✓ (ECMWF ✗) |
| 10 u | 7 | 9 | 0,95 | 0,83 | 51 (hoog 51) | 0,95 | half bewolkt | bewolkt | dunne bewolking | ✗ |
| 11 u | 8 | 10 | 0,96 | 0,87 | 84 (hoog 84) | 1,00 | half bewolkt | bewolkt | dunne bewolking | ✗ |
| 12 u | 8 | 10 | 1,00 | 0,90 | 75 (hoog 75) | 0,97 | half bewolkt | dunne bewolking | dunne bewolking | ✗ (ECMWF ✓) |
| 13 u | 1 | 10 | 1,01 | 0,91 | 35 (hoog 35) | 1,00 | half bewolkt | dunne bewolking | zonnig | ✗ |
| 14 u | 5 | 10 | 0,95 | 0,84 | 11 (hoog 11) | 1,01 | zonnig | dunne bewolking | half bewolkt | ✗ |
| 15 u | 1 | 10 | 0,86 | 0,78 | 28 (hoog 28) | 1,03 | zonnig | half bewolkt | zonnig | ✓ (ECMWF ✗) |
| 16 u | 8 | 3 | 1,23 | 0,75 | 72 (hoog 72) | – (zon 3°) | dunne bewolking (lagenregel) | half bewolkt | dunne bewolking | ✓ (ECMWF ✗) |

- Direct-fractie satelliet: 0,34–0,41 in de randuren, 0,54–0,72 van 10 tot 14 u (zoals bij een heldere hemel). Geen neerslag, ook niet in de modellen (geen enkel lid met ≥ 0,1 mm). Laag en midden in HARMONIE de hele dag 0 %: alles wat het model zag was hoge bewolking. Bewolking ECMWF (gemiddelde van de leden): 94–98 % tot 11 u, daarna 87 / 79 / 68 / 58 / 56 %, met k_model (mediaan van de leden) 0,57–0,60 tot 11 u, oplopend naar 0,84 om 15 u.
- **Dagicoon:** HARMONIE half bewolkt · ECMWF dunne bewolking · waargenomen half bewolkt (vier uren zonnig, één half bewolkt, vier dunne bewolking). HARMONIE ✓, ECMWF ✗.
- **Overeenstemming per uur:** HARMONIE 4 van 9 (44 %) · ECMWF 1 van 9 (11 %).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 3 van 9 uren verkeerd (10 u: 51 % bij 7 achtsten; 13 u: 35 % bij 1 achtste; 14 u: 11 % bij 5 achtsten), ECMWF 5 van 9 (8, 9 en 13 u dicht bij 0–1 achtsten; 14 en 15 u).
- **Gevoeligheid THIN_SUN:** twee HARMONIE-uren met bewolking ≥ 70 % en zon > 6° (11 en 12 u), allebei waargenomen als dunne bewolking, met k_model 1,00 en 0,97: boven elke bovengrens uit de reeks, dus elk paar geeft 0 van 2 (half bewolkt). Beste paar van de dag voor HARMONIE: n.v.t. (alle gelijk; huidige 0,60/0,85 scoort hetzelfde). Voor ECMWF verschillen de paren deze dag wel: ondergrens 0,50–0,55 geeft 3 van 9 (4 van 9 met bovengrens 0,80), ondergrens 0,60–0,65 geeft 1 van 9 (2 van 9 met bovengrens 0,80), ondergrens 0,70 geeft 0 van 9 (1 van 9 met bovengrens 0,80). Dat past bij 10 en 11 u, waar de mediaan van de leden op k 0,58–0,60 zat onder een sluier die in werkelijkheid dun was.
- **Wat opviel:** een zonnige dag met een cirrussluier: de satelliet en Schiphol maten de hele dag vrijwel de volle zon (k_sat 0,86–1,01, SQ 9–10), terwijl de waarnemer van 10 tot 12 u en om 16 u 7–8 achtsten gaf. HARMONIE zag die sluier ook als alleen hoge bewolking (tot 84 %), maar zo dun dat de straling niet zakte (k_model 0,95–1,03, gelijk aan een heldere hemel). Daardoor valt de dunne-bewolkingsregel hier buiten beeld: onder een dichte modelhemel met k ≥ 0,85 kiest de app half bewolkt, en geen enkele bovengrens uit de reeks had dat veranderd. Alleen om 16 u, toen de zon te laag stond, gaf de lagenregel (laag en midden < 30, hoog ≥ 70) terecht dunne bewolking. Het ensemble zag de sluier veel te dik (94–98 % met k 0,57–0,60 in de ochtend) en gaf bewolkt op uren met 0–1 achtsten en volle zon. Opmerkelijk naast de vaste test in app.js ("di 10 nov 13 u": bewolking 95, zon 0,77 → dunne bewolking): de verwachting van vooraf zag om 13 u een dichte dunne lucht, de run van kort tevoren 35 % en de waarnemer 1 achtste.

## 2026-11-11 (gecheckt op 2026-11-14)

Laatste dag met complete KNMI-uurgegevens (12 en 13 november nog leeg). HARMONIE via Open-Meteo (run van kort tevoren), ECMWF-ensemble 51 leden. Lichte uren: 8 t/m 16 u lokaal. Alle vier de bronnen kwamen in één keer binnen. Het script is eerst op 10 november nagelopen en gaf daar dezelfde tabel en tallies als in het logboek.

| Uur (lokaal) | N | SQ | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 0 | 0,73 | 0,40 | 100 (laag 27, midden 100, hoog 100) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ |
| 9 u | 8 | 0 | 0,39 | 0,26 | 100 (laag 49, midden 75, hoog 100) | 0,22 | bewolkt | bewolkt | bewolkt | ✓ |
| 10 u | 8 | 0 | 0,43 | 0,30 | 100 (laag 48, midden 51, hoog 100) | 0,89 | half bewolkt | bewolkt | bewolkt | ✗ (ECMWF ✓) |
| 11 u | 8 | 0 | 0,51 | 0,28 | 100 (laag 49, midden 75, hoog 100) | 0,36 | bewolkt | bewolkt | bewolkt | ✓ |
| 12 u | 8 | 0 | 0,53 | 0,29 | 100 (laag 27, midden 75, hoog 100) | 0,43 | bewolkt | bewolkt | bewolkt | ✓ |
| 13 u | 8 | 0 | 0,44 | 0,33 | 100 (laag 2, midden 38, hoog 100) | 0,63 | dunne bewolking | bewolkt | bewolkt | ✗ (ECMWF ✓) |
| 14 u | 8 | 0 | 0,22 | 0,35 | 99 (midden 27, hoog 99) | 0,55 | bewolkt | bewolkt | bewolkt | ✓ |
| 15 u | 8 | 0 | 0,34 | 0,35 | 98 (midden 20, hoog 98) | 0,87 | half bewolkt | bewolkt | bewolkt | ✗ (ECMWF ✓) |
| 16 u | 8 | 0 | 1,04 | 0,27 | 99 (midden 30, hoog 99) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ |

- Direct-fractie satelliet: 0,00–0,05 de hele dag (16 u 0,21 bij een lage zon), dus geen directe zon; Schiphol mat geen minuut zonneschijn en k_knmi 0,26–0,40. Geen neerslag op Schiphol en niet in HARMONIE; in het ensemble twee leden met ≥ 0,1 mm tot 12 u. Bewolking ECMWF (gemiddelde van de leden): 97–100 % de hele dag, met k_model (mediaan van de leden) 0,47–0,51 tot 12 u en 0,55–0,59 van 13 tot 15 u.
- **Dagicoon:** HARMONIE bewolkt · ECMWF bewolkt · waargenomen bewolkt. Beide ✓.
- **Overeenstemming per uur:** HARMONIE 6 van 9 (67 %) · ECMWF 9 van 9 (100 %).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 0 van 9 uren verkeerd, ECMWF 0 van 9.
- **Gevoeligheid THIN_SUN:** zeven HARMONIE-uren met bewolking ≥ 70 % en zon > 6° (9 t/m 15 u), alle zeven waargenomen als bewolkt, met k_model 0,22, 0,89, 0,36, 0,43, 0,63, 0,55 en 0,87. Huidige 0,60/0,85: 4 van 7 (13 u valt met 0,63 op dunne bewolking; 10 en 15 u met 0,89 en 0,87 op half bewolkt). Ondergrens 0,65 of 0,70: 5 van 7 (13 u wordt terecht bewolkt); 0,55: 4 van 7; 0,50: 3 van 7 (14 u met 0,55 wordt dan dunne bewolking). De bovengrens verandert de score niet: 10 en 15 u zijn bij 0,80 en 0,85 half bewolkt en bij 0,90 dunne bewolking, beide fout, al zit 0,90 er één klasse dichterbij. **Beste paar van de dag: 0,65–0,70 / 0,80–0,90 (5 van 7).** Voor ECMWF: ondergrens ≥ 0,60 geeft 9 van 9, 0,55 geeft 6 van 9 en 0,50 geeft 5 van 9 (de middaguren met mediaan 0,51–0,59 worden dan dunne bewolking); de bovengrens doet niet mee.
- **Wat opviel:** een dichte, donkere dag: 8 achtsten van zonsopkomst tot -ondergang, nul zonneschijn, k_sat 0,22–0,53. Beide modellen hadden de lucht dicht (97–100 %), dus voor het eerst een dag waarop alleen de zonregel het verschil maakte, en met zeven uren de helft zoveel THIN_SUN-uren als alle eerdere dagen samen. HARMONIE zag een dik pakket hoge en middelbare bewolking, maar de straling in het model sprong per uur (k_model 0,22 → 0,89 → 0,36 in drie opeenvolgende uren, en 0,55 → 0,87 om 14 en 15 u), terwijl de satelliet en Schiphol de hele dag vlak en laag bleven. Die twee pieken gaven half bewolkt op een dag zonder zon; geen grens uit de reeks vangt dat, het zit in de straling van het model zelf. Het ensemble, met de mediaan over 51 leden, bleef rustig op 0,47–0,59 en had alle negen uren goed, maar zit 's middags wel dicht onder de ondergrens: bij 0,55 was de middag dunne bewolking geworden.

## 2026-11-12 (gecheckt op 2026-11-15)

Laatste dag met complete KNMI-uurgegevens (13 en 14 november nog leeg). HARMONIE via Open-Meteo (run van kort tevoren), ECMWF-ensemble 51 leden. Lichte uren: 8 t/m 16 u lokaal. Alle vier de bronnen kwamen in één keer binnen; hetzelfde script als op 14 november. Extra opgehaald: neerslag Schiphol (RH): 0,3 mm om 9 u en 0,2 mm om 10 u, sporen (< 0,05 mm) om 8, 11, 15 en 16 u.

| Uur (lokaal) | N | SQ | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 7 | 3 | 1,08 | 0,97 | 31 (laag 31) | – (zon < 6°) | half bewolkt | regen (50 van 51 leden) | dunne bewolking | ✗ (ECMWF –) |
| 9 u | 8 | 7 | 0,46 | 0,72 | 13 (laag 13) | 0,85 | zonnig | regen (50) | bewolkt | ✗ (ECMWF –) |
| 10 u | 7 | 1 | 0,47 | 0,37 | 7 (laag 7) | 0,82 | zonnig | regen (43) | bewolkt | ✗ (ECMWF –) |
| 11 u | 8 | 3 | 0,45 | 0,55 | 4 | 0,69 | zonnig | regen (43) | bewolkt | ✗ (ECMWF –) |
| 12 u | 3 | 7 | 0,86 | 0,71 | 4 | 1,01 | zonnig | regen (43) | half bewolkt | ✗ (ECMWF –) |
| 13 u | 0 | 10 | 1,01 | 1,00 | 2 | 1,02 | zonnig | zonnig | zonnig | ✓ |
| 14 u | 5 | 10 | 0,88 | 0,98 | 0 | 1,02 | zonnig | zonnig | half bewolkt | ✗ |
| 15 u | 4 | 8 | 0,37 | 0,86 | 0 | 1,06 | zonnig | zonnig | half bewolkt | ✗ |
| 16 u | 8 | 2 | 1,16 | 1,21 | 0 | – (zon < 6°) | zonnig | half bewolkt | bewolkt | ✗ |

- Direct-fractie satelliet: 0,01–0,34 tot 11 u, 0,51–0,72 van 12 tot 14 u, 0,24 om 15 u. HARMONIE had geen neerslag en alleen wat lage bewolking in de vroege ochtend (31 → 4 %), midden en hoog 0 %. Bewolking ECMWF (gemiddelde van de leden): 91 / 81 / 69 / 56 / 43 % van 8 tot 12 u, daarna 33 / 27 / 25 / 25 %, met k_model (mediaan van de leden) 0,48–0,63 tot 11 u, oplopend naar 0,95 om 15 u. 43–50 van de 51 leden gaven tot 12 u ≥ 0,1 mm.
- **Dagicoon:** HARMONIE zonnig · ECMWF regen · waargenomen dunne bewolking (één uur zonnig, drie half bewolkt, één dunne bewolking, vier bewolkt; de mediaan valt op de rang ertussen). Beide ✗.
- **Overeenstemming per uur:** HARMONIE 1 van 9 (11 %) · ECMWF 1 van 4 getoetste uren (25 %; de vijf regenuren 8–12 u niet geteld; als fout geteld 1 van 9).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 8 van 9 uren verkeerd (alles behalve 13 u: 0–31 % waar de waarnemer 3–8 achtsten zag), ECMWF 6 van 9 (10 en 11 u: 56–69 % bij 7–8 achtsten; 13 u: 33 % bij 0 achtsten; 14, 15 en 16 u: 25–27 % bij 4–8 achtsten).
- **Gevoeligheid THIN_SUN:** geen enkel HARMONIE-uur met bewolking ≥ 70 %, dus deze dag zegt niets over de grenzen. Voor ECMWF scoren alle paren gelijk (1 van 4 getoetst). Beste paar van de dag: n.v.t. (alle gelijk; huidige 0,60/0,85 scoort hetzelfde).
- **Wat opviel:** een natte, grijze ochtend (7–8 achtsten, k_sat 0,45–0,47, 0,5 mm regen tussen 9 en 11 u) die rond het middaguur openbrak, met 's middags 3–5 achtsten en om 16 u weer 8. HARMONIE miste de ochtend volledig: 4–13 % bewolking, geen neerslag en k_model 0,69–0,85 op uren dat het regende. Dat is de slechtste HARMONIE-dag van de reeks (1 van 9), en net als op 3 en 8 november zit de fout in de bewolking zelf; de app had de hele dag een zon getoond. Het ensemble had de ochtend wel dicht en nat (43–50 leden met regen, terecht om 9 en 10 u, te lang doorgetrokken tot 12 u) en zag 's middags te weinig bewolking. Om 15 u lopen satelliet (k_sat 0,37) en Schiphol (k_knmi 0,86, 8 minuten zon per 10) ver uiteen: losse wolken boven het station. Het ijkpunt klopt weer om 13 u (k_model 1,02, k_sat 1,01, k_knmi 1,00).

## 2026-11-13 (gecheckt op 2026-11-16)

Laatste dag met complete KNMI-uurgegevens (14 en 15 november nog leeg). HARMONIE via Open-Meteo (run van kort tevoren), ECMWF-ensemble 51 leden. Lichte uren: 8 t/m 16 u lokaal. Alle vier de bronnen kwamen in één keer binnen; hetzelfde script als op 14 en 15 november. Extra opgehaald: neerslag Schiphol (RH): overdag alleen sporen (< 0,05 mm) van 9 tot 15 u, geen meetbare neerslag.

| Uur (lokaal) | N | SQ | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 2 | 5 | 1,21 | 1,35 | 75 (laag 75) | – (zon < 6°) | bewolkt | bewolkt (25 van 51 leden regen) | zonnig | ✗ |
| 9 u | 8 | 8 | 0,69 | 1,03 | 78 (laag 77) | 0,33 | bewolkt | bewolkt (25 regen) | dunne bewolking | ✗ |
| 10 u | 7 | 7 | 0,88 | 0,83 | 31 (laag 30) | 0,46 | half bewolkt | regen (42) | dunne bewolking | ✗ (ECMWF –) |
| 11 u | 7 | 10 | 0,75 | 0,85 | 18 (laag 14) | 1,02 | zonnig | regen (42) | dunne bewolking | ✗ (ECMWF –) |
| 12 u | 0 | 10 | 0,94 | 0,91 | 32 (laag 24, midden 14) | 0,92 | half bewolkt | regen (42) | zonnig | ✗ (ECMWF –) |
| 13 u | 3 | 8 | 0,95 | 0,85 | 20 (laag 14) | 0,76 | zonnig | regen (50) | half bewolkt | ✗ (ECMWF –) |
| 14 u | 6 | 5 | 0,65 | 0,80 | 28 (laag 27) | 0,93 | zonnig | regen (50) | dunne bewolking | ✗ (ECMWF –) |
| 15 u | 4 | 3 | 0,32 | 0,54 | 56 (laag 55) | 0,34 | half bewolkt | regen (50) | half bewolkt | ✓ (ECMWF –) |
| 16 u | 2 | 2 | 1,27 | 1,18 | 44 (laag 42) | – (zon < 6°) | half bewolkt | regen (49) | zonnig | ✗ (ECMWF –) |

- Direct-fractie satelliet: 0,33–0,62 de hele dag (hoogst om 12 en 13 u), alleen om 14 u 0,16. HARMONIE had geen neerslag en alleen lage bewolking (hoog de hele dag 0 %, midden hooguit 14 %). Bewolking ECMWF (gemiddelde van de leden): 50 / 56 / 60 / 61 / 60 / 61 / 66 / 73 / 77 % van 8 tot 16 u, met k_model (mediaan van de leden) 0,64–0,69 de hele dag. 25 leden gaven om 8 en 9 u ≥ 0,1 mm, 42–50 leden van 10 tot 16 u.
- **Dagicoon:** HARMONIE half bewolkt · ECMWF regen · waargenomen half bewolkt (drie uren zonnig, twee half bewolkt, vier dunne bewolking). HARMONIE ✓, ECMWF ✗.
- **Overeenstemming per uur:** HARMONIE 1 van 9 (11 %) · ECMWF 0 van 2 getoetste uren (de zeven regenuren 10–16 u niet geteld; als fout geteld 0 van 9).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 7 van 9 uren verkeerd (8 u: 75 % bij 2 achtsten; 10, 11 en 14 u: 18–31 % bij 6–7 achtsten; 12 u: 32 % bij 0 achtsten; 13 u: 20 % bij 3 achtsten; 16 u: 44 % bij 2 achtsten), ECMWF 8 van 9 (alles behalve 13 u: de hele dag 50–77 %, dus half bewolkt of net dicht, terwijl de waarnemer heen en weer ging tussen 0 en 8 achtsten).
- **Gevoeligheid THIN_SUN:** één HARMONIE-uur met bewolking ≥ 70 % en zon > 6° (9 u, k_model 0,33, waargenomen dunne bewolking): elk paar geeft 0 van 1 (bewolkt), want het model had een dik laag dek waar de zon in werkelijkheid 8 minuten per 10 scheen. Voor ECMWF: ondergrens 0,50 geeft 1 van 2 (9 u wordt dunne bewolking), alle andere paren 0 van 2. Beste paar van de dag voor HARMONIE: n.v.t. (alle gelijk; huidige 0,60/0,85 scoort hetzelfde).
- **Wat opviel:** een wisselvallige dag met veel zon tussen wolkenvelden door: de waarnemer sprong per uur tussen 0 en 8 achtsten (2, 8, 7, 7, 0, 3, 6, 4, 2), terwijl de zon bijna steeds scheen (SQ 5–10 tot 14 u, k_sat 0,65–0,95). Vier uren kwamen daardoor op dunne bewolking uit, al was het eerder gebroken bewolking dan een sluier (het model zag geen hoge bewolking). HARMONIE liep uit de pas: 's ochtends een laag dek van 75–78 % met k_model 0,33 terwijl de zon scheen, daarna 18–32 % op uren met 6–7 achtsten; alleen 15 u klopte (56 % en k_model 0,34 tegen k_sat 0,32). Op zo'n dag is een uur-op-uur-vergelijking streng: het dagicoon (half bewolkt) was wel goed. Het ensemble zag de hele dag buien (42–50 leden met ≥ 0,1 mm) waar Schiphol alleen sporen mat: de derde dag (na 8 en 12 november) waarop de regenkans van het ensemble de droge werkelijkheid overstemt, terwijl HARMONIE droog bleef.

## 2026-11-14 (gecheckt op 2026-11-17)

Laatste dag met complete KNMI-uurgegevens (15 en 16 november nog leeg). HARMONIE via Open-Meteo (run van kort tevoren), ECMWF-ensemble 51 leden. Lichte uren: 8 t/m 16 u lokaal. Alle vier de bronnen kwamen in één keer binnen; hetzelfde script als op 14, 15 en 16 november. Extra opgehaald: neerslag Schiphol (RH): de hele dag droog.

| Uur (lokaal) | N | SQ | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 7 | 1,07 | 1,71 | 96 (hoog 96) | – (zon < 6°) | dunne bewolking (lagenregel) | half bewolkt | dunne bewolking | ✓ (ECMWF ✗) |
| 9 u | 2 | 10 | 0,90 | 1,06 | 73 (hoog 73) | 0,96 | half bewolkt | zonnig | zonnig | ✗ (ECMWF ✓) |
| 10 u | 8 | 10 | 0,95 | 1,06 | 26 (hoog 26) | 1,00 | zonnig | zonnig | dunne bewolking | ✗ |
| 11 u | 8 | 10 | 1,01 | 1,06 | 11 (hoog 11) | 1,04 | zonnig | zonnig | dunne bewolking | ✗ |
| 12 u | 8 | 10 | 0,99 | 1,04 | 45 (hoog 45) | 1,02 | half bewolkt | zonnig | dunne bewolking | ✗ |
| 13 u | 6 | 10 | 1,01 | 0,94 | 83 (hoog 83) | 1,00 | half bewolkt | zonnig | dunne bewolking | ✗ |
| 14 u | 8 | 10 | 0,89 | 1,07 | 94 (hoog 94) | 0,94 | half bewolkt | half bewolkt | dunne bewolking | ✗ |
| 15 u | 8 | 10 | 0,81 | 0,99 | 89 (hoog 89) | 1,02 | half bewolkt | zonnig | dunne bewolking | ✗ |
| 16 u | 8 | 2 | 1,03 | 1,87 | 89 (hoog 89) | – (zon < 6°) | dunne bewolking (lagenregel) | zonnig | bewolkt | ✗ |

- Direct-fractie satelliet: 0,16–0,36 in de randuren, 0,46–0,72 van 10 tot 14 u (zoals bij een heldere hemel), 0,22 om 15 u. Geen neerslag, ook niet in de modellen (geen enkel lid met ≥ 0,1 mm). Laag en midden in HARMONIE de hele dag 0 %: alles wat het model zag was hoge bewolking. Bewolking ECMWF (gemiddelde van de leden): 44 % om 8 u, 32 % om 9 u, daarna 23–30 %, met k_model (mediaan van de leden) 0,98–1,00 de hele dag.
- **Dagicoon:** HARMONIE half bewolkt · ECMWF zonnig · waargenomen dunne bewolking (één uur zonnig, zeven dunne bewolking, één bewolkt). Beide ✗.
- **Overeenstemming per uur:** HARMONIE 1 van 9 (11 %) · ECMWF 1 van 9 (11 %).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 4 van 9 uren verkeerd (9 u: 73 % bij 2 achtsten; 10, 11 en 12 u: 11–45 % bij 8 achtsten), ECMWF 9 van 9 (23–44 % waar de waarnemer 6–8 achtsten zag, en 32 % om 9 u bij 2 achtsten).
- **Gevoeligheid THIN_SUN:** vier HARMONIE-uren met bewolking ≥ 70 % en zon > 6° (9, 13, 14 en 15 u) met k_model 0,96, 1,00, 0,94 en 1,02, waargenomen als zonnig en drie keer dunne bewolking: boven elke bovengrens uit de reeks, dus elk paar geeft 0 van 4 (half bewolkt). Voor ECMWF scoren alle paren gelijk (1 van 9). Beste paar van de dag: n.v.t. (alle gelijk; huidige 0,60/0,85 scoort hetzelfde).
- **Wat opviel:** de zuiverste sluierdag van de reeks, en een herhaling van 10 november. De waarnemer gaf vrijwel de hele dag 8 achtsten, terwijl de zon ongehinderd scheen: SQ 10 van 9 tot 15 u, k_sat 0,81–1,01, k_knmi 0,94–1,07. HARMONIE zag de sluier ook als alleen hoge bewolking, maar wisselend (11–45 % van 10 tot 12 u, 83–94 % daarna) en zonder enig effect op de straling (k_model 0,94–1,04, gelijk aan een heldere hemel). De app gaf daardoor zonnig of half bewolkt en nergens dunne bewolking, behalve via de lagenregel in de twee uren met een lage zon (8 u terecht; 16 u net niet, omdat SQ 2 onder de 3 bleef). Het ensemble zag de sluier nauwelijks (23–30 %) en gaf zonnig. Geen THIN_SUN-paar had hier iets veranderd; de lagenregel uit de conclusie (laag en midden < 30 %, hoog ≥ 30 %, k_model ≥ 0,65 → dunne bewolking, ook boven de bovengrens) had 12, 13, 14 en 15 u goed gemaakt en er geen bedorven (9 u, hoog 73 % bij 2 achtsten, was al fout en blijft fout): 5 van 9 in plaats van 1 van 9.

## 2026-11-15 (gecheckt op 2026-11-18)

Laatste dag met complete KNMI-uurgegevens (16 en 17 november nog leeg). HARMONIE via Open-Meteo (run van kort tevoren), ECMWF-ensemble 51 leden. Lichte uren: 8 t/m 16 u lokaal. Alle vier de bronnen kwamen in één keer binnen; hetzelfde script als op 14 t/m 17 november. Extra opgehaald: neerslag Schiphol (RH): overdag droog, alleen een spoor (< 0,05 mm) om 16 u.

| Uur (lokaal) | N | SQ | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 0 | 0,68 | 0,94 | 97 (midden 41, hoog 97) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ |
| 9 u | 8 | 0 | 0,19 | 0,32 | 100 (midden 51, hoog 100) | 0,50 | bewolkt | dunne bewolking | bewolkt | ✓ (ECMWF ✗) |
| 10 u | 8 | 0 | 0,28 | 0,50 | 100 (midden 50, hoog 100) | 0,62 | dunne bewolking | dunne bewolking | bewolkt | ✗ |
| 11 u | 8 | 2 | 0,33 | 0,44 | 94 (midden 33, hoog 94) | 0,79 | dunne bewolking | dunne bewolking | bewolkt | ✗ |
| 12 u | 8 | 0 | 0,31 | 0,36 | 89 (laag 25, midden 8, hoog 65) | 0,82 | dunne bewolking | dunne bewolking | bewolkt | ✗ |
| 13 u | 8 | 0 | 0,49 | 0,39 | 94 (laag 75, hoog 34) | 0,44 | bewolkt | bewolkt | bewolkt | ✓ |
| 14 u | 8 | 0 | 0,40 | 0,29 | 100 (laag 100, hoog 51) | 0,11 | bewolkt | bewolkt | bewolkt | ✓ |
| 15 u | 8 | 0 | 0,29 | 0,15 | 100 (laag 100, hoog 87) | 0,10 | bewolkt | bewolkt | bewolkt | ✓ |
| 16 u | 8 | 0 | 0,47 | 0,42 | 99 (laag 85, hoog 98) | – (zon < 6°) | bewolkt | regen (47 van 51 leden) | bewolkt | ✓ (ECMWF –) |

- Direct-fractie satelliet: 0,00–0,16 de hele dag, dus geen directe zon; Schiphol mat alleen om 11 u twee minuten zon per 10. HARMONIE had geen neerslag; in het ensemble 2–15 leden met ≥ 0,1 mm tot 15 u en 47 leden om 16 u. Bewolking ECMWF (gemiddelde van de leden): 88 / 79 / 73 / 74 / 80 % van 8 tot 12 u, daarna 86–99 %, met k_model (mediaan van de leden) 0,68–0,76 van 9 tot 12 u en 0,39–0,54 van 13 tot 15 u.
- **Dagicoon:** HARMONIE bewolkt · ECMWF bewolkt · waargenomen bewolkt. Beide ✓.
- **Overeenstemming per uur:** HARMONIE 6 van 9 (67 %) · ECMWF 4 van 8 getoetste uren (50 %; het regenuur van 16 u niet geteld; als fout geteld 4 van 9).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 0 van 9 uren verkeerd, ECMWF 0 van 9.
- **Gevoeligheid THIN_SUN:** zeven HARMONIE-uren met bewolking ≥ 70 % en zon > 6° (9 t/m 15 u), alle zeven waargenomen als bewolkt, met k_model 0,50, 0,62, 0,79, 0,82, 0,44, 0,11 en 0,10. Huidige 0,60/0,85: 4 van 7 (10, 11 en 12 u vallen op dunne bewolking). Ondergrens 0,65 of 0,70: 5 van 7 (10 u met 0,62 wordt terecht bewolkt); 0,55: 4 van 7; 0,50: 3 van 7 (9 u met precies 0,50 wordt dan dunne bewolking). De bovengrens doet niet mee (geen k_model boven 0,82). **Beste paar van de dag: 0,65–0,70 / 0,80–0,90 (5 van 7).** Voor ECMWF scoren alle paren gelijk (4 van 8).
- **Wat opviel:** weer een dichte, donkere dag zoals 11 november: 8 achtsten van zonsopkomst tot -ondergang, vrijwel geen zonneschijn, k_sat 0,19–0,49. Beide modellen hadden de lucht dicht, dus alleen de zonregel maakte het verschil. HARMONIE zag 's ochtends een dek van hoge en middelbare bewolking dat in het model veel te veel licht doorliet (k_model 0,62–0,82 van 10 tot 12 u tegen k_sat 0,28–0,33 en k_knmi 0,36–0,50) en pas vanaf 13 u, toen er in het model lage bewolking onder schoof, donker genoeg werd (0,44 → 0,10). Het ensemble deed hetzelfde (mediaan 0,68–0,76 in de ochtend), dus vier uren dunne bewolking op een grijze ochtend. Ondergrens 0,65 redt daarvan alleen 10 u; 11 en 12 u (0,79 en 0,82) liggen midden in de band en zijn met geen enkel paar uit de reeks goed te krijgen. Het gladmaken van k_model (idee van 11 november) helpt hier niet, want de straling sprong niet maar lag drie uren achtereen te hoog; de lagen wel een beetje: 9 t/m 11 u hadden 33–51 % middelbare bewolking, wat bij een echte sluier (4, 10 en 14 november: midden 0 %) niet voorkwam.

## 2026-11-16 (gecheckt op 2026-11-19)

Laatste dag met complete KNMI-uurgegevens (17 en 18 november nog leeg). HARMONIE via Open-Meteo (run van kort tevoren), ECMWF-ensemble 51 leden. Lichte uren: 8 t/m 16 u lokaal. Alle vier de bronnen kwamen in één keer binnen; hetzelfde script als op 14 t/m 18 november, met neerslag Schiphol (RH) erbij.

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 0 | 0,2 | 0,93 | 0,52 | 54 (midden 50) | – (zon < 6°) | half bewolkt | regen (51) | bewolkt | ✗ (ECMWF –) |
| 9 u | 8 | 0 | 0,1 | 0,44 | 0,36 | 52 (midden 50) | 0,43 | half bewolkt | regen (51) | bewolkt | ✗ (ECMWF –) |
| 10 u | 5 | 2 | 0,2 | 0,58 | 0,51 | 26 | 0,57 | regen (1,6 mm) | regen (51) | half bewolkt | – / – |
| 11 u | 6 | 7 | 0 | 0,75 | 0,77 | 1 | 0,79 | zonnig | regen (51) | dunne bewolking | ✗ (ECMWF –) |
| 12 u | 8 | 5 | 0,5 | 0,46 | 0,61 | 25 | 0,80 | zonnig | regen (51) | bewolkt | ✗ (ECMWF –) |
| 13 u | 8 | 7 | 0,1 | 0,68 | 0,93 | 51 (laag 51) | 0,22 | regen (0,1 mm) | regen (47) | dunne bewolking | – / – |
| 14 u | 6 | 2 | spoor | 0,44 | 0,58 | 28 | 0,98 | zonnig | regen (47) | bewolkt | ✗ (ECMWF –) |
| 15 u | 8 | 7 | spoor | 0,33 | 0,59 | 12 | 1,06 | zonnig | regen (47) | bewolkt | ✗ (ECMWF –) |
| 16 u | 2 | 2 | 0 | 1,25 | 1,16 | 46 (laag 44) | – (zon < 6°) | half bewolkt | bewolkt (25 leden regen) | zonnig | ✗ / ✗ |

- Direct-fractie satelliet 0,01–0,41: buien met korte opklaringen. Schiphol mat 1,1 mm verdeeld over 8, 9, 10, 12 en 13 u. Bewolking ECMWF (gemiddelde van de leden): 90 / 82 / 74 / 68 / 64 / 64 / 69 / 76 / 81 %, k_model (mediaan) 0,55–0,64.
- **Dagicoon:** HARMONIE half bewolkt · ECMWF regen · waargenomen bewolkt. Beide ✗ (al is regen voor een dag met vijf natte uren te verdedigen; de maat toetst neerslag niet).
- **Overeenstemming per uur:** HARMONIE 0 van 7 getoetste uren (de regenuren 10 en 13 u niet geteld; Schiphol mat daar wel 0,2 en 0,1 mm) · ECMWF 0 van 1 (acht regenuren niet geteld; vijf daarvan waren op Schiphol nat).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 9 van 9 uren verkeerd, ECMWF 6 van 9.
- **Gevoeligheid THIN_SUN:** geen enkel HARMONIE-uur met bewolking ≥ 70 %, dus de zonregel deed niet mee; alle paren gelijk (0 van 0). Voor ECMWF ook alle paren gelijk (0 van 1). **Geen beste paar van de dag.**
- **Wat opviel:** een buiige dag met 6–8 achtsten en vijf natte uren, waar HARMONIE na 10 u 1–28 % bewolking en volle zon gaf (k_model 0,79–1,06) bij een waargenomen k_sat van 0,33–0,75: de vierde dag (na 3, 8 en 12 november) waarop het model een dicht dek mist, en de dag met de slechtste score tot nu toe. Het ensemble had de lucht vaker dicht (64–90 %) en de regen goed, maar daardoor bleef er niets over om de bewolkingsiconen te toetsen. Voor de THIN_SUN-keuze voegt deze dag niets toe.

## 2026-11-17 (gecheckt op 2026-11-20)

Laatste dag met complete KNMI-uurgegevens (18 en 19 november nog leeg). HARMONIE via Open-Meteo (run van kort tevoren), ECMWF-ensemble 51 leden. Lichte uren: 8 t/m 16 u lokaal. Alle vier de bronnen kwamen in één keer binnen; hetzelfde script als op 14 t/m 19 november.

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 0 | 1,5 | 0,25 | 0,29 | 100 | – (zon < 6°) | regen (1,9 mm) | regen (51) | bewolkt | – / – |
| 9 u | 8 | 0 | 1,8 | 0,09 | 0,14 | 100 | 0,01 | regen (3,1 mm) | regen (51) | bewolkt | – / – |
| 10 u | 8 | 0 | 4,2 | 0,13 | 0,08 | 100 | 0,00 | regen (8,3 mm) | regen (51) | bewolkt | – / – |
| 11 u | 8 | 0 | 2,7 | 0,20 | 0,08 | 100 | 0,01 | regen (4,8 mm) | regen (51) | bewolkt | – / – |
| 12 u | 8 | 0 | 0,9 | 0,20 | 0,14 | 100 | 0,05 | regen (4,1 mm) | regen (51) | bewolkt | – / – |
| 13 u | 8 | 0 | 0,1 | 0,26 | 0,24 | 100 (laag 67, midden 54, hoog 75) | 0,12 | bewolkt | regen (46) | bewolkt | ✓ / – |
| 14 u | 7 | 3 | 0,7 | 0,18 | 0,42 | 97 (laag 70) | 0,23 | regen (0,1 mm) | regen (46) | bewolkt | – / – |
| 15 u | 6 | 8 | spoor | 0,62 | 0,80 | 88 (laag 74, hoog 0) | 0,72 | dunne bewolking | regen (46) | dunne bewolking | ✓ / – |
| 16 u | 8 | 0 | spoor | 1,04 | 0,77 | 63 (laag 62) | – (zon < 6°) | half bewolkt | regen (48) | bewolkt | ✗ / – |

- Direct-fractie satelliet 0,00 tot 13 u, daarna 0,25–0,30. Schiphol mat 11,9 mm, vrijwel alles van 8 tot 12 u; HARMONIE gaf voor die uren 22 mm, op het juiste moment. Bewolking ECMWF (gemiddelde van de leden): 100 / 100 / 100 / 100 / 100 / 95 / 79 / 58 / 49 %. k_sat en k_knmi om 16 u (1,04 en 0,77) zijn bij een zon onder de 6° niet betrouwbaar.
- **Dagicoon:** HARMONIE regen · ECMWF regen · waargenomen bewolkt. Beide ✗ volgens de maat, maar voor een dag met 11,9 mm en zeven natte uren is regen het juiste icoon (de maat toetst neerslag niet).
- **Overeenstemming per uur:** HARMONIE 2 van 3 getoetste uren (de zes regenuren niet geteld; op Schiphol waren ze alle zes nat) · ECMWF 0 van 0 (alle negen uren regen; zeven daarvan waren nat, 15 en 16 u alleen sporen).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 1 van 9 uren verkeerd (16 u), ECMWF 2 van 9 (15 en 16 u).
- **Gevoeligheid THIN_SUN:** twee HARMONIE-uren met bewolking ≥ 70 % en zon > 6°: 13 u (k_model 0,12, bewolkt) en 15 u (k_model 0,72, dunne bewolking). Beide goed bij elk paar uit de reeks (2 van 2); voor ECMWF geen getoetste uren. **Geen beste paar van de dag** (alle paren gelijk).
- **Wat opviel:** een regendag die HARMONIE goed had: dicht en nat tot 12 u, droog om 13 u, en om 15 u een opklaring onder een laag dek (6 achtsten, 48 minuten zon) die het model netjes als dunne bewolking gaf met k_model 0,72 tussen k_sat 0,62 en k_knmi 0,80. Het ensemble hield tot het eind 46–48 leden met regen, terwijl het om 15 en 16 u al droog was.

## 2026-11-18 (gecheckt op 2026-11-21)

Laatste dag met complete KNMI-uurgegevens (19 en 20 november nog leeg). HARMONIE via Open-Meteo (run van kort tevoren), ECMWF-ensemble 51 leden. Lichte uren: 8 t/m 16 u lokaal. Alle vier de bronnen kwamen in één keer binnen; hetzelfde script als op 14 t/m 20 november.

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 0 | 0 | 0,94 | 0,49 | 91 | – (zon < 6°) | regen (0,1 mm) | regen (51) | bewolkt | – / – |
| 9 u | 8 | 0 | 0,2 | 0,43 | 0,24 | 100 (laag 100) | 0,09 | regen (0,3 mm) | regen (51) | bewolkt | – / – |
| 10 u | 8 | 0 | 0,6 | 0,21 | 0,36 | 100 (laag 100) | 0,24 | bewolkt | regen (45) | bewolkt | ✓ / – |
| 11 u | 8 | 1 | 0,1 | 0,52 | 0,38 | 89 (laag 75, midden 24, hoog 15) | 0,67 | dunne bewolking | regen (45) | bewolkt | ✗ / – |
| 12 u | 8 | 2 | spoor | 0,42 | 0,44 | 74 (laag 26, midden 19, hoog 41) | 0,60 (net onder) | bewolkt | regen (45) | bewolkt | ✓ / – |
| 13 u | 8 | 0 | 0,1 | 0,40 | 0,40 | 82 (laag 28, midden 34, hoog 42) | 0,75 | dunne bewolking | regen (36) | bewolkt | ✗ / – |
| 14 u | 8 | 0 | spoor | 0,43 | 0,29 | 94 (laag 55) | 0,19 | bewolkt | regen (36) | bewolkt | ✓ / – |
| 15 u | 8 | 0 | spoor | 0,22 | 0,33 | 96 (laag 57) | 0,51 | bewolkt | regen (36) | bewolkt | ✓ / – |
| 16 u | 8 | 2 | spoor | 1,32 | 0,86 | 74 (laag 54) | – (zon < 6°) | bewolkt | regen (36) | bewolkt | ✓ / – |

- Direct-fractie satelliet 0,00–0,09 de hele dag (16 u 0,31 bij een zon onder de 6°). Schiphol mat 1,0 mm, verspreid over 9 t/m 13 u, verder sporen. Bewolking ECMWF (gemiddelde van de leden): 99 / 99 / 98 / 97 / 97 / 96 / 97 / 97 / 97 %; mediaan k van de leden 0,24–0,28. k_sat en k_knmi om 8 en 16 u (0,94 / 1,32) zijn bij een zon onder de 6° niet betrouwbaar.
- **Dagicoon:** HARMONIE bewolkt ✓ · ECMWF regen ✗ · waargenomen bewolkt. Met 1,0 mm in vier natte uren (telkens 0,1–0,6 mm) is regen hier verdedigbaar, maar zwakker dan op 17 november; hij blijft als fout geteld.
- **Overeenstemming per uur:** HARMONIE 5 van 7 getoetste uren (8 en 9 u regen niet geteld; 9 u was nat, 8 u droog) · ECMWF 0 van 0 (alle negen uren regen bij 36–51 leden; vier daarvan waren nat).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 0 van 9 uren verkeerd, ECMWF 0 van 9.
- **Gevoeligheid THIN_SUN:** zes HARMONIE-uren met bewolking ≥ 70 % en zon > 6°, alle zes werkelijk bewolkt, met k_model 0,24, 0,67, 0,60, 0,75, 0,19 en 0,51. Ondergrens 0,50 2/6, 0,55 3/6, 0,60 en 0,65 4/6, 0,70 5/6; de bovengrens maakt niets uit. **Beste paar van de dag: ondergrens 0,70 (met elke bovengrens), 5/6; het huidige paar 4/6**, het voorstel 0,65/0,90 ook 4/6. Voor ECMWF geen getoetste uren.
- **Wat opviel:** een grijze dag (8 achtsten, vrijwel geen zon, k_sat 0,21–0,52) waarop HARMONIE de bewolking goed had maar de straling onder het dek twee keer te hoog: 11 u (0,67, met 75 % lage bewolking) en 13 u (0,75, onder een mengsel van laag, midden en hoog). Het eerste uur is het tweede bewolkte uur in de band 0,65–0,70 waar alleen 0,70 helpt; het tweede redt geen grens. Het ensemble gaf weer de hele dag regen, ook op de vijf droge uren.

## 2026-11-20 (gecheckt op 2026-11-22)

Laatste dag met complete KNMI-uurgegevens (21 november nog leeg). Eerste check met de regels van versie 37 naast die van versie 36, gerekend met de formules van app.js zelf (`sunAltitude`, `clearSky`, `sunRatio`, `smoothAt`, `forecastKind`, `dayKindOf`; breedte en lengte uit het antwoord van Open-Meteo). Het script is eerst op 18 november nagelopen en gaf daar dezelfde k_model en uuricoontjes als het logboek en de backtest van 21 november (oud 5 van 7, nieuw 6 van 7). HARMONIE via Open-Meteo (run van kort tevoren), ECMWF-ensemble 51 leden, per lid gerekend. Lichte uren: 8 t/m 16 u lokaal. Alle vier de bronnen kwamen in één keer binnen.

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 0 | 0 | 0,99 | 0,83 | 57 (laag 29, midden 11, hoog 27) | – (zon < 6°) | half bewolkt | regen (37 van 51 leden) | bewolkt | ✗ / – |
| 9 u | 8 | 0 | 0 | 0,56 | 0,51 | 45 (laag 27, midden 32, hoog 16) | 0,89 | half bewolkt | regen (37) | bewolkt | ✗ / – |
| 10 u | 8 | 3 | 0 | 0,69 | 0,61 | 58 (laag 50, midden 50, hoog 13) | 0,18 | half bewolkt | bewolkt | dunne bewolking | ✗ / ✗ |
| 11 u | 2 | 5 | 0 | 1,00 | 0,77 | 37 (laag 25, midden 24, hoog 16) | 1,02 | half bewolkt | bewolkt | zonnig | ✗ / ✗ |
| 12 u | 8 | 8 | 0 | 0,90 | 0,92 | 31 (laag 5, midden 25, hoog 6) | 1,02 | half bewolkt | bewolkt | dunne bewolking | ✗ / ✗ |
| 13 u | 1 | 10 | 0 | 0,98 | 1,03 | 50 (laag 9, midden 50) | 0,57 | half bewolkt | bewolkt (oud: dunne bewolking) | zonnig | ✗ / ✗ |
| 14 u | 0 | 10 | 0 | 0,91 | 1,11 | 25 (midden 25) | 1,03 | zonnig | half bewolkt | zonnig | ✓ / ✗ |
| 15 u | 0 | 10 | 0 | 0,95 | 1,11 | 0 | 1,09 | zonnig | half bewolkt | zonnig | ✓ / ✗ |
| 16 u | 0 | 0 | 0 | 1,32 | 1,80 | 0 | – (zon < 6°) | zonnig | zonnig | zonnig | ✓ / ✓ |

- Direct-fractie satelliet: 0,14–0,21 tot 10 u, 0,41–0,67 vanaf 11 u. Geen neerslag op Schiphol en niet in HARMONIE. Bewolking ECMWF (gemiddelde van de leden): 99 / 98 / 95 / 88 / 78 / 64 / 48 / 30 / 19 %, met k (mediaan van de leden) 0,30–0,45 tot 12 u, daarna 0,61 / 0,71 / 0,85. k_sat en k_knmi om 8 en 16 u zijn bij een zon onder de 6° niet betrouwbaar.
- **Dagicoon:** waargenomen half bewolkt (vijf uren zonnig, twee dunne bewolking, twee bewolkt). HARMONIE half bewolkt ✓ (nieuw en oud gelijk). ECMWF bewolkt ✗ (nieuw en oud gelijk; per lid nieuw 26 bewolkt, 15 regen, 10 half bewolkt).
- **Overeenstemming per uur:** HARMONIE nieuw 3 van 9, oud 3 van 9 (geen enkel uur verschilt). ECMWF nieuw 1 van 7, oud 1 van 7 (8 en 9 u regen niet geteld; 13 u verschilt, bewolkt tegen dunne bewolking bij een mediaan-k van 0,61, allebei fout bij 1 achtste en volle zon).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 6 van 9 uren verkeerd (8 t/m 13 u: steeds 31–58 %, terwijl de waarnemer wisselde tussen 8 en 1–2 achtsten), ECMWF 4 van 9 (11 u en 13 t/m 15 u: te lang dicht).
- **Gevoeligheid:** geen enkel uur met alleen hoge bewolking en geen enkel HARMONIE-uur met bewolking ≥ 70 %, dus de sluierregel en THIN_SUN deden niet mee. Deze dag zegt niets over de grenzen van versie 37.
- **Wat opviel:** geen sluierdag. Een dichte, droge ochtend (8 achtsten tot 10 u) die tussen 10 en 13 u openbrak, met de waarnemer afwisselend op 8 en 1–2 achtsten, en een wolkenloze middag. HARMONIE had het dek 's ochtends al half open (31–58 %, lage en middelbare bewolking) en hield dat een uur te lang aan; de straling van het model sprong weer per uur (k_model 0,89 → 0,18 → 1,02, en 0,57 om 13 u bij 1 achtste en volle zon). Het ensemble klaarde drie uur te laat op en gaf 's ochtends regen bij 37 leden terwijl het droog bleef. De dunne-bewolkingsuren van 10 en 12 u (N = 8 bij k_sat 0,69 en 0,90) waren gaten in een brekend dek, geen sluier.

## 2026-11-19 (gecheckt op 2026-11-22)

Ingehaalde dag: 19 november kwam bij het KNMI tegelijk met 20 november binnen, en het ECMWF-ensemble van die dag is over een dag of twee niet meer op te halen. Daarom in dezelfde run meegenomen, zodat de stand sinds versie 37 bij de eerste dag begint. Zelfde script en bronnen als 20 november, ECMWF 51 leden. Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 0 | spoor | 1,31 | 0,37 | 100 (laag 100, midden 92, hoog 91) | – (zon < 6°) | regen (1,0 mm) | regen (51) | bewolkt | – / – |
| 9 u | 8 | 3 | 0 | 0,83 | 0,67 | 100 (laag 100, midden 58, hoog 83) | 0,13 | bewolkt | regen (51) | dunne bewolking | ✗ / – |
| 10 u | 8 | 3 | 0 | 0,66 | 0,65 | 100 (laag 74, midden 17, hoog 92) | 0,19 | regen (0,5 mm) | regen (49) | dunne bewolking | – / – |
| 11 u | 8 | 1 | spoor | 0,35 | 0,46 | 100 (laag 50, hoog 92) | 0,34 | regen (0,9 mm) | regen (49) | bewolkt | – / – |
| 12 u | 8 | 0 | 2,7 | 0,13 | 0,15 | 100 (laag 75, midden 25, hoog 85) | 0,28 | regen (0,5 mm) | regen (49) | bewolkt | – / – |
| 13 u | 8 | 0 | 0,9 | 0,05 | 0,26 | 100 (laag 100, midden 50, hoog 92) | 0,10 | regen (0,3 mm) | regen (51) | bewolkt | – / – |
| 14 u | 8 | 7 | 0,1 | 0,61 | 0,78 | 100 (laag 79, midden 46, hoog 98) | 0,14 | regen (0,9 mm) | regen (51) | dunne bewolking | – / – |
| 15 u | 8 | 8 | spoor | 0,64 | 0,77 | 100 (laag 34, midden 50, hoog 97) | 0,49 | bewolkt | regen (51) | dunne bewolking | ✗ / – |
| 16 u | 8 | 0 | 0 | 0,89 | 1,60 | 100 (laag 8, midden 47, hoog 99) | – (zon < 6°) | bewolkt | regen (37) | bewolkt | ✓ / – |

- Direct-fractie satelliet: 0,18–0,34 tot 10 u, 0,00 van 11 tot 13 u, 0,07–0,13 om 14 en 15 u. Schiphol mat overdag 3,7 mm (12 t/m 14 u), HARMONIE gaf 4,1 mm over zes lichte uren (8 u en 10 t/m 14 u). Bewolking ECMWF (gemiddelde van de leden): 84–94 % de hele dag, mediaan k van de leden 0,38–0,46.
- **Dagicoon:** waargenomen bewolkt (vier uren dunne bewolking, vijf bewolkt). HARMONIE regen ✗ en ECMWF regen ✗ volgens de maat, nieuw en oud gelijk (alle 51 leden regen). Bij 3,7 mm in drie natte lichte uren is regen verdedigbaar, zoals op 17 en 18 november; hij blijft als fout geteld.
- **Overeenstemming per uur:** HARMONIE nieuw 1 van 3, oud 1 van 3 (de zes regenuren niet geteld; drie daarvan waren op Schiphol nat, drie droog of een spoor). ECMWF 0 van 0 (alle negen uren regen bij 37–51 leden).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 0 van 9 uren verkeerd, ECMWF 0 van 9.
- **Gevoeligheid:** geen uur met alleen hoge bewolking (laag of midden steeds ≥ 30 %; om 16 u laag 8 % maar midden 47 %), dus de sluierregel deed niet mee. Twee THIN_SUN-uren (9 en 15 u, k_model 0,13 en 0,49), allebei waargenomen als dunne bewolking: elk paar uit {0,60–0,75} × {0,85–0,95} geeft 0 van 2. De fout zit in de straling van het model, niet in de grens.
- **Wat opviel:** geen sluierdag, wel een regendag met gaten: de waarnemer hield de hele dag 8 achtsten, maar om 9, 10, 14 en 15 u kwam er zon door (SQ 3–8, k_sat 0,61–0,83, k_knmi 0,65–0,78). HARMONIE had de lucht dicht en nat, met k_model 0,13–0,49 op die uren: te donker. De regen zelf zat in het model ruimer over de dag gespreid dan op Schiphol (zes natte uren tegen drie). Nieuw en oud geven op alle uren hetzelfde.

## 2026-11-21 (gecheckt op 2026-11-24)

Laatste dag met complete KNMI-uurgegevens (22 en 23 november nog leeg). Zelfde script en bronnen als 19 en 20 november (formules van app.js, breedte en lengte uit Open-Meteo); de grenzen in app.js zijn nog die van versie 37. ECMWF 51 leden. Alle bronnen kwamen in één keer binnen. Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 3 | spoor | 0,66 | 1,65 | 26 (laag 26) | – (zon < 6°) | zonnig | half bewolkt | dunne bewolking | ✗ / ✗ |
| 9 u | 6 | 5 | 0,3 | 0,93 | 0,85 | 25 (laag 25) | 1,01 | zonnig | half bewolkt | dunne bewolking | ✗ / ✗ |
| 10 u | 7 | 5 | 0,3 | 0,46 | 0,79 | 50 (laag 50) | 0,52 | half bewolkt | regen (41 van 51) | bewolkt | ✗ / – |
| 11 u | 8 | 3 | spoor | 0,61 | 0,63 | 51 (laag 51) | 1,01 | half bewolkt | regen (41) | dunne bewolking | ✗ / – |
| 12 u | 8 | 3 | 0,2 | 0,49 | 0,48 | 75 (laag 75) | 0,52 | bewolkt | regen (41) | bewolkt | ✓ / – |
| 13 u | 8 | 0 | 0,3 | 0,38 | 0,42 | 100 (laag 100) | 0,21 | regen (0,1 mm) | regen (45) | bewolkt | – / – |
| 14 u | 7 | 0 | 0,3 | 0,44 | 0,34 | 100 (laag 97, midden 25) | 0,23 | bewolkt | regen (45) | bewolkt | ✓ / – |
| 15 u | 7 | 3 | 0,2 | 0,31 | 0,48 | 99 (laag 93, midden 55) | 0,43 | regen (0,1 mm) | regen (45) | bewolkt | – / – |
| 16 u | 7 | 0 | spoor | 0,95 | 4,86 | 79 (laag 76, midden 35) | – (zon < 6°) | regen (0,3 mm) | half bewolkt | bewolkt | – / ✗ |

- Direct-fractie satelliet: 0,37 om 9 u, 0,26 om 11 u, verder 0,00–0,14. Geen hoge bewolking in HARMONIE (0 % de hele dag). Schiphol mat 1,6 mm verspreid over zes lichte uren (9, 10 en 12 t/m 15 u), HARMONIE gaf ongeveer 0,5 mm in drie uren (13, 15 en 16 u). Bewolking ECMWF (gemiddelde van de leden): 56 / 62 / 66 / 64 / 60 / 54 / 48 / 42 / 37 %, met een mediaan-k van 0,65–0,81. k_sat en k_knmi om 8 en 16 u zijn bij een zon onder de 6° niet betrouwbaar.
- **Dagicoon:** waargenomen bewolkt (drie uren dunne bewolking, zes bewolkt). HARMONIE bewolkt ✓ (nieuw en oud gelijk). ECMWF regen ✗ (nieuw en oud gelijk; per lid nieuw 38 regen, 9 bewolkt, 4 half bewolkt). Op Schiphol regende het in zes van de negen lichte uren, dus met dezelfde regel op de waarneming (regen in minstens de helft van de uren) was regen verdedigbaar; hij blijft als fout geteld.
- **Overeenstemming per uur:** HARMONIE nieuw 2 van 6, oud 2 van 6 (13, 15 en 16 u regen niet geteld; geen enkel uur verschilt). ECMWF nieuw 0 van 3, oud 0 van 3 (10 t/m 15 u regen niet geteld).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 4 van 9 uren verkeerd (8 t/m 11 u: 25–51 % lage bewolking bij 6–8 achtsten), ECMWF 9 van 9 (gemiddeld 37–66 % de hele dag bij 6–8 achtsten).
- **Gevoeligheid:** geen uur met alleen hoge bewolking, dus de sluierregel deed niet mee. Twee THIN_SUN-uren (12 en 14 u, k_model 0,52 en 0,23), allebei waargenomen als bewolkt: elk paar uit {0,60–0,75} × {0,85–0,95} geeft 2 van 2.
- **Wat opviel:** geen sluierdag. Een grijze dag met een laag dek (6–8 achtsten) en lichte buien, met 's ochtends af en toe zon door gaten (SQ 3–5). HARMONIE had het lage dek tot 11 u maar half dicht (25–51 %), en gaf om 9 en 11 u een volle zon (k_model 1,01) waar de satelliet 0,93 en 0,61 zag. Het ensemble trof de natte uren (10 t/m 15 u) goed maar zag de lucht te open. Nieuw en oud geven op alle uren hetzelfde.

## 2026-11-22 (gecheckt op 2026-11-25)

Laatste dag met complete KNMI-uurgegevens (23 en 24 november nog leeg). Zelfde script en bronnen als 19 t/m 21 november (formules van app.js, breedte en lengte uit Open-Meteo); de grenzen in app.js zijn nog die van versie 37. ECMWF 51 leden. Alle bronnen kwamen in één keer binnen. Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 5 | 5 | 0 | 1,43 | 2,42 | 5 (hoog 5) | – (zon < 6°) | zonnig | dunne bewolking (oud: half bewolkt) | half bewolkt | ✗ / ✗ (oud ✓) |
| 9 u | 0 | 10 | 0 | 0,88 | 1,72 | 1 | 1,01 | zonnig | half bewolkt | zonnig | ✓ / ✗ |
| 10 u | 0 | 10 | 0 | 0,92 | 1,09 | 0 | 1,01 | zonnig | half bewolkt | zonnig | ✓ / ✗ |
| 11 u | 0 | 10 | 0 | 0,99 | 1,11 | 0 | 1,04 | zonnig | half bewolkt | zonnig | ✓ / ✗ |
| 12 u | 0 | 10 | 0 | 1,00 | 1,09 | 0 | 1,04 | zonnig | half bewolkt | zonnig | ✓ / ✗ |
| 13 u | 0 | 10 | 0 | 0,99 | 1,06 | 1 | 1,04 | zonnig | zonnig | zonnig | ✓ / ✓ |
| 14 u | 0 | 10 | 0 | 0,89 | 1,08 | 2 | 1,03 | zonnig | zonnig | zonnig | ✓ / ✓ |
| 15 u | 0 | 10 | 0 | 0,93 | 1,13 | 1 | 1,09 | zonnig | zonnig | zonnig | ✓ / ✓ |
| 16 u | 0 | 0 | 0 | 1,44 | 1,37 | 6 (laag 6) | – (zon < 6°) | zonnig | zonnig | zonnig | ✓ / ✓ |

- Direct-fractie satelliet: 0,28–0,45 in de randuren, 0,64–0,69 rond het middaguur. Geen neerslag op Schiphol, in HARMONIE en (op één lid om 16 u na) in het ensemble. Bewolking ECMWF (gemiddelde van de leden): 65 / 65 / 61 / 49 / 32 / 21 / 19 / 23 / 27 %, vooral lage bewolking (mediaan laag 57–62 % tot 11 u), met een mediaan-k van 0,86–0,91 in de ochtend. k_sat en k_knmi om 8 en 16 u zijn bij een zon onder de 6° niet betrouwbaar.
- **Dagicoon:** waargenomen zonnig (acht uren zonnig, één half bewolkt). HARMONIE zonnig ✓ (nieuw en oud gelijk). ECMWF half bewolkt ✗ (nieuw en oud gelijk; per lid nieuw 34 half bewolkt, 15 zonnig, 2 bewolkt).
- **Overeenstemming per uur:** HARMONIE nieuw 8 van 9, oud 8 van 9 (geen enkel uur verschilt; alleen 8 u fout, zonnig bij 5 achtsten). ECMWF nieuw 4 van 9, oud 5 van 9: om 8 u valt de mediaan van de 51 leden (6 zonnig, 19 half bewolkt, 25 bewolkt) precies op het ene lid dat met de sluierregel dunne bewolking wordt (lage zon, dus geen k); met de oude regels is dat lid half bewolkt en is de mediaan half bewolkt, wat klopte. Een toevalstreffer van één lid, geen echte sluier in het ensemble.
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 1 van 9 uren verkeerd (8 u: 5 % bij 5 achtsten), ECMWF 4 van 9 (9 t/m 12 u: 32–65 % lage bewolking bij een wolkenloze hemel).
- **Gevoeligheid:** geen HARMONIE-uur met alleen hoge bewolking (hoog nergens boven 5 %) en geen uur met bewolking ≥ 70 %, dus de sluierregel en THIN_SUN deden bij HARMONIE niet mee. Deze dag zegt niets over de grenzen van versie 37, behalve het ene ECMWF-lid om 8 u.
- **Wat opviel:** geen sluierdag. Een stralend heldere dag (0 achtsten en volle zon van 9 tot 16 u) na wat bewolking bij zonsopkomst. HARMONIE had hem vrijwel perfect; het ensemble hield tot het middaguur een laag dek van 50–65 % vast dat er niet was; het dagicoon van het ensemble is daarmee voor de vierde dag op rij fout.

## 2026-11-23 (gecheckt op 2026-11-26)

Laatste dag met complete KNMI-uurgegevens (24 en 25 november nog leeg). Zelfde script en bronnen als 19 t/m 22 november (formules van app.js, breedte en lengte uit Open-Meteo); de grenzen in app.js zijn nog die van versie 37. ECMWF 51 leden. Alle bronnen kwamen in één keer binnen. Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 0 | 3 | 0 | 1,42 | 4,02 | 51 (laag 51, hoog 32) | – (zon < 6°) | half bewolkt | zonnig | zonnig | ✗ / ✓ |
| 9 u | 0 | 10 | 0 | 0,87 | 1,41 | 28 (laag 26, hoog 18) | 1,06 | zonnig | zonnig | zonnig | ✓ / ✓ |
| 10 u | 0 | 10 | 0 | 0,90 | 1,19 | 1 | 1,04 | zonnig | zonnig | zonnig | ✓ / ✓ |
| 11 u | 0 | 10 | 0 | 0,96 | 1,08 | 0 | 1,04 | zonnig | zonnig | zonnig | ✓ / ✓ |
| 12 u | 0 | 10 | 0 | 0,96 | 1,09 | 0 | 1,05 | zonnig | zonnig | zonnig | ✓ / ✓ |
| 13 u | 1 | 10 | 0 | 0,94 | 1,10 | 0 | 1,03 | zonnig | zonnig | zonnig | ✓ / ✓ |
| 14 u | 0 | 10 | 0 | 0,85 | 1,07 | 8 (hoog 8) | 1,04 | zonnig | half bewolkt | zonnig | ✓ / ✗ |
| 15 u | 8 | 8 | 0 | 0,69 | 0,81 | 16 (hoog 16) | 1,10 | zonnig | half bewolkt | dunne bewolking | ✗ / ✗ |
| 16 u | 3 | 0 | 0 | 1,44 | 1,54 | 9 (hoog 9) | – (zon < 6°) | zonnig | half bewolkt | half bewolkt | ✗ / ✓ |

- Direct-fractie satelliet: 0,24–0,40 in de ochtend, 0,53–0,57 rond het middaguur, 0,34 om 14 u en 0,08 om 15 u. Geen neerslag op Schiphol, in HARMONIE en in het ensemble. De 51 % om 8 u komt uit één momentopname: HARMONIE had om 7 UTC 100 % lage bewolking (en 62 % hoog) tussen twee uren met 0–5 %, en het gladmaken trekt dat het uur in. Om 15 u had HARMONIE ongladgemaakt 31 % alleen hoge bewolking (gladgemaakt 16 %). Bewolking ECMWF (gemiddelde van de leden): 23 / 29 / 32 / 33 / 32 / 34 / 40 / 48 / 56 %, vooral laag (mediaan laag 15–24 % tot 13 u, 32–46 % daarna), met een mediaan-k van 0,90–0,99. k_sat en k_knmi om 8 en 16 u zijn bij een zon onder de 6° niet betrouwbaar.
- **Dagicoon:** waargenomen zonnig (zeven uren zonnig, één half bewolkt, één dunne bewolking). HARMONIE zonnig ✓ (nieuw en oud gelijk). ECMWF half bewolkt ✗ (nieuw en oud gelijk; per lid nieuw 30 half bewolkt, 20 zonnig, 1 dunne bewolking; oud 31 half bewolkt, 20 zonnig).
- **Overeenstemming per uur:** HARMONIE nieuw 6 van 9, oud 6 van 9 (geen enkel uur verschilt). ECMWF nieuw 7 van 9, oud 7 van 9 (geen enkel uur verschilt in de mediaan; per lid verschuiven op een paar uren één of twee leden tussen dunne bewolking, bewolkt en half bewolkt).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 3 van 9 uren verkeerd (8 u: 51 % bij 0 achtsten; 15 u: 16 % bij 8 achtsten; 16 u: 9 % bij 3 achtsten), ECMWF 6 van 9 (10 t/m 15 u: 32–48 % bij 0–1 achtste, en 15 u ook 48 % bij 8 achtsten).
- **Gevoeligheid:** geen uur met alleen hoge bewolking na het gladmaken (om 15 u hoog 16 %) en geen uur met bewolking ≥ 70 %, dus de sluierregel en THIN_SUN deden niet mee. Alleen ongladgemaakt had 15 u met hoog 31 % en VEIL_HIGH 30 dunne bewolking gegeven, wat klopte; met VEIL_HIGH 40 of 50 niet. Eén uur, en de app maakt de lagen glad, dus geen aanwijzing voor de grens.
- **Wat opviel:** geen sluierdag, op één uur na. Een heldere dag (0–1 achtste en volle zon van 8 tot 14 u) met om 15 u een gesloten dunne laag (8 achtsten, toch 8 van de 10 minuten zon, k_sat 0,69); HARMONIE had die als 31 % hoge bewolking in één momentopname, die na het gladmaken wegviel. HARMONIE had verder één spookuur (8 u, een momentopname van 100 % laag die het gladmaken over het uur uitsmeerde). Het ensemble had de lucht weer te vol (lage bewolking 30–50 %) en kreeg voor de vijfde dag op rij het dagicoon fout.

## 2026-11-24 (gecheckt op 2026-11-27)

Ingehaald samen met 25 november: op 26 november ontbraken bij het KNMI nog beide dagen, en het ECMWF-archief bewaart maar een paar dagen. Zelfde script en bronnen als 19 t/m 23 november (formules van app.js, breedte en lengte uit Open-Meteo); de grenzen in app.js zijn nog die van versie 37. ECMWF 51 leden. Alle bronnen kwamen in één keer binnen. Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 0 | 3 | 0 | 1,48 | 4,28 | 100 (laag 100) | – (zon < 6°) | bewolkt | zonnig | zonnig | ✗ / ✓ |
| 9 u | 0 | 10 | 0 | 0,83 | 1,95 | 75 (laag 75) | 0,78 | dunne bewolking | zonnig | zonnig | ✗ / ✓ |
| 10 u | 0 | 10 | 0 | 0,84 | 1,63 | 26 (laag 26) | 1,05 | zonnig | zonnig | zonnig | ✓ / ✓ |
| 11 u | 0 | 10 | 0 | 0,93 | 1,43 | 1 | 1,04 | zonnig | zonnig | zonnig | ✓ / ✓ |
| 12 u | 0 | 10 | 0 | 0,97 | 1,30 | 1 | 1,06 | zonnig | zonnig | zonnig | ✓ / ✓ |
| 13 u | 7 | 10 | 0 | 0,96 | 1,14 | 0 | 1,06 | zonnig | zonnig | dunne bewolking | ✗ / ✗ |
| 14 u | 5 | 10 | 0 | 0,86 | 1,15 | 0 | 1,05 | zonnig | zonnig | half bewolkt | ✗ / ✗ |
| 15 u | 4 | 10 | 0 | 0,94 | 1,27 | 18 (hoog 18) | 1,12 | zonnig | zonnig | half bewolkt | ✗ / ✗ |
| 16 u | 0 | 0 | 0 | 1,60 | 2,89 | 35 (hoog 35) | – (zon < 6°) | half bewolkt | zonnig | zonnig | ✗ / ✓ |

- Direct-fractie satelliet: 0,31–0,43 in de randuren, 0,57–0,63 rond het middaguur (ook om 13 u, onder 7 achtsten). Geen neerslag op Schiphol, in HARMONIE en in het ensemble. HARMONIE had van 6 tot 8 UTC 100 % lage bewolking (mist of stratus) die er niet was. Bewolking ECMWF (gemiddelde van de leden): 16 / 12 / 11 / 14 / 20 / 24 / 25 / 23 / 23 %, mediaan-k 1,01–1,11. k_sat en k_knmi om 8 en 16 u zijn bij een zon onder de 6° niet betrouwbaar.
- **Dagicoon:** waargenomen zonnig (zes uren zonnig, twee half bewolkt, één dunne bewolking). HARMONIE nieuw zonnig ✓, oud half bewolkt ✗: de uren zijn gelijk (één bewolkt, één dunne bewolking, één half bewolkt, zes zonnig), maar met dunne bewolking op 0,50 is de score 0,22 (zonnig) en met 0,75 precies 0,25 (half bewolkt). ECMWF zonnig ✓ (nieuw en oud gelijk; per lid nieuw 45 zonnig, 4 half bewolkt, 2 dunne bewolking).
- **Overeenstemming per uur:** HARMONIE nieuw 3 van 9, oud 3 van 9 (geen enkel uur verschilt). ECMWF nieuw 6 van 9, oud 6 van 9 (geen enkel uur verschilt in de mediaan).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 6 van 9 uren verkeerd (8 en 9 u: 75–100 % laag bij 0 achtsten; 13 t/m 15 u: 0–18 % bij 4–7 achtsten; 16 u: 35 % bij 0 achtsten), ECMWF 3 van 9 (13 t/m 15 u: 23–25 % bij 4–7 achtsten).
- **Gevoeligheid:** één uur met alleen hoge bewolking, 16 u (hoog 35 %, lage zon, waargenomen zonnig): met VEIL_HIGH 30 dunne bewolking, met 40 en 50 half bewolkt; fout in alle drie. Eén THIN_SUN-uur (9 u, k_model 0,78 onder een lage laag die er niet was, waargenomen zonnig): fout voor elk paar.
- **Wat opviel:** geen sluierdag. Een heldere dag met 's middags een dunne laag (13 u 7 achtsten bij volle zon, k_sat 0,96) die geen van beide modellen zag. HARMONIE had 's ochtends een spookdek van lage bewolking; het ensemble had de dag goed, voor het eerst sinds 19 november ook het dagicoon. Het dagicoon van HARMONIE is het eerste dat sinds 19 november door versie 37 verandert, en ten goede, door het lagere gewicht van dunne bewolking.

## 2026-11-25 (gecheckt op 2026-11-27)

Laatste dag met complete KNMI-uurgegevens (26 november nog leeg). Zelfde script en bronnen als 24 november. ECMWF 51 leden. Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 0 | 0 | 1,57 | 2,08 | 100 (laag 50, hoog 84) | – (zon < 6°) | bewolkt | dunne bewolking | bewolkt | ✓ / ✗ |
| 9 u | 8 | 10 | 0 | 0,82 | 1,12 | 100 (laag 25, hoog 92) | 0,97 | dunne bewolking (oud: half bewolkt) | dunne bewolking (oud: half bewolkt) | dunne bewolking | ✓ / ✓ (oud ✗ / ✗) |
| 10 u | 8 | 10 | 0 | 0,86 | 1,10 | 99 (hoog 99) | 1,01 | dunne bewolking (oud: half bewolkt) | dunne bewolking (oud: half bewolkt) | dunne bewolking | ✓ / ✓ (oud ✗ / ✗) |
| 11 u | 8 | 10 | 0 | 0,92 | 1,14 | 86 (hoog 86) | 0,95 | dunne bewolking (oud: half bewolkt) | dunne bewolking (oud: half bewolkt) | dunne bewolking | ✓ / ✓ (oud ✗ / ✗) |
| 12 u | 8 | 10 | 0 | 0,96 | 1,12 | 58 (hoog 58) | 1,07 | dunne bewolking (oud: half bewolkt) | dunne bewolking (oud: half bewolkt) | dunne bewolking | ✓ / ✓ (oud ✗ / ✗) |
| 13 u | 8 | 10 | 0 | 0,92 | 1,11 | 30 (hoog 30) | 1,05 | half bewolkt | dunne bewolking (oud: half bewolkt) | dunne bewolking | ✗ / ✓ (oud ✗ / ✗) |
| 14 u | 8 | 10 | 0 | 0,79 | 1,12 | 9 (hoog 9) | 1,05 | zonnig | dunne bewolking (oud: half bewolkt) | dunne bewolking | ✗ / ✓ (oud ✗ / ✗) |
| 15 u | 8 | 10 | 0 | 0,93 | 1,27 | 11 (hoog 11) | 1,12 | zonnig | dunne bewolking (oud: half bewolkt) | dunne bewolking | ✗ / ✓ (oud ✗ / ✗) |
| 16 u | 8 | 0 | 0 | 1,57 | 3,90 | 25 (hoog 23) | – (zon < 6°) | zonnig | dunne bewolking (oud: half bewolkt) | bewolkt | ✗ / ✗ |

- Direct-fractie satelliet: 0,18–0,34 in de ochtend en de late middag, 0,47–0,57 rond het middaguur. Geen neerslag op Schiphol, in HARMONIE en in het ensemble. HARMONIE ongladgemaakt, hoge bewolking 6 t/m 16 UTC: 100 / 68 / 100 / 99 / 98 / 50 / 35 / 0 / 0 / 45 / 0 %; om 7 UTC één momentopname met 100 % laag, die het gladmaken over 8 u uitsmeert (laag 50). Bewolking ECMWF (mediaan van de leden): 88 / 80 / 72 / 63 / 57 / 54 / 52 / 52 / 53 %, vrijwel alleen hoog (laag en midden 0–5 %), mediaan-k 0,95–1,08. 8 en 16 u: zon onder 1°, geen zonneschijn gemeten, dus waargenomen bewolkt.
- **Dagicoon:** waargenomen dunne bewolking (zeven uren dunne bewolking, twee bewolkt). HARMONIE half bewolkt ✗ (nieuw en oud gelijk; nieuw vier van de negen uren dunne bewolking, net onder de helft). ECMWF nieuw dunne bewolking ✓, oud half bewolkt ✗ (per lid nieuw 47 dunne bewolking, 3 half bewolkt, 1 zonnig; oud alle 51 half bewolkt).
- **Overeenstemming per uur:** HARMONIE nieuw 5 van 9, oud 1 van 9 (9 t/m 12 u: de sluierregel maakt half bewolkt tot dunne bewolking). ECMWF nieuw 7 van 9, oud 0 van 9 (de mediaan is van 9 tot 16 u dunne bewolking in plaats van half bewolkt; alleen de randuren met een zon onder 1° zijn fout).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 5 van 9 uren verkeerd (12 t/m 16 u: 9–58 % bij 8 achtsten; de sluier verdwijnt in het model na 11 UTC), ECMWF 7 van 9 (10 t/m 16 u: 52–72 % bij 8 achtsten).
- **Gevoeligheid:** vijf HARMONIE-uren met alleen hoge bewolking, alle vijf waargenomen dunne bewolking. 9 t/m 12 u (hoog 58–92 %, k_model 0,95–1,07) zijn dunne bewolking bij elke VEIL_HIGH uit 30 / 40 / 50 en elke VEIL_SUN uit 0,55 / 0,60 / 0,65. 13 u (hoog precies 30 %, k_model 1,05) alleen met VEIL_HIGH 30; dan had HARMONIE vijf van de negen uren dunne bewolking en was ook het dagicoon dunne bewolking geworden (6 van 9 uren goed). VEIL_SUN maakt niets uit: de zon van het model is overal ≥ 0,95. Geen THIN_SUN-uren (alle uren met ≥ 70 % vallen onder de sluierregel of hebben geen k).
- **Wat opviel:** **een sluierdag**, en een duidelijke: 8 achtsten de hele dag en van 9 tot 15 u elke tien minuten zon (k_sat 0,79–0,96). De sluierregel doet precies wat hij moet doen: HARMONIE 1 → 5 uren goed, ECMWF 0 → 7 en het ensembledagicoon van half bewolkt naar dunne bewolking. HARMONIE mist het dagicoon alleen omdat de sluier in het model om 12 UTC oplost terwijl hij in werkelijkheid tot zonsondergang bleef.

## 2026-11-26 (gecheckt op 2026-11-30)

Ingehaald samen met 27 en 28 november (op 30 november was 28 november de laatste complete KNMI-dag; 26 en 27 stonden nog niet in het logboek en het ECMWF-archief bewaart maar een paar dagen). Zelfde script en bronnen als 24 en 25 november (formules van app.js, breedte en lengte uit Open-Meteo); de grenzen in app.js zijn nog die van versie 37. ECMWF 51 leden. Alle bronnen kwamen in één keer binnen. Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 2 | 0 | 1,46 | 2,44 | 100 (laag 100, hoog 97) | – (zon < 6°) | bewolkt | dunne bewolking | bewolkt | ✓ / ✗ |
| 9 u | 8 | 10 | 0 | 0,86 | 1,14 | 100 (laag 100, hoog 100) | 0,61 | bewolkt (oud: dunne bewolking) | dunne bewolking (oud: half bewolkt) | dunne bewolking | ✗ / ✓ (oud ✓ / ✗) |
| 10 u | 8 | 10 | 0 | 0,80 | 1,06 | 100 (laag 100, hoog 92) | 0,54 | bewolkt | dunne bewolking (oud: half bewolkt) | dunne bewolking | ✗ / ✓ (oud ✗ / ✗) |
| 11 u | 8 | 10 | 0 | 0,93 | 1,06 | 100 (laag 100, hoog 84) | 0,19 | regen (0,1 mm) | dunne bewolking (oud: half bewolkt) | dunne bewolking | – / ✓ (oud – / ✗) |
| 12 u | 8 | 10 | 0 | 0,95 | 1,11 | 90 (laag 76, hoog 81) | 0,23 | bewolkt | dunne bewolking (oud: half bewolkt) | dunne bewolking | ✗ / ✓ (oud ✗ / ✗) |
| 13 u | 8 | 10 | 0 | 0,82 | 1,13 | 69 (laag 29, hoog 67) | 0,98 | dunne bewolking (oud: half bewolkt) | dunne bewolking | dunne bewolking | ✓ / ✓ (oud ✗ / ✓) |
| 14 u | 8 | 10 | 0 | 0,65 | 0,67 | 69 (laag 30, hoog 52) | 0,91 | half bewolkt | dunne bewolking | dunne bewolking | ✗ / ✓ |
| 15 u | 8 | 10 | 0 | 0,74 | 1,03 | 67 (laag 54, hoog 35) | 0,62 | half bewolkt | dunne bewolking (oud: half bewolkt) | dunne bewolking | ✗ / ✓ (oud ✗ / ✗) |
| 16 u | 8 | 0 | 0 | 1,53 | 2,92 | 51 (laag 29, midden 9, hoog 31) | – (zon < 6°) | half bewolkt | bewolkt | bewolkt | ✗ / ✓ |

- Direct-fractie satelliet: 0,20–0,30 in de meeste uren, 0,50–0,55 om 11 en 12 u, 0,08 om 14 u. Geen neerslag op Schiphol en in het ensemble; HARMONIE gaf om 11 u precies 0,1 mm. HARMONIE had ongladgemaakt van 6 tot 11 UTC 99–100 % lage bewolking (een spookdek: de waarnemer zag een gesloten dunne lucht met volle zon), om 12 en 13 UTC 3–9 % laag en 55–57 % hoog, om 14 UTC weer 100 % laag. Bewolking ECMWF (mediaan van de leden): 99 / 99 / 98 / 97 / 97 / 95 / 89 / 85 / 80 %, tot 12 u vrijwel alleen hoog (laag 0–20 %), daarna meer laag en midden (laag 42–53 % om 12–13 u, midden 59–69 % om 15–16 u); mediaan-k 0,77–0,95. 8 en 16 u: zon onder 1°, (bijna) geen zonneschijn gemeten, dus waargenomen bewolkt.
- **Dagicoon:** waargenomen dunne bewolking (zeven uren dunne bewolking, twee bewolkt). HARMONIE bewolkt ✗ (nieuw en oud gelijk). ECMWF nieuw dunne bewolking ✓, oud half bewolkt ✗ (per lid nieuw alle 51 dunne bewolking; oud 27 half bewolkt, 24 dunne bewolking).
- **Overeenstemming per uur:** HARMONIE nieuw 2 van 8, oud 2 van 8 (11 u regen niet geteld; nieuw wint 13 u door de sluierregel, oud wint 9 u omdat k_model 0,61 onder de oude ondergrens 0,60 nog dunne bewolking gaf). ECMWF nieuw 8 van 9, oud 3 van 9 (9 t/m 12 en 15 u: dunne bewolking in plaats van half bewolkt).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 4 van 9 uren verkeerd (13 t/m 16 u: 51–69 % bij 8 achtsten), ECMWF 0 van 9.
- **Gevoeligheid:** twee HARMONIE-uren met alleen hoge bewolking. 13 u (hoog 67 %, k_model 0,98, waargenomen dunne bewolking) is dunne bewolking bij elke VEIL_HIGH uit 30 / 40 / 50 en elke VEIL_SUN uit 0,55 / 0,60 / 0,65. 16 u (hoog 31 %, lage zon, waargenomen bewolkt): met VEIL_HIGH 30 dunne bewolking, met 40 en 50 half bewolkt, fout in alle drie. Drie THIN_SUN-uren, alle drie waargenomen dunne bewolking onder het spookdek van lage bewolking (k_model 0,61, 0,54 en 0,23): ondergrens 0,60 1 van 3, ondergrens 0,65–0,75 0 van 3; de bovengrens maakt niets uit.
- **Wat opviel:** **een sluierdag**, de tweede op rij: 8 achtsten de hele dag en van 9 tot 15 u elke tien minuten zon (k_sat 0,65–0,95). Het ensemble zag de sluier en de nieuwe regels maken daar bijna alles goed (3 → 8 uren, dagicoon goed). HARMONIE zag in plaats van de sluier een dicht laag dek en had daardoor niets aan de sluierregel; de ondergrens 0,70 kost hier één uur dat de oude ondergrens toevallig goed had.

## 2026-11-27 (gecheckt op 2026-11-30)

Ingehaald, zie 26 november. ECMWF 51 leden. Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 0 | 3 | 0 | 1,60 | 3,46 | 75 (laag 75) | – (zon < 6°) | bewolkt | zonnig | zonnig | ✗ / ✓ |
| 9 u | 4 | 10 | 0 | 0,84 | 1,56 | 100 (laag 100) | 0,44 | bewolkt | zonnig | half bewolkt | ✗ / ✗ |
| 10 u | 8 | 10 | 0 | 0,85 | 1,32 | 75 (laag 75) | 0,63 | bewolkt (oud: dunne bewolking) | zonnig | dunne bewolking | ✗ / ✗ (oud ✓ / ✗) |
| 11 u | 0 | 10 | 0 | 0,93 | 1,19 | 49 (laag 49) | 1,08 | half bewolkt | half bewolkt | zonnig | ✗ / ✗ |
| 12 u | 0 | 10 | 0 | 1,00 | 1,13 | 73 (laag 73, hoog 6) | 0,88 | dunne bewolking (oud: half bewolkt) | half bewolkt | zonnig | ✗ / ✗ |
| 13 u | 8 | 10 | 0 | 0,95 | 1,13 | 99 (laag 99, hoog 25) | 0,53 | bewolkt | half bewolkt | dunne bewolking | ✗ / ✗ |
| 14 u | 8 | 10 | 0 | 0,87 | 1,04 | 100 (laag 100, hoog 38) | 0,45 | bewolkt | half bewolkt | dunne bewolking | ✗ / ✗ |
| 15 u | 8 | 8 | 0 | 1,00 | 0,84 | 100 (laag 100, hoog 28) | 0,49 | bewolkt | dunne bewolking (oud: half bewolkt) | dunne bewolking | ✗ / ✓ (oud ✗ / ✗) |
| 16 u | 8 | 0 | 0 | 1,27 | 2,47 | 76 (laag 74, hoog 11) | – (zon < 6°) | bewolkt | dunne bewolking (oud: half bewolkt) | bewolkt | ✓ / ✗ |

- Direct-fractie satelliet: 0,25–0,36 in de ochtend en de late middag, 0,49–0,68 rond het middaguur. Geen neerslag op Schiphol, in HARMONIE en in het ensemble. HARMONIE had ongladgemaakt van 7 tot 9 UTC en van 11 tot 15 UTC 95–100 % lage bewolking, met één uur (10 UTC) van 1 %: in werkelijkheid een heldere ochtend (0 achtsten om 8, 11 en 12 u) en vanaf 13 u een gesloten dunne laag met volle zon. Bewolking ECMWF (mediaan van de leden): 26 / 24 / 25 / 34 / 40 / 48 / 59 / 68 / 70 %, eerst vooral hoog, rond het middaguur 23–28 % laag, 's middags weer vooral hoog (36–64 %); mediaan-k 0,90–1,12.
- **Dagicoon:** waargenomen half bewolkt (drie uren zonnig, één half bewolkt, vier dunne bewolking, één bewolkt). HARMONIE bewolkt ✗ (nieuw en oud gelijk). ECMWF half bewolkt ✓ (nieuw en oud gelijk; per lid nieuw 45 half bewolkt, 4 dunne bewolking, 2 zonnig; oud alle 51 half bewolkt).
- **Overeenstemming per uur:** HARMONIE nieuw 1 van 9, oud 2 van 9 (oud wint 10 u: k_model 0,63 valt onder de oude ondergrens 0,60 nog in dunne bewolking; 12 u verschilt ook maar is voor beide fout). ECMWF nieuw 2 van 9, oud 1 van 9 (15 u: dunne bewolking in plaats van half bewolkt; 16 u verschilt ook maar is voor beide fout).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 4 van 9 uren verkeerd (8, 11 en 12 u: 49–75 % laag bij 0 achtsten; 9 u: 100 % bij 4 achtsten), ECMWF 8 van 9 (9 t/m 12 u: 25–43 % bij 0–8 achtsten in de verkeerde klasse; 13 t/m 16 u: 48–70 % bij 8 achtsten).
- **Gevoeligheid:** geen uur met alleen hoge bewolking, dus de sluierregel deed niet mee. Zes THIN_SUN-uren, alle onder een laag dek in HARMONIE dat er niet was (k_model 0,44, 0,63, 0,88, 0,53, 0,45 en 0,49; waargenomen half bewolkt, dunne bewolking, zonnig, en drie keer dunne bewolking): ondergrens 0,60 1 van 6, ondergrens 0,65–0,75 0 van 6; de bovengrens maakt niets uit.
- **Wat opviel:** geen sluierdag (heldere ochtend, pas vanaf 13 u een gesloten dunne laag met volle zon). HARMONIE had de hele dag een spookdek van lage bewolking (bewolkt dagicoon op een half bewolkte dag); het ensemble had de lucht te leeg in de ochtend en te vol rond het middaguur, maar het dagicoon goed. Net als op 26 november wint de oude ondergrens 0,60 een HARMONIE-uur waar het model een laag dek verzon en de zon toch half doorliet.

## 2026-11-28 (gecheckt op 2026-11-30)

Laatste dag met complete KNMI-uurgegevens (29 november nog leeg). Zelfde script en bronnen als 26 november. ECMWF 51 leden. Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 6 | 2 | 0 | 1,29 | 2,75 | 93 (hoog 93) | – (zon < 6°) | dunne bewolking | dunne bewolking | bewolkt | ✗ / ✗ |
| 9 u | 8 | 10 | 0 | 0,59 | 1,38 | 95 (hoog 95) | 0,85 | dunne bewolking (oud: half bewolkt) | dunne bewolking (oud: half bewolkt) | bewolkt | ✗ / ✗ |
| 10 u | 8 | 10 | 0 | 0,55 | 0,89 | 99 (hoog 99) | 0,85 | dunne bewolking | dunne bewolking (oud: half bewolkt) | bewolkt | ✗ / ✗ |
| 11 u | 8 | 10 | 0 | 0,79 | 0,88 | 100 (hoog 100) | 0,97 | dunne bewolking (oud: half bewolkt) | dunne bewolking (oud: half bewolkt) | dunne bewolking | ✓ / ✓ (oud ✗ / ✗) |
| 12 u | 8 | 10 | 0 | 0,88 | 0,92 | 100 (hoog 100) | 0,98 | dunne bewolking (oud: half bewolkt) | dunne bewolking (oud: half bewolkt) | dunne bewolking | ✓ / ✓ (oud ✗ / ✗) |
| 13 u | 8 | 7 | 0 | 0,80 | 0,73 | 100 (hoog 100) | 0,80 | dunne bewolking | dunne bewolking (oud: half bewolkt) | dunne bewolking | ✓ / ✓ (oud ✓ / ✗) |
| 14 u | 8 | 10 | 0 | 0,54 | 0,63 | 100 (hoog 100) | 0,66 | dunne bewolking | dunne bewolking (oud: half bewolkt) | bewolkt | ✗ / ✗ |
| 15 u | 8 | 3 | 0 | 0,73 | 0,52 | 100 (hoog 100) | 0,62 | dunne bewolking | dunne bewolking (oud: half bewolkt) | dunne bewolking | ✓ / ✓ (oud ✓ / ✗) |
| 16 u | 8 | 0 | 0 | 1,23 | 1,85 | 100 (hoog 100) | – (zon < 6°) | dunne bewolking | dunne bewolking | bewolkt | ✗ / ✗ |

- Direct-fractie satelliet: 0,03–0,04 om 9, 10 en 14 u, 0,25–0,40 om 11 t/m 13 u, 0,11–0,13 om 8 en 15 u. Geen neerslag op Schiphol, in HARMONIE en in het ensemble. Beide modellen hadden de hele dag een gesloten laag van alleen hoge bewolking (HARMONIE 88–100 %, laag en midden 0–1 %; ECMWF mediaan 91–100 % hoog, laag 0–3 %), mediaan-k ECMWF 0,86–0,95. Schiphol mat tot 14 u bijna elke tien minuten zon, maar de satelliet zag om 9, 10 en 14 u maar 0,54–0,59 van een heldere hemel met vrijwel geen directe straling: een dikke sluier, net onder de grens van 0,60 van de maat.
- **Dagicoon:** waargenomen bewolkt (vier uren dunne bewolking, vijf bewolkt; score 0,78, en vier dunne uren is minder dan twee keer vijf). HARMONIE dunne bewolking ✗ (nieuw en oud gelijk). ECMWF nieuw dunne bewolking ✗, oud half bewolkt ✗ (per lid nieuw alle 51 dunne bewolking; oud 36 half bewolkt, 15 dunne bewolking).
- **Overeenstemming per uur:** HARMONIE nieuw 4 van 9, oud 2 van 9 (11 en 12 u: de sluierregel maakt half bewolkt tot dunne bewolking; 9 u verschilt ook maar is voor beide fout). ECMWF nieuw 4 van 9, oud 0 van 9.
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 0 van 9 uren verkeerd, ECMWF 0 van 9.
- **Gevoeligheid:** alle negen HARMONIE-uren hebben alleen hoge bewolking (93–100 %); vier waargenomen dunne bewolking, vijf bewolkt (8 en 16 u bij een zon onder 1°, 9, 10 en 14 u met k_sat 0,54–0,59). Geen VEIL_HIGH uit 30 / 40 / 50 verandert iets; VEIL_SUN 0,55 en 0,60 ook niet, 0,65 maakt alleen 15 u (k_model 0,62) bewolkt en dat is fout. k_model was in de bewolkte uren 0,66–0,85, dus pas een VEIL_SUN van 0,86 had 9, 10 en 14 u goed gemaakt, en dan ook 13 u (0,80) en 15 u (0,62) fout. Geen THIN_SUN-uren (alles valt onder de sluierregel).
- **Wat opviel:** **een sluierdag, maar een dikke**: 6–8 achtsten de hele dag en tot 14 u bijna doorlopend zon op Schiphol, terwijl de satelliet in de helft van de uren net onder 0,60 bleef. De modellen hadden de bewolking precies goed; het verschil zit in de maat. Met een satellietgrens van 0,55 in plaats van 0,60 waren 9 en 10 u dunne bewolking geweest, had HARMONIE 6 van 9 uren gehad en was ook de waargenomen dagklasse dunne bewolking geworden (zes dunne uren tegen drie bewolkte), en daarmee het dagicoon van beide modellen goed. Een grens van de app had hier niets kunnen verbeteren.

## 2026-11-29 (gecheckt op 2026-12-02)

Laatste dag met complete KNMI-uurgegevens (30 november en 1 december nog leeg). Gerekend met de formules uit app.js (zonshoogte, heldere hemel, gladmaken, `forecastKind` en `dayKindOf`), met de stand van nu: versie 37 plus de mistregel van versie 39 (zicht van HARMONIE, `medianAt`, onder 1 km → mist). ECMWF 51 leden. Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 0 | spoor | 2,02 | 0,83 | 100 (laag, midden en hoog 100) | – (zon < 6°) | regen (0,2 mm) | regen (48) | bewolkt | – / – |
| 9 u | 8 | 0 | 1,5 | 0,16 | 0,18 | 100 (laag, midden en hoog 100) | 0,03 | regen (0,5 mm) | regen (48) | bewolkt | – / – |
| 10 u | 8 | 0 | 2,2 | 0,05 | 0,15 | 100 (laag, midden en hoog 100) | 0,01 | regen (1,4 mm) | regen (50) | bewolkt | – / – |
| 11 u | 8 | 0 | 0,8 | 0,08 | 0,12 | 100 (laag, midden en hoog 100) | 0,02 | regen (2,0 mm) | regen (50) | bewolkt | – / – |
| 12 u | 8 | 0 | spoor | 0,14 | 0,11 | 100 (laag, midden en hoog 100) | 0,03 | regen (0,6 mm) | regen (50) | bewolkt | – / – |
| 13 u | 8 | 0 | 0,7 | 0,15 | 0,09 | 100 (laag, midden en hoog 100) | 0,03 | regen (0,3 mm) | regen (49) | bewolkt | – / – |
| 14 u | 8 | 0 | 0,2 | 0,13 | 0,13 | 100 (laag 100, midden 95, hoog 100) | 0,03 | regen (0,8 mm) | regen (49) | bewolkt | – / – |
| 15 u | 8 | 0 | spoor | 0,18 | 0,15 | 100 (laag 100, midden 65, hoog 100) | 0,08 | bewolkt | regen (49) | bewolkt | ✓ / – |
| 16 u | 8 | 0 | spoor | 0,49 | 2,08 | 100 (laag 100, midden 20, hoog 83) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |

- Direct-fractie satelliet: 0,41 om 8 u (zon onder 6°), 0,11 om 9 u, daarna 0,00. Geen minuut zon op Schiphol. Schiphol mat overdag 5,4 mm (9, 10, 11, 13 en 14 u; sporen om 8, 12, 15 en 16 u), HARMONIE gaf 5,8 mm over zeven lichte uren (8 t/m 14 u), met het meeste een uur later dan gemeten (2,0 mm om 11 u, Schiphol 2,2 mm om 10 u). Bewolking ECMWF (mediaan van de leden): 100 % de hele dag, mediaan-k 0,12–0,22; 48–50 leden regen van 8 t/m 15 u, om 16 u nog één.
- **Mist:** de mistregel deed overdag niet mee. Het zicht van HARMONIE bleef in de lichte uren boven 7 km (glad); Schiphol zakte van 2,2 km om 15 u naar 1,3 km om 16 u. De mist van 29 op 30 november begon na de lichte uren.
- **Dagicoon:** waargenomen bewolkt (negen uren bewolkt, score 1,0). HARMONIE regen ✗ en ECMWF regen ✗ volgens de maat, nieuw en oud gelijk (alle 51 leden regen, nieuw en oud). Bij 5,4 mm in vijf van de negen lichte uren is regen hier meer dan verdedigbaar: de regel van de app (regen in minstens de helft van de uren) had over de gemeten uren zelf ook regen gegeven. Hij blijft als fout geteld, net als 19 november.
- **Overeenstemming per uur:** HARMONIE nieuw 2 van 2, oud 2 van 2 (de zeven regenuren niet geteld; vijf daarvan waren op Schiphol nat, twee een spoor). ECMWF nieuw 1 van 1, oud 1 van 1 (acht regenuren niet geteld).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 0 van 9 uren verkeerd, ECMWF 0 van 9.
- **Gevoeligheid:** geen uur met alleen hoge bewolking (laag steeds 100 %), dus de sluierregel deed niet mee. Eén THIN_SUN-uur (15 u, k_model 0,08, bewolkt), goed voor elk paar uit {0,60–0,75} × {0,85–0,95}.
- **Wat opviel:** geen sluierdag: een grijze regendag met 8 achtsten en geen zon, die beide modellen goed hadden (dicht, nat, donker). Nieuw en oud geven op alle uren en dagen hetzelfde; de dag zegt niets over de regels van versie 37. De enige fout is het dagicoon regen tegen een maat die geen regen kent.

## 2026-11-30 (gecheckt op 2026-12-03)

Laatste dag met complete KNMI-uurgegevens (1 en 2 december nog leeg). Gerekend met de formules uit app.js, met de stand van nu: versie 37 plus de mistregel van versie 39 (grenzen ongewijzigd: THIN_SUN 0,70/0,90, VEIL_HIGH 40, VEIL_SUN 0,60, FOG_VIS 1000 m). ECMWF 51 leden. Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 0 | 0 | 1,52 | 2,01 | 100 (laag 100, hoog 47) | – (zon < 6°) | mist (zicht 380 m; zonder mistregel en oud: bewolkt) | bewolkt | bewolkt (Schiphol: mist, 300 m) | – / ✓ |
| 9 u | 8 | 0 | 0 | 0,61 | 0,46 | 100 (laag 100, hoog 14) | 0,22 | mist (380 m; oud: bewolkt) | dunne bewolking | bewolkt | – / ✗ |
| 10 u | 8 | 0 | 0 | 0,52 | 0,42 | 90 (laag 90) | 0,45 | mist (260 m; oud: bewolkt) | dunne bewolking | bewolkt | – / ✗ |
| 11 u | 8 | 0 | 0 | 0,46 | 0,51 | 72 (laag 56, hoog 17) | 0,61 | mist (260 m; zonder mistregel bewolkt, oud: dunne bewolking) | dunne bewolking | bewolkt | – / ✗ |
| 12 u | 8 | 10 | 0 | 0,81 | 0,83 | 74 (laag 15, hoog 58) | 0,97 | dunne bewolking (oud: half bewolkt) | bewolkt (oud: dunne bewolking) | dunne bewolking | ✓ / ✗ (oud ✗ / ✓) |
| 13 u | 7 | 10 | 0 | 0,87 | 0,82 | 91 (laag 25, hoog 91) | 0,97 | dunne bewolking (oud: half bewolkt) | bewolkt | dunne bewolking | ✓ / ✗ (oud ✗ / ✗) |
| 14 u | 8 | 5 | 0 | 0,43 | 0,65 | 77 (laag 51, hoog 76) | 0,39 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 15 u | 8 | 0 | 0 | 0,28 | 0,39 | 30 (laag 26, hoog 29) | 1,01 | half bewolkt | bewolkt | bewolkt | ✗ / ✓ |
| 16 u | 8 | 0 | 0 | 1,47 | 1,17 | 28 (laag 26) | – (zon < 6°) | zonnig | bewolkt | bewolkt | ✗ / ✓ |

- Direct-fractie satelliet: 0,03–0,07 van 8 t/m 11 u en om 15 u, 0,28 en 0,38 om 12 en 13 u, 0,12 om 14 u (0,37 om 16 u bij een zon onder 6°). Geen neerslag op Schiphol, in HARMONIE en in het ensemble (0 leden). Zicht Schiphol (VV aan het eind van het uur): 300 m om 9:00, daarna 3,4–6 km; volgens verificatie/mist.md trok de mist om 9:25 op. ECMWF (mediaan van de leden): 94–100 % de hele dag, bijna alleen laag (82–100 %), hoog 14–72 %; mediaan-k 0,71–0,77 van 9 t/m 11 u, 0,69 om 12 u, 0,46–0,57 daarna.
- **Mist:** HARMONIE hield de mist (zicht 120–580 m, glad 260–380 m) tot 12 u vast, twee uren langer dan gemeten; alleen 8 u was echt mist. De maat kent geen mist, dus de vier mist-uren van HARMONIE tellen hieronder niet mee, net als regenuren, en dan ook niet voor oud (de mistregel staat los van versie 36/37). Zonder mistregel waren 8 t/m 11 u bewolkt geweest (goed) bij nieuw, en bij oud 11 u dunne bewolking (k_model 0,61, fout).
- **Dagicoon:** waargenomen bewolkt (zeven uren bewolkt, twee dunne bewolking; score 0,89). HARMONIE bewolkt ✓ (nieuw, nieuw zonder mistregel en oud gelijk). ECMWF bewolkt ✓, nieuw en oud (per lid nieuw 48 bewolkt, 2 dunne bewolking, 1 half bewolkt; oud 33 bewolkt, 18 dunne bewolking).
- **Overeenstemming per uur:** HARMONIE nieuw 3 van 5, oud 1 van 5 (de vier mist-uren niet geteld; zonder mistregel over alle negen uren nieuw 7 van 9, oud 4 van 9). ECMWF nieuw 4 van 9, oud 5 van 9.
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 2 van 9 uren verkeerd (15 en 16 u: het model brak het dek open, 1–9 % ongladgemaakt, terwijl het tot de avond 8 achtsten bleef), ECMWF 0 van 9.
- **Gevoeligheid:** twee HARMONIE-uren met alleen hoge bewolking (12 u hoog 58 %, 13 u 91 %, beide k_model 0,97, werkelijk dunne bewolking): dunne bewolking bij elke VEIL_HIGH uit 30 / 40 / 50 en VEIL_SUN uit 0,55 / 0,60 / 0,65, goed; de oude regels gaven half bewolkt. Eén THIN_SUN-uur (14 u, k_model 0,39, bewolkt), goed voor elk paar uit {0,60–0,75} × {0,85–0,95}; zonder mistregel was 11 u (k_model 0,61, laag 56 %, bewolkt) er een tweede geweest, goed voor ondergrens 0,65–0,75 en fout voor 0,60. ECMWF over de negen uren: ondergrens 0,60 en 0,65 5/9, 0,70 4/9, 0,75 6/9, bij elke bovengrens. Het verschil zit om 12 u (mediaan-k 0,69, net onder 0,70: 30 leden bewolkt tegen 21 dunne bewolking, met 0,60 andersom) en 9 t/m 11 u (k 0,71–0,77 onder een laag dek dat de satelliet op 0,46–0,61 hield; daar is alleen 0,75 goed).
- **Wat opviel:** geen sluierdag: mist en een dicht laag dek tot 12 u, rond het middaguur twee uren een sluier met volle zon (10 minuten per 10, k_sat 0,81–0,87), daarna weer dicht en donker. HARMONIE had de sluier precies en de sluierregel maakte beide uren goed; zijn fouten zitten in de mist die twee uren te lang bleef en het dek dat 's middags te vroeg openbrak. Bij het ensemble kostte de ondergrens 0,70 één uur (12 u, mediaan-k 0,69), en de ochtend onder het lage dek was voor elke ondergrens onder 0,75 fout: ECMWF liet daar te veel zon door.

## 2026-12-01 (gecheckt op 2026-12-04)

Laatste dag met complete KNMI-uurgegevens (2 en 3 december nog leeg). Gerekend met de formules uit app.js, met de stand van nu: versie 37 plus de mistregel van versie 39 (grenzen ongewijzigd: THIN_SUN 0,70/0,90, VEIL_HIGH 40, VEIL_SUN 0,60, FOG_VIS 1000 m). ECMWF 51 leden. Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 0 | 0 | 2,23 | 2,48 | 100 (laag 100, midden 99, hoog 96) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 9 u | 8 | 0 | 0 | 0,66 | 0,52 | 100 (laag 100, midden 78, hoog 97) | 0,25 | bewolkt | dunne bewolking | bewolkt | ✓ / ✗ |
| 10 u | 8 | 0 | 0 | 1,03 | 0,45 | 95 (laag 75, midden 35, hoog 94) | 0,50 | bewolkt | dunne bewolking | bewolkt | ✓ / ✗ |
| 11 u | 8 | 3 | 0 | 1,03 | 0,72 | 66 (laag 25, midden 6, hoog 66) | 0,99 | dunne bewolking (oud: half bewolkt) | dunne bewolking | dunne bewolking | ✓ / ✓ (oud ✗ / ✓) |
| 12 u | 8 | 3 | 0 | 1,03 | 0,72 | 38 (laag 0, midden 17, hoog 23) | 0,99 | half bewolkt | bewolkt (oud: dunne bewolking) | dunne bewolking | ✗ / ✗ (oud ✗ / ✓) |
| 13 u | 8 | 10 | 0 | 0,99 | 0,92 | 36 (laag 0, midden 33, hoog 6) | 0,83 | half bewolkt | bewolkt | dunne bewolking | ✗ / ✗ |
| 14 u | 8 | 10 | 0 | 0,89 | 1,11 | 44 (laag 25, midden 17, hoog 26) | 1,00 | half bewolkt | bewolkt | dunne bewolking | ✗ / ✗ |
| 15 u | 8 | 7 | 0 | 1,06 | 0,65 | 75 (laag 72, midden 5, hoog 67) | 0,22 | bewolkt | bewolkt (oud: dunne bewolking) | dunne bewolking | ✗ / ✗ (oud ✗ / ✓) |
| 16 u | 8 | 0 | 0 | 1,65 | 2,61 | 99 (laag 75, midden 22, hoog 92) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |

- Direct-fractie satelliet: 0,06 om 9 u, 0,69–0,70 van 10 t/m 12 u, 0,61 om 13 u, 0,38–0,44 van 14 t/m 16 u (0,26 om 8 u bij een zon onder 6°). Geen neerslag op Schiphol overdag, in HARMONIE en vrijwel in het ensemble (1 lid van 13 t/m 15 u, 3 om 16 u). Zicht: Schiphol ruim 30 km, HARMONIE 8–50 km; de mistregel deed niet mee. ECMWF (mediaan van de leden): bewolking 76–97 %, vooral midden (49–96 %), laag 2–24 %, hoog 15–49 %; mediaan-k 0,67 om 9 u, 0,60–0,61 van 10 t/m 12 u, 0,48–0,52 om 13 en 14 u, 0,61 om 15 u.
- **Satelliet tegen Schiphol:** van 10 t/m 12 u zag de satelliet een volle zon (k_sat 1,03, drie uren op rij) waar Schiphol 0,45–0,72 mat en 0, 3 en 3 tienden zon. De klasse dunne bewolking om 11 en 12 u hangt dus aan SQ 3, precies op de grens van de maat; om 10 u (SQ 0) blijft het bewolkt. Vanaf 13 u zijn de twee het eens (k_knmi 0,92 en 1,11, SQ 10).
- **Dagicoon:** waargenomen bewolkt (vijf uren dunne bewolking, vier bewolkt; score 0,72, en vijf dunne uren is minder dan twee keer vier bewolkte). HARMONIE bewolkt ✓, nieuw en oud (nieuw 5 bewolkt, 3 half bewolkt, 1 dunne bewolking; score 0,78). ECMWF bewolkt ✓, nieuw en oud (per lid nieuw 51 bewolkt; oud 44 bewolkt, 7 dunne bewolking).
- **Overeenstemming per uur:** HARMONIE nieuw 5 van 9, oud 4 van 9. ECMWF nieuw 3 van 9, oud 5 van 9. Geen regen- of mist-uren in de modellen.
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 4 van 9 uren verkeerd (11 t/m 14 u: het model brak het dek open, ongladgemaakt 81, 1, 70 en 2 %, glad 36–66 %, terwijl de waarnemer 8 achtsten hield), ECMWF 0 van 9.
- **Gevoeligheid:** één HARMONIE-uur met alleen hoge bewolking (11 u, hoog 66 %, k_model 0,99, werkelijk dunne bewolking): dunne bewolking bij elke VEIL_HIGH uit 30 / 40 / 50 en VEIL_SUN uit 0,55 / 0,60 / 0,65, goed; de oude regels gaven half bewolkt. Drie THIN_SUN-uren bij HARMONIE (9 u k_model 0,25 en 10 u 0,50, beide bewolkt en goed; 15 u 0,22 onder een laag dek van 72 % bij werkelijk dunne bewolking, fout): 2 van 3 voor elk paar uit {0,60–0,75} × {0,85–0,95}. ECMWF over de negen uren: ondergrens 0,60 5/9, 0,65 en 0,70 3/9, 0,75 4/9, bij elke bovengrens; VEIL_HIGH en VEIL_SUN maken niets uit (3/9 bij elke waarde), want het ensemble had een dek van middelbare bewolking, geen sluier. Het verschil zit om 12 en 15 u (mediaan-k 0,60 en 0,61: met ondergrens 0,60 net genoeg leden dunne bewolking, 13 en 20 van de 51, om de mediaan daar te leggen; met 0,70 nog 4 en 13).
- **Wat opviel:** een halve sluierdag: de hele dag 8 achtsten, tot 10 u dicht en donker, van 11 t/m 15 u scheen de zon er grotendeels doorheen (3,3 van de 5 uren zon, k_knmi 0,65–1,11), om 16 u weer dicht. De maat noemt de dag bewolkt en beide modellen ook. HARMONIE had de ochtend goed en de sluier één uur (11 u, door de sluierregel); daarna loste het zijn bewolking op tot flarden (half bewolkt, k_model 0,83–1,00) en om 15 u schoof het een laag dek binnen dat er niet was. Het ensemble hield de hele dag een dek van middelbare bewolking met mediaan-k rond 0,60, precies tussen de oude en de nieuwe ondergrens: daar won oud twee uren (12 en 15 u). Na 30 nov 12 u is dat het derde ECMWF-uur in twee dagen waar 0,60 goed is en 0,70 niet.

## 2026-12-02 (gecheckt op 2026-12-06)

Ingehaald samen met 3 december: het KNMI had beide dagen compleet (4 en 5 december nog leeg). Gerekend met de formules uit app.js, met de stand van nu: versie 37 plus de mistregel van versie 39 (grenzen ongewijzigd: THIN_SUN 0,70/0,90, VEIL_HIGH 40, VEIL_SUN 0,60, FOG_VIS 1000 m). ECMWF 51 leden. Lichte uren: 8 t/m 16 u lokaal.

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 8 u | 8 | 0 | spoor | 2,22 | 1,54 | 100 (laag 100, midden 31, hoog 100) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 9 u | 8 | 0 | 0 | 0,80 | 0,29 | 100 (laag 76, midden 37, hoog 100) | 0,38 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 10 u | 8 | 0 | 0 | 0,24 | 0,40 | 98 (laag 26, midden 52, hoog 98) | 0,48 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 11 u | 8 | 0 | 0 | 0,58 | 0,29 | 97 (laag 26, midden 32, hoog 97) | 0,83 | dunne bewolking | bewolkt | bewolkt | ✗ / ✓ |
| 12 u | 8 | 0 | 0 | 0,50 | 0,35 | 98 (laag 75, midden 21, hoog 98) | 0,31 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 13 u | 8 | 0 | 0 | 0,43 | 0,41 | 100 (laag 100, midden 26, hoog 100) | 0,20 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 14 u | 8 | 0 | 0 | 0,20 | 0,42 | 100 (laag 100, midden 17, hoog 100) | 0,05 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 15 u | 8 | 3 | 0 | 0,40 | 0,54 | 100 (laag 100, midden 13, hoog 100) | 0,06 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 16 u | 8 | 0 | spoor | 1,33 | 1,48 | 100 (laag 100, midden 40, hoog 100) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |

- Direct-fractie satelliet: 0,11 om 9 u, daarna 0,00–0,06 (0,20 en 0,12 om 8 en 16 u bij een zon onder 6°). Geen neerslag op Schiphol overdag (sporen om 8 en 16 u) en geen in HARMONIE; in het ensemble pas om 16 u (12 leden). Zicht: Schiphol 26–40 km, HARMONIE 7,5 km en meer; de mistregel deed niet mee. ECMWF (mediaan van de leden): 100 % de hele dag, laag 98–100 %, midden 44–78 %, hoog 95–100 %; mediaan-k 0,49 om 9 u, daarna 0,21–0,42.
- **Dagicoon:** waargenomen bewolkt (negen uren bewolkt, score 1,0). HARMONIE bewolkt ✓, nieuw en oud (acht uren bewolkt, één dunne bewolking). ECMWF bewolkt ✓, nieuw en oud (alle 51 leden bewolkt).
- **Overeenstemming per uur:** HARMONIE nieuw 8 van 9, oud 8 van 9. ECMWF nieuw 9 van 9, oud 9 van 9. Geen regen- of mist-uren in de modellen; geen uur waarin nieuw en oud verschillen.
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 0 van 9 uren verkeerd, ECMWF 0 van 9.
- **Gevoeligheid:** geen uur met alleen hoge bewolking (11 u kwam het dichtst in de buurt: laag 26 %, midden 32 %, net boven de 30 van de sluierregel, hoog 97 %). Zeven THIN_SUN-uren bij HARMONIE (9 t/m 15 u, k_model 0,38, 0,48, 0,83, 0,31, 0,20, 0,05 en 0,06, alle zeven werkelijk bewolkt): 6 van 7 voor elk paar uit {0,60–0,75} × {0,85–0,95}; het ene foute uur (11 u, 0,83) valt bij elk paar in de band van dunne bewolking. ECMWF 9 van 9 bij elke ondergrens en bij elke VEIL_HIGH en VEIL_SUN.
- **Wat opviel:** geen sluierdag: een dichte, donkere dag met 8 achtsten, één keer drie tienden zon (15 u) en k_knmi 0,29–0,54. Beide modellen hadden het dek goed. De enige fout is 11 u bij HARMONIE: het model liet daar één uur het lage dek los (ongladgemaakt laag 0 %, midden 1 %, hoog 93 %) en gaf 83 % van de zon, terwijl het op Schiphol het donkerste uur van de ochtend was (k_knmi 0,29). Dat is het springen van de straling onder een dik dek dat ook op 11 en 15 november opviel; geen grens uit de reeks redt het. De dag zegt niets over het verschil tussen versie 36 en 37.

## 2026-12-03 (gecheckt op 2026-12-06)

Laatste dag met complete KNMI-uurgegevens (4 en 5 december nog leeg). Gerekend als hierboven. ECMWF 51 leden. Lichte uren: 9 t/m 16 u lokaal (acht uren: om 8.30 u stond de zon nog net onder de horizon).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 8 | 0 | 0,3 | 0,26 | 0,17 | 100 (laag 100, midden 100, hoog 94) | 0,09 | regen (0,2 mm) | regen (28) | bewolkt | – / – |
| 10 u | 8 | 0 | 0,1 | 0,06 | 0,13 | 100 (laag 100, midden 100, hoog 86) | 0,02 | regen (0,5 mm) | bewolkt | bewolkt | – / ✓ |
| 11 u | 8 | 0 | 0,3 | 0,16 | 0,14 | 100 (laag 100, midden 76, hoog 46) | 0,09 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 12 u | 8 | 0 | 0,1 | 0,07 | 0,14 | 100 (laag 100, midden 52, hoog 11) | 0,18 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 13 u | 8 | 0 | 0,1 | 0,16 | 0,12 | 100 (laag 100, midden 76, hoog 0) | 0,02 | regen (0,3 mm) | bewolkt | bewolkt | – / ✓ |
| 14 u | 8 | 0 | 0,1 | 0,10 | 0,12 | 100 (laag 100, midden 75, hoog 0) | 0,08 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 15 u | 8 | 0 | 0 | 0,28 | 0,17 | 100 (laag 100, midden 39, hoog 0) | 0,23 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 16 u | 8 | 0 | 0 | 1,36 | 1,65 | 100 (laag 100, midden 30, hoog 0) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |

- Direct-fractie satelliet: 0,00–0,01 van 9 t/m 14 u, 0,07 om 15 u (0,13 om 16 u bij een zon onder 6°). Geen minuut zon op Schiphol. Schiphol mat 1,0 mm motregen over zes uren (9 t/m 14 u, 0,1–0,3 mm per uur); HARMONIE gaf 1,0 mm in drie uren (9, 10 en 13 u). In het ensemble 28 leden regen om 9 u, 15 van 10 t/m 12 u, 12 van 13 t/m 15 u, 3 om 16 u. Zicht: Schiphol 1,2–5 km (1,2–1,4 km om 10, 13 en 14 u), HARMONIE 6,4 km en meer; de mistregel deed niet mee. ECMWF (mediaan van de leden): 100 % de hele dag, laag 100 %, midden 50–96 %, hoog 4–29 %; mediaan-k 0,19–0,30.
- **Dagicoon:** waargenomen bewolkt (acht uren bewolkt, score 1,0). HARMONIE bewolkt ✓, nieuw en oud (vijf uren bewolkt, drie regen: minder dan de helft). ECMWF bewolkt ✓, nieuw en oud (per lid 32 bewolkt en 19 regen, nieuw en oud gelijk).
- **Overeenstemming per uur:** HARMONIE nieuw 5 van 5, oud 5 van 5 (drie regenuren niet geteld; alle drie waren op Schiphol nat). ECMWF nieuw 7 van 7, oud 7 van 7 (één regenuur niet geteld). Geen uur waarin nieuw en oud verschillen.
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 0 van 8 uren verkeerd, ECMWF 0 van 8.
- **Gevoeligheid:** geen uur met alleen hoge bewolking (laag steeds 100 %), dus de sluierregel deed niet mee. Vier THIN_SUN-uren bij HARMONIE (11, 12, 14 en 15 u, k_model 0,09, 0,18, 0,08 en 0,23, alle vier bewolkt): 4 van 4 voor elk paar uit {0,60–0,75} × {0,85–0,95}. ECMWF 7 van 7 bij elke ondergrens en bij elke VEIL_HIGH en VEIL_SUN.
- **Wat opviel:** geen sluierdag: een grijze motregendag met 8 achtsten, geen zon en hooguit een zesde van de straling van een heldere hemel. Beide modellen hadden hem dicht, donker en licht nat, en het dagicoon bleef terecht bewolkt (1,0 mm; regen in drie van de acht uren bij HARMONIE en bij 19 van de 51 leden). Nieuw en oud geven op alle uren en dagen hetzelfde.

## 2026-12-04 (gecheckt op 2026-12-07)

Laatste dag met complete KNMI-uurgegevens (5 en 6 december nog leeg). Gerekend met de formules uit app.js, met de stand van nu (versie 59: grenzen ongewijzigd, THIN_SUN 0,70/0,90, VEIL_HIGH 40, VEIL_SUN 0,60, FOG_VIS 1000 m; de sneeuwregel van versie 59 deed niet mee, geen neerslag). ECMWF 51 leden. Lichte uren: 9 t/m 16 u lokaal (acht uren).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 8 | 0 | 0 | 0,82 | 0,14 | 63 (laag 63; ongladgemaakt 35) | – (zon < 6°) | half bewolkt | bewolkt | bewolkt | ✗ / ✓ |
| 10 u | 8 | 0 | 0 | 0,23 | 0,18 | 49 (laag 49; ongladgemaakt 80) | 0,55 | half bewolkt | bewolkt | bewolkt | ✗ / ✓ |
| 11 u | 8 | 0 | 0 | 0,15 | 0,16 | 46 (laag 46; ongladgemaakt 2) | 0,97 | half bewolkt | bewolkt | bewolkt | ✗ / ✓ |
| 12 u | 8 | 0 | spoor | 0,23 | 0,23 | 75 (laag 75) | 0,89 | dunne bewolking (oud: half bewolkt) | bewolkt | bewolkt | ✗ / ✓ |
| 13 u | 8 | 0 | 0 | 0,25 | 0,27 | 100 (laag 100) | 0,49 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 14 u | 8 | 0 | 0 | 0,09 | 0,20 | 100 (laag 100) | 0,83 | dunne bewolking | bewolkt | bewolkt | ✗ / ✓ |
| 15 u | 8 | 0 | 0 | 0,31 | 0,17 | 100 (laag 100) | 0,36 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 16 u | 8 | 0 | 0 | 1,51 | 1,82 | 100 (laag 100) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |

- Midden- en hoge bewolking in HARMONIE de hele dag 0 %: alles in de tabel is lage bewolking. Direct-fractie satelliet 0,00–0,01 van 10 t/m 15 u (0,15 en 0,13 om 9 en 16 u bij een zon onder 6°). Geen minuut zon op Schiphol, geen neerslag van betekenis (een spoor om 12 u), geen in HARMONIE en bij geen enkel lid van het ensemble. Zicht: Schiphol 6–35 km, HARMONIE 8 km en meer; de mistregel deed niet mee. ECMWF (mediaan van de leden): 100 % de hele dag, laag 100 %, midden en hoog ≤ 11 %; mediaan-k 0,32–0,54.
- **Dagicoon:** waargenomen bewolkt (acht uren bewolkt, score 1,0). HARMONIE bewolkt ✓, nieuw en oud (nieuw drie bewolkt, drie half bewolkt, twee dunne bewolking, score 0,69; oud drie bewolkt, vier half bewolkt, één dunne bewolking, score 0,72). ECMWF bewolkt ✓, nieuw en oud (alle 51 leden bewolkt).
- **Overeenstemming per uur:** HARMONIE nieuw 3 van 8, oud 3 van 8. ECMWF nieuw 8 van 8, oud 8 van 8. Geen regen- of mist-uren in de modellen. Eén uur waarin nieuw en oud verschillen (12 u, k_model 0,89: nieuw dunne bewolking, oud half bewolkt, werkelijk bewolkt; voor allebei fout).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 3 van 8 uren verkeerd (9, 10 en 11 u: 63, 49 en 46 % bij 8 achtsten), ECMWF 0 van 8.
- **Gevoeligheid:** geen uur met alleen hoge bewolking (hoog steeds 0 %), dus de sluierregel deed niet mee. Vier THIN_SUN-uren bij HARMONIE (12 t/m 15 u, k_model 0,89, 0,49, 0,83 en 0,36, alle vier bewolkt): 2 van 4 voor elk paar uit {0,60–0,75} × {0,85–0,95}; 12 u en 14 u zijn bij elk paar fout (half bewolkt of dunne bewolking). ECMWF 8 van 8 bij elke ondergrens en bij elke VEIL_HIGH en VEIL_SUN.
- **Wat opviel:** geen sluierdag: een dichte, donkere stratusdag (8 achtsten, geen zon, k_knmi 0,14–0,27). Het ensemble had hem helemaal goed; HARMONIE niet. Dat liet het lage dek 's ochtends steeds openbreken en weer dichtgaan (ongladgemaakt 35, 80, 2 en 99 % van 9 t/m 12 u) en gaf daarbij 0,89–0,97 van de zon, en om 14 u nog eens 0,83 onder 99 % laag. Dat is het springen van de straling onder een dik dek uit 11 nov en 2 dec, nu in drie uren op één dag. Geen grens van de icoonregel lost dat op; het dagicoon bleef door de drie dichte middaguren wel goed. Nieuw en oud verschillen op één uur, en dat is voor beide fout.

## 2026-12-05 (gecheckt op 2026-12-08)

Laatste dag met complete KNMI-uurgegevens (6 en 7 december nog leeg). Gerekend met de formules uit app.js, met de stand van nu (versie 60: grenzen ongewijzigd, THIN_SUN 0,70/0,90, VEIL_HIGH 40, VEIL_SUN 0,60, FOG_VIS 1000 m; mist- en sneeuwregel deden niet mee). ECMWF 51 leden. Lichte uren: 9 t/m 15 u lokaal (zeven uren; om 16 u staat de zon midden in het uur net onder −0,833°, −0,90°).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 8 | 0 | spoor | 0,39 | 0,14 | 49 (laag 49; ongladgemaakt 47) | – (zon < 6°) | half bewolkt | bewolkt | bewolkt | ✗ / ✓ |
| 10 u | 8 | 0 | spoor | 0,07 | 0,17 | 16 (laag 16; ongladgemaakt 0) | 1,01 | zonnig | bewolkt | bewolkt | ✗ / ✓ |
| 11 u | 8 | 0 | spoor | 0,09 | 0,15 | 8 (laag 8; ongladgemaakt 16) | 0,73 | zonnig | bewolkt | bewolkt | ✗ / ✓ |
| 12 u | 8 | 0 | spoor | 0,12 | 0,16 | 4 (ongladgemaakt 0) | 1,01 | zonnig | bewolkt | bewolkt | ✗ / ✓ |
| 13 u | 8 | 0 | spoor | 0,08 | 0,14 | 25 (laag 25; ongladgemaakt 0) | 1,00 | zonnig | bewolkt | bewolkt | ✗ / ✓ |
| 14 u | 8 | 0 | spoor | 0,05 | 0,11 | 59 (laag 57; ongladgemaakt 100) | 0,46 | half bewolkt | bewolkt | bewolkt | ✗ / ✓ |
| 15 u | 8 | 0 | 0 | 0,25 | 0,13 | 67 (laag 64; ongladgemaakt 34) | – (zon < 6°) | half bewolkt | bewolkt | bewolkt | ✗ / ✓ |

- Midden- en hoge bewolking in HARMONIE de hele dag 0–4 %: alles is lage bewolking. Direct-fractie satelliet 0,00–0,01 in alle zeven uren. Geen minuut zon op Schiphol, de hele dag (ook 's nachts) 8 achtsten, motregensporen onder de 0,05 mm; geen neerslag in HARMONIE en bij geen enkel lid van het ensemble. Zicht: Schiphol 4,4–26 km, HARMONIE 7,9 km en meer; de mistregel deed niet mee. ECMWF (mediaan van de leden): 100 % de hele dag, laag 100 %, midden 0 %, hoog ≤ 5 %; mediaan-k 0,29–0,41 (per lid 0,12–0,72; 9 van de 255 lid-uren met een k haalden 0,60, 2 haalden 0,70).
- **Dagicoon:** waargenomen bewolkt (zeven uren bewolkt, score 1,0). HARMONIE zonnig ✗, nieuw en oud (vier uren zonnig, drie half bewolkt, score 0,21). ECMWF bewolkt ✓, nieuw en oud (alle 51 leden bewolkt).
- **Overeenstemming per uur:** HARMONIE nieuw 0 van 7, oud 0 van 7. ECMWF nieuw 7 van 7, oud 7 van 7. Geen regen- of mist-uren in de modellen. Geen enkel uur of dagicoon waarin nieuw en oud verschillen.
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 7 van 7 uren verkeerd (4–67 % bij 8 achtsten), ECMWF 0 van 7.
- **Gevoeligheid:** geen uur met alleen hoge bewolking (hoog ≤ 4 % bij HARMONIE, ≤ 5 % bij het ensemble), dus de sluierregel deed niet mee bij elke VEIL_HIGH uit 30 / 40 / 50 en VEIL_SUN uit 0,55 / 0,60 / 0,65. Geen THIN_SUN-uur bij HARMONIE (de gladgemaakte bewolking bleef onder 70 %). ECMWF 7 van 7 bij elk paar uit {0,60–0,75} × {0,85–0,95}: de mediaan-k bleef onder 0,42.
- **Wat opviel:** geen sluierdag: de tweede dichte, donkere stratusdag op rij (8 achtsten, geen zon, k_knmi 0,11–0,17). Het ensemble had hem weer helemaal goed; HARMONIE liet het dek nu de hele dag openbreken (ongladgemaakt 0–16 % van 10 t/m 13 u, met een volle heldere-hemelzon, k_model 0,73–1,01) en gaf een zonnig dagicoon onder een gesloten grijze lucht. Dat is het spookgat in het lage dek van 3 en 8 november en 4 december, nu over de hele dag. De icoonregels doen hier niets: elk uur gaat al bij de bewolkingsgrens van 30/70 fout, en nieuw en oud geven hetzelfde.

## 2026-12-06 (gecheckt op 2026-12-09)

Laatste dag met complete KNMI-uurgegevens (7 en 8 december nog leeg). Gerekend met de formules uit app.js, met de stand van nu (grenzen ongewijzigd: THIN_SUN 0,70/0,90, VEIL_HIGH 40, VEIL_SUN 0,60, FOG_VIS 1000 m; mist- en sneeuwregel deden niet mee). ECMWF 51 leden. Lichte uren: 9 t/m 15 u lokaal (zeven uren; om 16 u staat de zon midden in het uur op −0,95°).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 8 | 0 | 0 | 0,57 | 0,45 | 100 (laag 100, hoog 100) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 10 u | 8 | 0 | 0 | 0,15 | 0,30 | 100 (laag 100, hoog 94) | 0,09 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 11 u | 8 | 0 | spoor | 0,37 | 0,29 | 100 (laag 100, hoog 64) | 0,04 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 12 u | 8 | 0 | spoor | 0,37 | 0,31 | 100 (laag 100, hoog 23) | 0,24 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 13 u | 8 | 0 | 0 | 0,28 | 0,24 | 100 (laag 100) | 0,21 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 14 u | 8 | 0 | 0 | 0,25 | 0,26 | 96 (laag 95) | 0,10 | regen (0,1 mm) | bewolkt | bewolkt | – / ✓ |
| 15 u | 8 | 0 | 0 | 0,44 | 0,27 | 92 (laag 90; ongladgemaakt 83) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |

- Midden-bewolking in HARMONIE de hele dag 0 %, laag 90–100 %; de hoge bewolking zakte van 100 naar 0–10 %, maar onder een vol laag dek doet die niet mee. Direct-fractie satelliet 0,00–0,02. Geen minuut zon op Schiphol en de hele dag (ook 's nachts) 8 achtsten, om 11 en 12 u een spoor motregen. HARMONIE gaf om 14 u precies 0,1 mm (regen), Schiphol mat niets; bij geen enkel lid van het ensemble neerslag. Zicht: Schiphol 5–16 km (VV 50–65), HARMONIE 9,6 km en meer; de mistregel deed niet mee. ECMWF (mediaan van de leden): 97–100 %, laag 96–100 %, midden 2–3 %, hoog 3–53 %; mediaan-k 0,26–0,36 (per lid 0,14–0,59: geen lid-uur haalde 0,60).
- **Dagicoon:** waargenomen bewolkt (zeven uren bewolkt, score 1,0). HARMONIE bewolkt ✓, nieuw en oud (zes uren bewolkt, één regen). ECMWF bewolkt ✓, nieuw en oud (alle 51 leden bewolkt).
- **Overeenstemming per uur:** HARMONIE nieuw 6 van 6, oud 6 van 6 (het regenuur van 14 u niet geteld). ECMWF nieuw 7 van 7, oud 7 van 7. Geen enkel uur of dagicoon waarin nieuw en oud verschillen.
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 0 van 7 uren verkeerd, ECMWF 0 van 7.
- **Gevoeligheid:** geen uur met alleen hoge bewolking (laag ≥ 90 % in elk uur, bij beide modellen), dus de sluierregel deed niet mee bij elke VEIL_HIGH uit 30 / 40 / 50 en VEIL_SUN uit 0,55 / 0,60 / 0,65. Vier THIN_SUN-uren bij HARMONIE (10 t/m 13 u, k_model 0,04–0,24), alle vier bewolkt en goed bij elk paar uit {0,60–0,75} × {0,85–0,95}. ECMWF 7 van 7 bij elk paar: geen lid kwam aan 0,60.
- **Wat opviel:** geen sluierdag: de derde dichte, donkere stratusdag op rij (8 achtsten, geen zon, k_knmi 0,24–0,45). Dit keer had HARMONIE het dek wel de hele dag dicht, anders dan op 4 en 5 december; het enige verlies is een regenuur op de rand (0,1 mm) waar alleen een spoor of niets viel. De icoonregels van versie 37 en 36 geven op deze dag overal hetzelfde.

## 2026-12-07 (gecheckt op 2026-12-10)

Laatste dag met complete KNMI-uurgegevens (8 en 9 december nog leeg). Gerekend met de formules uit app.js, met de stand van nu (grenzen ongewijzigd: THIN_SUN 0,70/0,90, VEIL_HIGH 40, VEIL_SUN 0,60, FOG_VIS 1000 m; mist- en sneeuwregel deden niet mee). ECMWF 51 leden. Lichte uren: 9 t/m 15 u lokaal (zeven uren; om 16 u staat de zon midden in het uur op −0,98°).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 8 | 0 | 0 | 0,60 | 0,31 | 100 (laag 96, hoog 89) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 10 u | 8 | 0 | 0 | 0,24 | 0,27 | 100 (laag 93, hoog 91) | 0,47 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 11 u | 8 | 0 | spoor | 0,10 | 0,24 | 100 (laag 96, hoog 76) | 0,29 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 12 u | 8 | 0 | spoor | 0,22 | 0,28 | 91 (laag 79, hoog 55) | 0,41 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 13 u | 8 | 0 | 0 | 0,11 | 0,19 | 82 (laag 34, hoog 64; ongladgemaakt 64) | 0,61 | bewolkt (oud: dunne bewolking) | bewolkt | bewolkt | ✓ (oud ✗) / ✓ |
| 14 u | 8 | 0 | spoor | 0,06 | 0,11 | 90 (laag 10, hoog 89) | 0,45 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 15 u | 8 | 0 | spoor | 0,29 | 0,09 | 99 (laag 33, hoog 99) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |

- Midden-bewolking in HARMONIE de hele dag 0 %. Het lage dek brak in het model na het middaguur open (laag 96 → 10 %), maar er lag 55–99 % hoge bewolking boven. Direct-fractie satelliet 0,00–0,01, alleen om 9 u 0,13 (k_sat daar precies 0,60, maar geen minuut zon, dus bewolkt). Geen minuut zon op Schiphol en de hele dag (ook 's nachts) 8 achtsten, om 11, 12, 14 en 15 u een spoor motregen. Geen neerslag in HARMONIE; bij 2 van de 51 leden van het ensemble 0,1 mm of meer. Zicht: Schiphol 4,6–20 km (VV 46–70), HARMONIE 4,4 km en meer; de mistregel deed niet mee. ECMWF (mediaan van de leden): 100 % de hele dag, laag 100 %, midden 2–11 %, hoog 50–95 %; mediaan-k 0,25–0,33 (per lid 0,09–0,70; 4 van de 255 lid-uren met een k haalden 0,60, geen 0,70).
- **Dagicoon:** waargenomen bewolkt (zeven uren bewolkt, score 1,0). HARMONIE bewolkt ✓, nieuw en oud (nieuw zeven uren bewolkt; oud zes bewolkt en één dunne bewolking). ECMWF bewolkt ✓, nieuw en oud (alle 51 leden bewolkt).
- **Overeenstemming per uur:** HARMONIE nieuw 7 van 7, oud 6 van 7. ECMWF nieuw 7 van 7, oud 7 van 7. Geen regen- of mist-uren in de modellen. Eén uur waarin nieuw en oud verschillen: HARMONIE 13 u (k_model 0,61 onder 82 % bewolking: nieuw bewolkt ✓, oud dunne bewolking ✗ met de ondergrens 0,60).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 0 van 7 uren verkeerd, ECMWF 0 van 7.
- **Gevoeligheid:** één uur met alleen hoge bewolking bij HARMONIE: 14 u (laag 10 %, midden 0 %, hoog 89 %, k_model 0,45, werkelijk bewolkt). De zon-eis hield de sluierregel daar tegen: bewolkt en goed bij elke VEIL_HIGH uit 30 / 40 / 50 en VEIL_SUN uit 0,55 / 0,60 / 0,65 (7 van 7 bij elk van de negen, ook voor het ensemble). Vijf THIN_SUN-uren bij HARMONIE (10 t/m 14 u, k_model 0,47, 0,29, 0,41, 0,61 en 0,45), alle vijf werkelijk bewolkt: ondergrens 0,60 heeft er 4 van 5 goed, 0,65, 0,70 en 0,75 alle 5; de bovengrens uit 0,85 / 0,90 / 0,95 maakt niets uit. ECMWF 7 van 7 bij elk paar.
- **Wat opviel:** geen sluierdag: de vierde dichte, donkere stratusdag op rij (8 achtsten, geen zon, k_knmi 0,09–0,31). Beide modellen hadden alle zeven uren en het dagicoon goed. Het uur van 13 u is het eerste sinds 19 november waarop de ondergrens 0,70 een HARMONIE-uur wint van 0,60 (k_model 0,61 onder een echt dicht dek); de twee uren die 0,60 eerder won (26 en 27 november, 0,61 en 0,63) lagen onder een dek dat er niet was. Het uur van 14 u laat zien waar VEIL_SUN voor dient: alleen hoge bewolking in het model, maar te weinig zon voor een sluier.

## 2026-12-08 (gecheckt op 2026-12-11)

Laatste dag met complete KNMI-uurgegevens (9 en 10 december nog leeg). Gerekend met de formules uit app.js, met de stand van nu (grenzen ongewijzigd: THIN_SUN 0,70/0,90, VEIL_HIGH 40, VEIL_SUN 0,60, FOG_VIS 1000 m; mist- en sneeuwregel deden niet mee). ECMWF 51 leden. Lichte uren: 9 t/m 15 u lokaal (zeven uren; om 16 u staat de zon midden in het uur op −1,02°).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 8 | 0 | 0 | 0,49 | 0,49 | 100 (laag 53, midden 100, hoog 100) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 10 u | 8 | 0 | 0 | 0,18 | 0,31 | 100 (laag 76, midden 100, hoog 100) | 0,16 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 11 u | 8 | 0 | 0 | 0,21 | 0,23 | 100 (laag 77, midden 89, hoog 100) | 0,07 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 12 u | 8 | 0 | spoor | 0,14 | 0,16 | 100 (laag 53, midden 63, hoog 100) | 0,47 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 13 u | 8 | 0 | 0 | 0,21 | 0,20 | 100 (laag 77, midden 38, hoog 100) | 0,55 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 14 u | 8 | 0 | 0 | 0,24 | 0,15 | 100 (laag 100, midden 23, hoog 84) | 0,15 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 15 u | 8 | 0 | 0 | 0,21 | 0,23 | 100 (laag 100, midden 17, hoog 49) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |

- HARMONIE had de hele dag 100 % bewolking in drie lagen: laag 53–100 %, midden van 100 naar 17 %, hoog van 100 naar 49 %. Direct-fractie satelliet 0,00–0,08. Geen minuut zon op Schiphol en de hele dag 8 achtsten, om 12 u een spoor motregen. Geen neerslag in HARMONIE; bij 2 tot 4 van de 51 leden van het ensemble 0,1 mm of meer in de uren van 9 t/m 12 u. Zicht: Schiphol 1,1–3,0 km (VV 11–30, nevel), HARMONIE 3,7–7,3 km; de mistregel deed niet mee. ECMWF (mediaan van de leden): 100 % de hele dag, laag 98–99 %, midden 27–96 %, hoog 30–100 %; mediaan-k 0,27–0,30 (per lid 0,13–0,57: geen lid-uur haalde 0,60).
- **Dagicoon:** waargenomen bewolkt (zeven uren bewolkt, score 1,0). HARMONIE bewolkt ✓, nieuw en oud (zeven uren bewolkt). ECMWF bewolkt ✓, nieuw en oud (alle 51 leden bewolkt).
- **Overeenstemming per uur:** HARMONIE nieuw 7 van 7, oud 7 van 7. ECMWF nieuw 7 van 7, oud 7 van 7. Geen regen- of mist-uren in de modellen. Geen enkel uur of dagicoon waarin nieuw en oud verschillen.
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 0 van 7 uren verkeerd, ECMWF 0 van 7.
- **Gevoeligheid:** geen uur met alleen hoge bewolking (laag ≥ 53 % in elk uur bij HARMONIE, ≥ 98 % bij het ensemble), dus de sluierregel deed niet mee bij elke VEIL_HIGH uit 30 / 40 / 50 en VEIL_SUN uit 0,55 / 0,60 / 0,65. Vijf THIN_SUN-uren bij HARMONIE (10 t/m 14 u, k_model 0,16, 0,07, 0,47, 0,55 en 0,15), alle vijf bewolkt en goed bij elk paar uit {0,60–0,75} × {0,85–0,95}. ECMWF 7 van 7 bij elk paar.
- **Wat opviel:** geen sluierdag: de vijfde dichte, donkere dag op rij (8 achtsten, geen zon, k_knmi 0,15–0,49), nu met nevel. Beide modellen hadden alle zeven uren en het dagicoon goed. De straling van HARMONIE sprong onder het dek weer (0,07 om 11 u, 0,55 om 13 u, bij een waargenomen 0,14–0,24), maar bleef onder elke ondergrens. De icoonregels van versie 37 en 36 geven op deze dag overal hetzelfde.

## 2026-12-09 (gecheckt op 2026-12-12)

Ingehaald samen met 10 december (allebei compleet bij het KNMI op 12 december, 11 december nog leeg; het ensemble had 9 december nog, over een paar dagen niet meer). Gerekend met de formules uit app.js, met de stand van nu (grenzen ongewijzigd: THIN_SUN 0,70/0,90, VEIL_HIGH 40, VEIL_SUN 0,60, FOG_VIS 1000 m; mist- en sneeuwregel deden niet mee). ECMWF 51 leden. Lichte uren: 9 t/m 15 u lokaal (zeven uren; om 16 u staat de zon midden in het uur op −1,05°).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 8 | 0 | 0,3 | 0,47 | 0,28 | 100 (laag 100, midden 100) | – (zon < 6°) | regen (0,1 mm) | regen | bewolkt | – / – |
| 10 u | 8 | 0 | 0,5 | 0,07 | 0,14 | 100 (laag 100, midden 75) | 0,25 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 11 u | 8 | 0 | spoor | 0,26 | 0,36 | 99 (laag 99, midden 25) | 0,22 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 12 u | 8 | 0 | spoor | 0,45 | 0,40 | 98 (laag 98; ongladgemaakt 95) | 0,76 | dunne bewolking | bewolkt | bewolkt | ✗ / ✓ |
| 13 u | 7 | 5 | 0 | 0,47 | 0,66 | 74 (laag 74; ongladgemaakt 100) | 0,19 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 14 u | 8 | 8 | 0 | 0,35 | 0,79 | 26 (laag 26; ongladgemaakt 0) | 1,01 | zonnig | half bewolkt | bewolkt | ✗ / ✗ |
| 15 u | 7 | 2 | 0 | 0,69 | 0,42 | 3 (ongladgemaakt 5) | – (zon < 6°) | zonnig | half bewolkt | bewolkt | ✗ / ✗ |

- Hoge bewolking in HARMONIE de hele dag 0 %; een laag dek met 's ochtends middelbare bewolking erboven, dat in het model om 13 u UTC in één uur verdween (100 → 0 %). Direct-fractie satelliet 0,00–0,15. Op Schiphol bleef het 7–8 achtsten, maar na het middaguur scheen de zon toch: 30 minuten om 13 u en 48 minuten om 14 u (k_knmi 0,66 en 0,79), terwijl de satelliet daar 0,47 en 0,35 gaf. 's Ochtends 0,8 mm regen (9 en 10 u). HARMONIE gaf om 9 u precies 0,1 mm, daarna droog; in het ensemble 35 van de 51 leden om 9 u en 20–25 daarna. Zicht: Schiphol 12–40 km (VV 62–82), HARMONIE 4,3 km en meer; de mistregel deed niet mee. ECMWF (mediaan van de leden): bewolking van 96 naar 46 %, laag 87 → 31 %, midden 29–47 %, hoog 0–2 %; mediaan-k 0,55–0,59 (per lid 0,29–0,84; 98 van de 255 lid-uren met een k haalden 0,60, 30 haalden 0,70).
- **Dagicoon:** waargenomen bewolkt (zeven uren bewolkt, score 1,0). HARMONIE bewolkt ✓, nieuw en oud (drie bewolkt, één dunne bewolking, twee zonnig, één regen; nieuw score 0,64: maar één uur half of dun, dus bewolkt; oud score 0,68 met één dun uur tegen vier bewolkte en regenuren, ook bewolkt). ECMWF regen ✗, nieuw en oud (28 van de 51 leden regen, 15 bewolkt en 8 half bewolkt; oud 28 regen, 12 bewolkt, 9 half bewolkt, 2 dunne bewolking), bij regen in twee van de zeven lichte uren.
- **Overeenstemming per uur:** HARMONIE nieuw 3 van 6, oud 3 van 6 (het regenuur van 9 u niet geteld). ECMWF nieuw 4 van 6, oud 4 van 6 (9 u regen niet geteld). Geen enkel uur of dagicoon waarin nieuw en oud verschillen.
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 2 van 7 uren verkeerd (14 en 15 u), ECMWF 4 van 7 (12 t/m 15 u, mediaan 46–63 %).
- **Gevoeligheid:** geen uur met alleen hoge bewolking (hoog ≤ 2 % bij beide modellen), dus de sluierregel deed niet mee bij elke VEIL_HIGH uit 30 / 40 / 50 en VEIL_SUN uit 0,55 / 0,60 / 0,65. Vier THIN_SUN-uren bij HARMONIE (10 t/m 13 u, k_model 0,25, 0,22, 0,76 en 0,19), alle vier werkelijk bewolkt: 3 van 4 goed bij elk paar uit {0,60–0,75} × {0,85–0,95}; 12 u (0,76 onder een dicht laag dek, k_sat 0,45) is bij elk paar dunne bewolking. ECMWF 4 van 6 bij elk paar: de mediaan-k bleef net onder 0,60, dus 0,60 en 0,70 gaven hetzelfde.
- **Wat opviel:** geen sluierdag (geen hoge bewolking; de zon scheen na de middag door gaten in een laag dek). HARMONIE liet het lage dek om 14 u lokaal oplossen, terwijl het op Schiphol dicht bleef, met wel zon erdoorheen; de maat noemt 14 u bewolkt omdat de satelliet bij deze lage zon (10,7°) maar 0,35 gaf, terwijl Schiphol 0,79 mat en 48 minuten zon. Met k_knmi in de maat was 14 u dunne bewolking geweest. Weer een sprong in de straling van HARMONIE onder het dek (12 u 0,76 tussen 0,22 en 0,19). De icoonregels van versie 37 en 36 geven op deze dag overal hetzelfde.

## 2026-12-10 (gecheckt op 2026-12-12)

Laatste dag met complete KNMI-uurgegevens (11 december nog leeg). Gerekend als hierboven. ECMWF 51 leden. Lichte uren: 9 t/m 15 u lokaal (zeven uren; om 16 u staat de zon midden in het uur op −1,07°).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 8 | 0 | 0,3 | 0,50 | 0,18 | 100 (laag 100, midden 100, hoog 43) | – (zon < 6°) | regen (1,8 mm) | regen | bewolkt | – / – |
| 10 u | 8 | 0 | 2,3 | 0,14 | 0,16 | 100 (laag 100, midden 80) | 0,02 | regen (1,4 mm) | regen | bewolkt | – / – |
| 11 u | 8 | 0 | 0,3 | 0,29 | 0,17 | 86 (laag 78, midden 43) | 0,23 | bewolkt | regen | bewolkt | ✓ / – |
| 12 u | 8 | 0 | spoor | 0,34 | 0,15 | 53 (laag 38; ongladgemaakt 43) | 0,75 | regen (0,1 mm) | regen | bewolkt | – / – |
| 13 u | 8 | 0 | spoor | 0,29 | 0,29 | 49 (laag 42; ongladgemaakt 27) | 0,43 | regen (0,3 mm) | regen | bewolkt | – / – |
| 14 u | 8 | 0 | 0,1 | 0,21 | 0,28 | 57 (laag 57; ongladgemaakt 100) | 0,22 | half bewolkt | regen | bewolkt | ✗ / – |
| 15 u | 8 | 0 | 0,5 | 0,31 | 0,33 | 26 (laag 26; ongladgemaakt 1) | – (zon < 6°) | zonnig | regen | bewolkt | ✗ / – |

- Een natte, donkere dag: 8 achtsten de hele dag, geen minuut zon, 3,5 mm regen overdag, in vijf van de zeven lichte uren 0,1 mm of meer (en in de andere twee een spoor). Direct-fractie satelliet 0,00–0,04. HARMONIE had de regen 's ochtends goed (3,2 mm om 9 en 10 u, gemeten 2,6), maar liet het dek daarna in losse uren openbreken (ongladgemaakt 43, 27, 100, 1 %) en was vanaf 14 u droog, terwijl er toen nog 0,6 mm viel. Het ensemble gaf in elk uur regen (40–51 van de 51 leden). Zicht: Schiphol 3,3–40 km (VV 33–83), HARMONIE 3,6 km en meer; de mistregel deed niet mee. ECMWF (mediaan van de leden): 65–100 %, laag 42–100 %, midden 43–97 %, hoog 5–75 %; mediaan-k 0,24–0,60 (per lid 0,07–0,81).
- **Dagicoon:** waargenomen bewolkt (zeven uren bewolkt; de maat toetst geen neerslag). HARMONIE regen ✗, nieuw en oud (vier van de zeven uren regen). ECMWF regen ✗, nieuw en oud (50 van de 51 leden regen, één bewolkt). Met de eigen regel van de app (regen in minstens de helft van de uren) was de dag zelf ook regen geweest: vijf van de zeven uren had 0,1 mm of meer. Beide fouten zijn dus fouten van de maat, niet van de modellen.
- **Overeenstemming per uur:** HARMONIE nieuw 1 van 3, oud 1 van 3 (vier regenuren niet geteld). ECMWF 0 van 0 (alle zeven uren regen). Geen enkel uur of dagicoon waarin nieuw en oud verschillen.
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 4 van 7 uren verkeerd (12 t/m 15 u), ECMWF 1 van 7 (15 u, mediaan 65 %).
- **Gevoeligheid:** geen uur met alleen hoge bewolking, dus de sluierregel deed niet mee bij elke VEIL_HIGH uit 30 / 40 / 50 en VEIL_SUN uit 0,55 / 0,60 / 0,65. Eén THIN_SUN-uur bij HARMONIE (11 u, k_model 0,23, bewolkt, goed bij elk paar). Bij ECMWF geen getoetst uur.
- **Wat opviel:** geen sluierdag. De eerste dag sinds 29 november waarop de maat (die neerslag niet toetst) een regendag bewolkt noemt; beide modellen hadden de regen, HARMONIE alleen te kort. De fouten van HARMONIE in de middag (14 en 15 u) zijn een spookopening in het dek, weer buiten de icoonregels. De icoonregels van versie 37 en 36 geven op deze dag overal hetzelfde.

## 2026-12-11 (gecheckt op 2026-12-13)

Laatste dag met complete KNMI-uurgegevens (12 december nog leeg). Gerekend als hierboven, met de formules van app.js (de regels zijn sinds versie 37 niet veranderd). ECMWF 51 leden. Lichte uren: 9 t/m 15 u lokaal (zeven uren; om 8 u staat de zon midden in het uur op −2,09°, om 16 u op −1,09°).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 7 | 5 | spoor | 1,08 | 1,16 | 26 (laag 26; ongladgemaakt 0) | – (zon < 6°) | zonnig | regen | dunne bewolking | ✗ / – |
| 10 u | 7 | 5 | spoor | 0,62 | 0,76 | 2 | 1,03 | zonnig | regen | dunne bewolking | ✗ / – |
| 11 u | 5 | 0 | 0,8 | 0,51 | 0,37 | 14 | 0,40 | regen (0,3 mm) | regen | half bewolkt | – / – |
| 12 u | 2 | 7 | 0 | 0,91 | 0,73 | 26 (ongladgemaakt 52) | 0,54 | regen (0,4 mm) | regen | zonnig | – / – |
| 13 u | 0 | 10 | 0 | 0,82 | 0,79 | 38 (laag 20, midden 34) | 1,04 | half bewolkt | regen | zonnig | ✗ / – |
| 14 u | 7 | 10 | spoor | 0,47 | 0,95 | 74 (laag 49, midden 72; ongladgemaakt 97) | 0,68 | bewolkt (oud: dunne bewolking) | regen | bewolkt | ✓ (oud ✗) / – |
| 15 u | 7 | 0 | spoor | 0,93 | 0,43 | 74 (laag 53, midden 74; ongladgemaakt 100) | – (zon < 6°) | regen (1,0 mm) | regen | bewolkt | – / – |

- Een buiige dag met wisselende bewolking: 's ochtends 7 achtsten met een half uur zon per uur, om 11 u een bui (0,8 mm, de enige meetbare neerslag overdag), rond het middaguur open en zonnig (2 en 0 achtsten, 13 u een vol uur zon), daarna weer 7 achtsten. Direct-fractie satelliet 0,10–0,43. HARMONIE had een open lucht met buien (regen om 11, 12 en 15 u, samen 1,7 mm) en pas vanaf 14 u een dek van lage en middelbare bewolking. Het ensemble gaf elk uur regen (46–50 van de 51 leden) bij 60–71 % bewolking (mediaan), laag 31–38 %, midden 31–49 %, hoog 1–32 %; mediaan-k 0,66–0,72 (per lid 0,33–0,92).
- Twee uren waar de maat op het randje zit: 9 u (zon 4,7°) geeft k_sat 1,08 en k_knmi 1,16, bij zo'n lage zon niet betrouwbaar; 14 u had op Schiphol een vol uur zon (SQ 10, k_knmi 0,95) maar de satelliet zag 0,47, dus noemt de maat het bewolkt. Met k_knmi was 14 u dunne bewolking geweest en had oud dat uur goed gehad.
- **Dagicoon:** waargenomen half bewolkt (twee uren dunne bewolking, één half bewolkt, twee zonnig, twee bewolkt; score 0,50). HARMONIE nieuw bewolkt ✗, oud half bewolkt ✓: drie regenuren van de zeven (net geen helft), score nieuw 0,64 met maar één uur half bewolkt of dunne bewolking, dus bewolkt; oud telde 14 u als dunne bewolking, waarmee er twee zulke uren waren en de dag half bewolkt werd. Oud was dus goed doordat het een uur fout had. ECMWF regen ✗, nieuw en oud (47 van de 51 leden regen, vier bewolkt), op een dag met meetbare regen in één van de zeven uren.
- **Overeenstemming per uur:** HARMONIE nieuw 1 van 4, oud 0 van 4 (drie regenuren niet geteld). ECMWF 0 van 0 (alle zeven uren regen). Eén uur waarin nieuw en oud verschillen (14 u, k_model 0,68: nieuw bewolkt ✓, oud dunne bewolking ✗) en één dagicoon (HARMONIE, oud goed).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 4 van 7 uren verkeerd (9, 10, 11 en 13 u: het model zag de ochtendbewolking niet en had om 13 u wat midden), ECMWF 5 van 7 (60–66 % bij werkelijk 7 achtsten, en ook op de open uren 11–13 u half bewolkt bij 0–5 achtsten).
- **Gevoeligheid:** geen uur met alleen hoge bewolking, dus de sluierregel deed niet mee bij elke VEIL_HIGH uit 30 / 40 / 50 en VEIL_SUN uit 0,55 / 0,60 / 0,65. Eén THIN_SUN-uur bij HARMONIE (14 u, k_model 0,68, bewolkt): goed bij ondergrens 0,70 en 0,75, fout bij 0,60 en 0,65, de bovengrens maakt niets uit. Bij ECMWF geen getoetst uur.
- **Wat opviel:** geen sluierdag (de dunne bewolking van 9 en 10 u was buiige bewolking met zon ertussen). Voor het eerst sinds 19 november een dagicoon dat oud goed heeft en nieuw niet; de oorzaak is dat de nieuwe ondergrens 0,70 een uur terecht bewolkt noemt, waardoor de dagregel net de grens van twee uren half bewolkt of dunne bewolking niet haalt. Het ensemble zat de hele dag te nat: 0,8 mm in één uur tegen regen in elk uur.

## 2026-12-12 (gecheckt op 2026-12-16)

Ingehaald samen met 13 december (op 16 december 14 en 15 december nog leeg; het ensemble had 12 december nog). Gerekend als hierboven, met de formules van app.js (de regels zijn sinds versie 37 niet veranderd). ECMWF 51 leden. Lichte uren: 9 t/m 15 u lokaal (zeven uren; om 8 u staat de zon midden in het uur op −2,22°, om 16 u op −1,10°).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 6 | 3 | spoor | 0,88 | 0,76 | 38 (laag 33; ongladgemaakt 4) | – (zon < 6°) | half bewolkt | bewolkt | dunne bewolking | ✗ / ✗ |
| 10 u | 8 | 0 | 0 | 0,38 | 0,27 | 44 (laag 31; ongladgemaakt 43) | 0,92 | half bewolkt | bewolkt | bewolkt | ✗ / ✓ |
| 11 u | 5 | 2 | 0 | 0,61 | 0,57 | 60 (laag 37, hoog 42; ongladgemaakt 85) | 0,51 | regen (0,1 mm) | bewolkt | half bewolkt | – / ✗ |
| 12 u | 7 | 3 | 0 | 0,64 | 0,61 | 59 (laag 41; ongladgemaakt 25) | 1,02 | half bewolkt | bewolkt | dunne bewolking | ✗ / ✗ |
| 13 u | 7 | 0 | 0 | 0,44 | 0,43 | 80 (laag 75) | 0,31 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 14 u | 7 | 2 | 0 | 0,27 | 0,40 | 97 (laag 73) | 0,80 | dunne bewolking | bewolkt | bewolkt | ✗ / ✓ |
| 15 u | 3 | 7 | 0 | 0,93 | 0,96 | 75 (laag 24, midden 0, hoog 51; ongladgemaakt 96) | – (zon < 6°) | dunne bewolking (oud: bewolkt) | bewolkt | half bewolkt | ✗ (oud ✗) / ✗ |

- Een droge, grijze dag met laaghangende stratocumulus (5–8 achtsten tot 14 u) en af en toe zon door de gaten (9 en 12 u een derde uur zon, k_sat 0,88 en 0,64), op het eind opklarend (15 u 3 achtsten, 0,7 uur zon). Direct-fractie satelliet 0,00–0,31. HARMONIE had het lage dek tot 12 u te open (gladgemaakt 38–60 %, laag 31–41 %) met een sprong naar 85 % om 11 u die 0,1 mm regen gaf, en vanaf 13 u dicht; om 15 u kwam er in het model een hoge laag (51 %) bij. Het ensemble had de hele dag een dicht laag dek (mediaan 78–97 %, laag 73–96 %, midden 3–42 %, hoog 11–20 %), mediaan-k 0,43–0,53 (per lid 0,28–0,85); om 9 u gaven 20 van de 51 leden regen, daarna vrijwel geen. Zicht 12–50 km, de mistregel deed niet mee.
- **Dagicoon:** waargenomen bewolkt (drie uren bewolkt, twee dunne bewolking, twee half bewolkt; score 0,71, en dunne bewolking haalt niet twee keer de bewolkte uren). HARMONIE nieuw half bewolkt ✗, oud bewolkt ✓: met dunne bewolking als 0,50 komt de score van het model op 0,64, net onder 0,65, en met vijf uren half bewolkt of dunne bewolking wordt het half bewolkt; met 0,75 (oud) komt hij op 0,75 en wordt het bewolkt. ECMWF bewolkt ✓, nieuw en oud (50 van de 51 leden bewolkt, één regen).
- **Overeenstemming per uur:** HARMONIE nieuw 1 van 6, oud 1 van 6 (één regenuur niet geteld). ECMWF nieuw 3 van 7, oud 3 van 7. Eén HARMONIE-uur waarin nieuw en oud verschillen (15 u, sluierregel zonder k: nieuw dunne bewolking, oud bewolkt, werkelijk half bewolkt, voor beide fout) en één dagicoon (HARMONIE, oud goed).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 4 van 7 uren verkeerd (9, 10, 12 en 15 u), ECMWF 2 van 7 (11 en 15 u, een dicht dek bij 3 en 5 achtsten).
- **Gevoeligheid:** één uur met alleen hoge bewolking (15 u, hoog 51 %, zon < 6° dus geen k, werkelijk 3 achtsten met 0,7 uur zon): dunne bewolking bij elke VEIL_HIGH uit 30 / 40 / 50 en VEIL_SUN uit 0,55 / 0,60 / 0,65, en dus fout bij elke waarde. Twee THIN_SUN-uren bij HARMONIE (13 u k_model 0,31 bewolkt, goed bij elk paar; 14 u 0,80 bij werkelijk bewolkt, fout bij elk paar). Bij ECMWF gaven alle paren 3 van 7.
- **Wat opviel:** geen sluierdag. Het tweede dagicoon op rij dat oud goed heeft en nieuw niet, en weer met een modelscore van 0,64, net onder DAY_CLOUDY. Deze keer ligt het aan het lagere gewicht van dunne bewolking (0,50 tegen 0,75), niet aan een uur: het enige uur waarin nieuw en oud verschillen, is voor beide fout. HARMONIE zelf zat ernaast met een te open lage laag in de ochtend.

## 2026-12-13 (gecheckt op 2026-12-16)

Laatste dag met complete KNMI-uurgegevens (14 december nog leeg). Gerekend als hierboven. ECMWF 51 leden. Lichte uren: 9 t/m 15 u lokaal (zeven uren; om 8 u staat de zon midden in het uur op −2,33°, om 16 u op −1,10°).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 8 | 0 | spoor | 0,89 | 0,46 | 99 (laag 99) | – (zon < 6°) | bewolkt | half bewolkt | bewolkt | ✓ / ✗ |
| 10 u | 8 | 0 | spoor | 0,45 | 0,25 | 100 (laag 100) | 0,30 | bewolkt | bewolkt (oud: dunne bewolking) | bewolkt | ✓ / ✓ (oud ✗) |
| 11 u | 8 | 0 | spoor | 0,54 | 0,27 | 100 (laag 100) | 0,47 | bewolkt | bewolkt (oud: dunne bewolking) | bewolkt | ✓ / ✓ (oud ✗) |
| 12 u | 8 | 2 | spoor | 0,46 | 0,50 | 100 (laag 100, hoog 77) | 0,14 | bewolkt | bewolkt (oud: dunne bewolking) | bewolkt | ✓ / ✓ (oud ✗) |
| 13 u | 6 | 7 | 0 | 0,43 | 0,73 | 100 (laag 100, hoog 78) | 0,42 | bewolkt | bewolkt (oud: dunne bewolking) | bewolkt | ✓ / ✓ (oud ✗) |
| 14 u | 4 | 7 | 0 | 0,86 | 0,73 | 77 (laag 75; ongladgemaakt 100) | 0,34 | bewolkt | dunne bewolking | half bewolkt | ✗ / ✗ |
| 15 u | 8 | 8 | 0 | 0,79 | 1,01 | 52 (laag 25, midden 0, hoog 30; ongladgemaakt 9) | – (zon < 6°) | half bewolkt | bewolkt | dunne bewolking | ✗ / ✗ |

- Een grijze ochtend onder een dicht laag dek (8 achtsten, geen zon, sporen motregen), vanaf 13 u opklaringen met 0,7–0,8 uur zon per uur: om 14 u 4 achtsten, om 15 u weer 8 achtsten maar met zon erdoor (een sluier of dunne laag bij een zon van 5°). Direct-fractie satelliet 0,00–0,34. Om 13 u spreken de bronnen elkaar tegen: Schiphol 0,7 uur zon en k_knmi 0,73, de satelliet 0,43; de maat noemt het bewolkt. HARMONIE had het lage dek tot 14 u dicht (met daarboven hoge bewolking van 77–78 % om 12 en 13 u) en liet het om 15 u verdwijnen. Het ensemble (mediaan 64–82 %, laag 33–44 %, midden 1–25 %, hoog 36–67 %) had een half dicht dek met veel zon: mediaan-k 0,63–0,74 (per lid 0,37–0,86); hoogstens 12 van de 51 leden regen. Zicht 12–50 km, de mistregel deed niet mee.
- **Dagicoon:** waargenomen bewolkt (vijf uren bewolkt, één half bewolkt, één dunne bewolking; score 0,86). HARMONIE bewolkt ✓, nieuw en oud. ECMWF nieuw bewolkt ✓ (29 van de 51 leden bewolkt, 12 half bewolkt, 8 dunne bewolking, 2 regen), oud dunne bewolking ✗ (21 bewolkt, 13 dunne bewolking, 15 half bewolkt, 2 regen: het middelste lid valt op dunne bewolking).
- **Overeenstemming per uur:** HARMONIE nieuw 5 van 7, oud 5 van 7. ECMWF nieuw 4 van 7, oud 0 van 7. Vier ECMWF-uren waarin nieuw en oud verschillen (10 t/m 13 u, mediaan-k 0,63–0,68 onder een dek van ongeveer 80 %: nieuw bewolkt ✓, oud dunne bewolking ✗, alle vier door de ondergrens 0,70 tegen 0,60) en één dagicoon (ECMWF, nieuw goed).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 2 van 7 uren verkeerd (14 u dicht bij 4 achtsten, 15 u half bij 8), ECMWF 2 van 7 (9 u 64 % bij 8 achtsten, 14 u 80 % bij 4).
- **Gevoeligheid:** één uur met alleen hoge bewolking bij HARMONIE (15 u, hoog precies 30 %, geen k, werkelijk dunne bewolking): met VEIL_HIGH 30 dunne bewolking en goed, met 40 of 50 half bewolkt en fout; VEIL_SUN doet niet mee (geen k). Bij ECMWF kost VEIL_SUN 0,55 één uur ten opzichte van 0,60 en 0,65 (4 tegen 3 van 7). Vijf THIN_SUN-uren bij HARMONIE (k_model 0,14–0,47; vier bewolkt en goed, 14 u half bewolkt en fout), voor elk paar 4 van 5. Bij ECMWF beslist de ondergrens: 0,60 0 van 7, 0,65 2 van 7, 0,70 en 0,75 4 van 7; de bovengrens maakt niets uit.
- **Wat opviel:** geen sluierdag (de dunne bewolking van 15 u is één uur bij een zon van 5°). Bij het ensemble de duidelijkste dag tot nu toe voor de ondergrens 0,70: vier uren en het dagicoon, waar 0,60 de grijze ochtend dunne bewolking noemde. Het uur van 15 u is het derde dat voor VEIL_HIGH 30 pleit.

## 2026-12-14 (gecheckt op 2026-12-17)

Laatste dag met complete KNMI-uurgegevens (15 en 16 december nog leeg). Gerekend als hierboven, met de formules van app.js (de regels zijn sinds versie 37 niet veranderd). ECMWF 51 leden. Lichte uren: 9 t/m 15 u lokaal (zeven uren; om 8 u staat de zon midden in het uur op −2,45°, om 16 u op −1,09°).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 8 | 0 | spoor | 0,55 | 0,41 | 100 (laag 100) | – (zon < 6°) | regen (0,8 mm) | regen (42 van 51) | bewolkt | – / – |
| 10 u | 8 | 0 | spoor | 0,16 | 0,34 | 100 (laag 100) | 0,04 | regen (0,4 mm) | regen (40 van 51) | bewolkt | – / – |
| 11 u | 8 | 0 | spoor | 0,12 | 0,26 | 100 (laag 100) | 0,10 | regen (0,1 mm) | regen (40 van 51) | bewolkt | – / – |
| 12 u | 8 | 0 | spoor | 0,29 | 0,17 | 100 (laag 100) | 0,14 | regen (0,1 mm) | regen (40 van 51) | bewolkt | – / – |
| 13 u | 8 | 0 | spoor | 0,09 | 0,21 | 100 (laag 100) | 0,05 | regen (0,3 mm) | regen (50 van 51) | bewolkt | – / – |
| 14 u | 8 | 0 | 0,1 | 0,21 | 0,23 | 100 (laag 100) | 0,03 | regen (0,3 mm) | regen (50 van 51) | bewolkt | – / – |
| 15 u | 8 | 0 | spoor | 0,52 | 0,39 | 100 (laag 75) | – (zon < 6°) | regen (0,1 mm) | regen (50 van 51) | bewolkt | – / – |

- Een donkere, natte dag onder een dicht dek (8 achtsten van middernacht tot middernacht, geen minuut zon, k_knmi 0,17–0,41), met van 9 tot 17 u lokaal motregen die bijna niets opleverde: zes uren een spoor en om 14 u 0,1 mm, samen hooguit 0,4 mm. Direct-fractie satelliet 0,00–0,08 (k_sat 0,55 en 0,52 om 9 en 15 u bij een zon onder 6° zegt weinig). HARMONIE had het dek ook dicht in alle lagen (100 %) en gaf over de lichte uren 2,1 mm in alle zeven uren (0,1–0,8 mm per uur); het ensemble eveneens (mediaan 98–100 %, midden 69–100 %, hoog 85–94 %, mediaan-k 0,23–0,25) met regen bij 40–50 van de 51 leden in elk uur, mediaan 1,5 mm over de lichte uren. Zicht Schiphol 17–35 km, HARMONIE 6,7 km en meer; de mistregel deed niet mee.
- **Dagicoon:** waargenomen bewolkt (zeven uren bewolkt, score 1,0). HARMONIE regen ✗, nieuw en oud (zeven van de zeven uren regen). ECMWF regen ✗, nieuw en oud (47 van de 51 leden regen, 4 bewolkt). Volgens de eigen regenregel van de app (regen in minstens de helft van de lichte uren) was het geen regendag: maar één uur haalde 0,1 mm.
- **Overeenstemming per uur:** HARMONIE nieuw 0 van 0, oud 0 van 0 (alle zeven uren regen in het model, niet geteld); ECMWF idem. Geen uur en geen dagicoon waarin nieuw en oud verschillen.
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 0 van 7 uren verkeerd, ECMWF 0 van 7.
- **Gevoeligheid:** geen uur met alleen hoge bewolking, geen THIN_SUN-uur (elk uur regen in het model); de dag zegt niets over VEIL_HIGH, VEIL_SUN of THIN_SUN.
- **Wat opviel:** geen sluierdag. Beide modellen hadden de lucht goed (dicht, donker) maar maakten van motregen die de regenmeter nauwelijks haalde 0,1–0,8 mm per uur, en dus een regendag; dat ligt aan de neerslag van de modellen en niet aan de icoonregels die hier getoetst worden.

## 2026-12-15 (gecheckt op 2026-12-18)

Laatste dag met complete KNMI-uurgegevens (16 en 17 december nog leeg). Gerekend als hierboven, met de formules van app.js (de regels zijn sinds versie 37 niet veranderd). ECMWF 51 leden. Lichte uren: 9 t/m 15 u lokaal (zeven uren).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 8 | 0 | spoor | 0,52 | 0,28 | 100 (laag 100, hoog 100) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 10 u | 8 | 0 | spoor | 0,17 | 0,30 | 100 (laag 100, hoog 100) | 0,11 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 11 u | 8 | 0 | 0 | 0,12 | 0,20 | 100 (laag 100, hoog 100) | 0,15 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 12 u | 8 | 0 | spoor | 0,12 | 0,31 | 100 (laag 100, hoog 100) | 0,10 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 13 u | 8 | 0 | 0 | 0,54 | 0,43 | 100 (laag 99, hoog 100) | 0,40 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 14 u | 8 | 2 | 0 | 0,34 | 0,43 | 100 (laag 100, hoog 100) | 0,21 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 15 u | 8 | 5 | 0 | 0,35 | 0,92 | 100 (laag 100, hoog 100) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |

- Weer een dichte, donkere dag: 8 achtsten van middernacht tot middernacht, tot 13 u geen zon en sporen motregen (in de lichte uren nergens 0,1 mm; 's nachts twee uren met 0,1 mm). Direct-fractie satelliet 0,00–0,10. Na 13 u kwam er op Schiphol wat zon door (0,2 en 0,5 uur om 14 en 15 u, k_knmi 0,92 om 15 u bij een zon van 5°), maar de satelliet bleef op 0,34–0,35 en de maat noemt die uren bewolkt. HARMONIE had een dicht laag dek met een dicht hoog dek erboven (beide 100 %, midden 0 %), k_model 0,10–0,40 en geen neerslag in de lichte uren. Het ensemble net zo (mediaan 100 %, laag 100 %, midden 9–33 %, hoog 78–97 %, mediaan-k 0,21–0,31, per lid 0,12–0,52), met regen bij 8 van de 51 leden om 9 u en daarna bij hooguit één. Zicht HARMONIE 7,9 km en meer; de mistregel deed niet mee.
- **Dagicoon:** waargenomen bewolkt (zeven uren bewolkt, score 1,0). HARMONIE bewolkt ✓, nieuw en oud. ECMWF bewolkt ✓, nieuw en oud (50 van de 51 leden bewolkt, 1 regen).
- **Overeenstemming per uur:** HARMONIE nieuw 7 van 7, oud 7 van 7. ECMWF nieuw 7 van 7, oud 7 van 7. Geen uur en geen dagicoon waarin nieuw en oud verschillen.
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 0 van 7 uren verkeerd, ECMWF 0 van 7.
- **Gevoeligheid:** geen uur met alleen hoge bewolking, dus niets over VEIL_HIGH of VEIL_SUN (elke combinatie 7 van 7 voor beide modellen). Vijf THIN_SUN-uren bij HARMONIE (10 t/m 14 u, k_model 0,11, 0,15, 0,10, 0,40 en 0,21, alle vijf werkelijk bewolkt): goed voor elk paar; ook bij ECMWF geeft elk paar 7 van 7.
- **Wat opviel:** geen sluierdag. Een dag waarop niets te kiezen viel: beide modellen hadden het dek dicht en donker en nu ook droog, waar ze er op 14 december nog een regendag van maakten.

## 2026-12-16 (gecheckt op 2026-12-19)

Laatste dag met complete KNMI-uurgegevens (17 en 18 december nog leeg). Gerekend als hierboven, met de formules van app.js (de regels zijn sinds versie 37 niet veranderd). ECMWF 51 leden. Lichte uren: 9 t/m 15 u lokaal (zeven uren).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 8 | 0 | 0 | 0,64 | 0,37 | 93 (laag 91, midden 75, hoog 31) | – (zon < 6°) | regen (0,1 mm) | bewolkt | bewolkt | – / ✓ |
| 10 u | 8 | 0 | 0 | 0,24 | 0,39 | 100 (laag 99, midden 75, hoog 65) | 0,34 | bewolkt | dunne bewolking | bewolkt | ✓ / ✗ |
| 11 u | 8 | 0 | 0 | 0,57 | 0,63 | 99 (laag 77, midden 25, hoog 81) | 0,71 | dunne bewolking | dunne bewolking | bewolkt | ✗ / ✗ |
| 12 u | 8 | 0 | 0 | 0,12 | 0,28 | 99 (laag 57, midden 0, hoog 90) | 0,43 | bewolkt | dunne bewolking | bewolkt | ✓ / ✗ |
| 13 u | 8 | 0 | 0 | 0,06 | 0,15 | 100 (laag 79, hoog 98) | 0,36 | bewolkt | bewolkt (oud: dunne bewolking) | bewolkt | ✓ / ✓ (oud ✗) |
| 14 u | 8 | 0 | 0 | 0,21 | 0,23 | 100 (laag 100, hoog 79) | 0,27 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 15 u | 8 | 2 | 0 | 0,88 | 0,49 | 100 (laag 95, hoog 62) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |

- De derde dichte, grijze dag op rij: 8 achtsten van middernacht tot middernacht, droog (in de lichte uren nergens neerslag; 's nachts sporen motregen) en op Schiphol vrijwel geen zon (0,2 uur om 15 u). Direct-fractie satelliet 0,00–0,21. Om 11 u was het dek lichter (k_knmi 0,63, k_sat 0,57); om 9 en 15 u gaf de satelliet bij een zon van 4–5° te veel licht (0,64 en 0,88). HARMONIE had een dicht laag dek (laag 57–100 %) met een hoog dek erboven (62–98 %), k_model 0,27–0,71 en 0,1 mm om 9 u. Het ensemble zag het dek dunner (mediaan 81–97 %, laag 36–69 %, hoog 23–92 %) met veel zon erdoorheen (mediaan-k 0,78, 0,78, 0,71, 0,64, 0,59 van 10 t/m 14 u), en droog. Zicht HARMONIE 9 km en meer; de mistregel deed niet mee.
- **Dagicoon:** waargenomen bewolkt (zeven uren bewolkt, score 1,0). HARMONIE bewolkt ✓, nieuw en oud (score 0,93). ECMWF nieuw bewolkt ✓ (34 van de 51 leden bewolkt, 9 dunne bewolking, 8 half bewolkt) en oud dunne bewolking ✗ (23 dunne bewolking, 23 bewolkt, 5 half bewolkt). Nieuw won hier via beide delen: de ondergrens 0,70 gaf de leden minder uren dunne bewolking, en de dagregel vraagt twee keer zoveel dunne als bewolkte uren.
- **Overeenstemming per uur** (regenuur van HARMONIE niet geteld): HARMONIE nieuw 5 van 6, oud 5 van 6. ECMWF nieuw 4 van 7, oud 3 van 7 (13 u: per lid 38 bewolkt tegen 19 met de oude ondergrens 0,60).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 0 van 7 uren verkeerd, ECMWF 0 van 7. Wat fout ging, zat in de zon onder het dek.
- **Gevoeligheid:** geen uur met alleen hoge bewolking (laag overal 57 % of meer), dus niets over VEIL_HIGH of VEIL_SUN (elke combinatie HARMONIE 5/6, ECMWF 4/7). Vijf THIN_SUN-uren bij HARMONIE (10 t/m 14 u, k_model 0,34, 0,71, 0,43, 0,36 en 0,27, alle vijf werkelijk bewolkt): ondergrens 0,60–0,70 vier goed, 0,75 vijf (11 u, k_model 0,71 net boven 0,70); de bovengrens maakt niets uit. Bij ECMWF: ondergrens 0,60 3 van 7, 0,65–0,70 4 van 7, 0,75 5 van 7 (12 u erbij).
- **Wat opviel:** geen sluierdag. Een dag waarop het ensemble de zon door een grijs dek overschatte, en waarop de hogere ondergrens van versie 37 daar een uur en het dagicoon redde. Bij HARMONIE kostte de ondergrens 0,70 één uur onder een dek dat net wat lichter was (k_knmi 0,63).

## 2026-12-17 (gecheckt op 2026-12-20)

Laatste dag met complete KNMI-uurgegevens (18 en 19 december nog leeg). Gerekend als hierboven, met de formules van app.js (THIN_SUN, VEIL_HIGH, VEIL_SUN en de DAY-grenzen zijn sinds versie 37 niet veranderd). ECMWF 51 leden. Lichte uren: 9 t/m 15 u lokaal (zeven uren; om 8 u staat de zon midden in het uur op −2,74°, om 16 u op −1,03°).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 8 | 0 | spoor | 1,02 | 0,38 | 100 (laag 50, hoog 96) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 10 u | 8 | 0 | 0 | 0,77 | 0,55 | 90 (laag 64, hoog 70) | 0,45 | bewolkt | dunne bewolking | bewolkt | ✓ / ✗ |
| 11 u | 8 | 3 | 0 | 0,91 | 0,66 | 54 (laag 53, hoog 25) | 0,47 | half bewolkt | dunne bewolking (oud: half bewolkt) | dunne bewolking | ✗ / ✓ (oud ✗) |
| 12 u | 0 | 10 | 0 | 1,05 | 0,97 | 27 (laag 26) | 1,01 | zonnig | dunne bewolking (oud: half bewolkt) | zonnig | ✓ / ✗ |
| 13 u | 0 | 10 | 0 | 0,95 | 0,98 | 49 (laag 49) | 0,83 | half bewolkt | half bewolkt | zonnig | ✗ / ✗ |
| 14 u | 3 | 10 | 0 | 0,90 | 1,02 | 62 (laag 62; ongeglad 100) | 0,27 | half bewolkt | half bewolkt | half bewolkt | ✓ / ✓ |
| 15 u | 3 | 8 | 0 | 1,03 | 1,30 | 26 (laag 26) | – (zon < 6°) | zonnig | zonnig | half bewolkt | ✗ / ✗ |

- Een grijze ochtend onder een laag dek (8 achtsten, geen zon tot 10 u, k_knmi 0,38–0,55) dat rond 11 u openbrak; vanaf 12 u onbewolkt tot licht bewolkt met volle zon (k_knmi 0,97–1,02; om 15 u 1,30 bij een zon van 5°). Droog (om 9 u een spoor). De satelliet gaf in de grijze ochtend te veel licht (k_sat 1,02 en 0,77, direct-fractie 0,25 en 0,22). HARMONIE had het opbreken van het lage dek goed in de tijd, maar hield daarna gaten in de lucht die er niet waren of juist niet zag: om 13 u 49 % laag bij een onbewolkte hemel, om 14 u ongeglad 100 % (glad 62 %, k_model 0,27) bij 3 achtsten en volle zon. Het ensemble had een dunner laag dek (mediaan laag 16–45 %) met een hoge laag erboven (hoog 43–84 % van 9 t/m 12 u) en veel zon (mediaan-k 0,82–0,87). Zicht HARMONIE 13 km en meer; de mistregel deed niet mee.
- **Dagicoon:** waargenomen half bewolkt (bewolkt, bewolkt, dunne bewolking, zonnig, zonnig, half bewolkt, half bewolkt; score 0,50, drie uren half bewolkt of dunne bewolking). HARMONIE half bewolkt ✓, nieuw en oud (score 0,50). ECMWF half bewolkt ✓, nieuw en oud (nieuw 41 van de 51 leden half bewolkt en 10 dunne bewolking; oud 48 en 3).
- **Overeenstemming per uur** (geen regenuren in de modellen): HARMONIE nieuw 4 van 7, oud 4 van 7 (geen uur waarin ze verschillen). ECMWF nieuw 3 van 7, oud 2 van 7. De twee ECMWF-uren die verschillen, komen allebei van de sluierregel bij de leden (laag < 30, hoog ≥ 40, k ≥ 0,60): om 11 u goed (dunne bewolking, waargenomen 8 achtsten met wat zon erdoor), om 12 u fout (waargenomen onbewolkt).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 3 van 7 uren verkeerd (11, 13 en 15 u), ECMWF 3 van 7 (12, 13 en 15 u). De fouten zitten hier vooral in de bewolking zelf, niet in de zon.
- **Gevoeligheid:** bij HARMONIE geen uur met alleen hoge bewolking (laag overal 26 % of meer), dus niets over VEIL_HIGH of VEIL_SUN; elke combinatie uit 30/40/50 × 0,55/0,60/0,65 geeft HARMONIE 4/7 en ECMWF 3/7. Eén THIN_SUN-uur bij HARMONIE (10 u, k_model 0,45, werkelijk bewolkt, goed voor elk paar); bij ECMWF geeft elk paar 3 van 7.
- **Wat opviel:** geen sluierdag (de 8 achtsten van de ochtend waren een laag grijs dek, de zon scheen pas toen het brak). Een dag die voor beide regelsets bijna gelijk uitviel: HARMONIE verloor drie uren op de bewolking zelf; bij het ensemble won de sluierregel één uur en verloor er één, en de ondergrens 0,70 maakte niets uit.

## 2026-12-19 (gecheckt op 2026-12-21)

Laatste dag met complete KNMI-uurgegevens (20 december nog leeg; 18 december is ook compleet maar nog niet gecheckt, die kan een volgende run inhalen). Gerekend als hierboven, met de formules van app.js (THIN_SUN, VEIL_HIGH, VEIL_SUN en de DAY-grenzen zijn sinds versie 37 niet veranderd). ECMWF 51 leden. Lichte uren: 9 t/m 15 u lokaal (zeven uren; om 8 u staat de zon midden in het uur op −2,91°, om 16 u op −0,96°).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 8 | 0 | spoor | 0,38 | 0,40 | 100 | – (zon < 6°) | regen (0,7 mm) | regen | bewolkt | – / – |
| 10 u | 8 | 0 | 0,2 | 0,08 | 0,25 | 100 | 0,03 | regen (1,2 mm) | regen | bewolkt | – / – |
| 11 u | 8 | 0 | 0,7 | 0,16 | 0,13 | 100 | 0,05 | regen (1,0 mm) | regen | bewolkt | – / – |
| 12 u | 8 | 0 | 0,1 | 0,13 | 0,16 | 100 | 0,04 | regen (0,1 mm) | regen | bewolkt | – / – |
| 13 u | 8 | 0 | spoor | 0,05 | 0,20 | 100 | 0,05 | regen (0,1 mm) | bewolkt | bewolkt | – / ✓ |
| 14 u | 8 | 0 | 0 | 0,35 | 0,29 | 76 (laag 76; ongeglad 100) | 0,21 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 15 u | 8 | 2 | 0 | 0,69 | 0,38 | 51 (laag 31; ongeglad 2) | – (zon < 6°) | half bewolkt | bewolkt | bewolkt | ✗ / ✓ |

- Een donkere, natte ochtend onder een dicht dek (8 achtsten de hele dag, k_knmi 0,13–0,40, geen zon tot 15 u, en dan 0,2 uur bij een zon van 5,5°). Regen van 9 tot 13 u, 1,0 mm in de lichte uren en ook 1,0 mm over het hele etmaal (0,1 mm of meer in drie van de zeven lichte uren, 10 t/m 12 u). 's Avonds klaarde het op (18–20 UT 0–1 achtste). HARMONIE had de regen goed in de tijd maar te veel (3,1 mm in de lichte uren, in vijf uren ≥ 0,1 mm), en brak het dek om 15 u te vroeg open (ongeglad 2 %). Het ensemble had van 9 t/m 12 u bij alle 51 leden regen en daarna een dicht dek met weinig zon (mediaan-k 0,25–0,33). De satelliet gaf om 15 u bij lage zon te veel licht (k_sat 0,69 bij k_knmi 0,38). Zicht HARMONIE 14 km en meer; de mistregel deed niet mee.
- **Dagicoon:** waargenomen bewolkt (zeven uren bewolkt, score 1,00). HARMONIE regen ✗, nieuw en oud (vijf van de zeven uren regen). ECMWF regen ✗, nieuw en oud (alle 51 leden: vier van de zeven uren regen). Met de eigen regenregel van de app was het geen regendag (drie van de zeven uren ≥ 0,1 mm), dus net als 14 december geen regen die goed gerekend kan worden.
- **Overeenstemming per uur** (regenuren van het model niet geteld: HARMONIE vijf, ECMWF vier): HARMONIE nieuw 1 van 2, oud 1 van 2 (geen uur waarin ze verschillen). ECMWF nieuw 3 van 3, oud 3 van 3.
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 1 van 7 uren verkeerd (15 u), ECMWF 0 van 7.
- **Gevoeligheid:** geen uur met alleen hoge bewolking bij HARMONIE (laag overal 31 % of meer), dus niets over VEIL_HIGH of VEIL_SUN; elke combinatie uit 30/40/50 × 0,55/0,60/0,65 geeft HARMONIE 1/2 en ECMWF 3/3. Eén THIN_SUN-uur bij HARMONIE (14 u, k_model 0,21, werkelijk bewolkt, goed voor elk paar); bij ECMWF geeft elk paar 3 van 3.
- **Wat opviel:** geen sluierdag. Een dag waarop de regels van versie 37 niets te doen hadden: nieuw en oud gaven op elk uur en elk dagicoon hetzelfde. Beide dagiconen waren fout door regen op een dag met 1,0 mm, de derde keer sinds 19 november dat een model een natte ochtend tot regendag maakt (na 11 en 14 december).

## 2026-12-18 (gecheckt op 2026-12-22)

Ingehaald: 18 december was al compleet bij de vorige run, maar toen nog niet gecheckt (20 en 21 december zijn nog leeg). Gerekend als hierboven, met de formules van app.js (THIN_SUN, VEIL_HIGH, VEIL_SUN en de DAY-grenzen zijn sinds versie 37 niet veranderd). ECMWF 51 leden, alle met gegevens op deze dag. Lichte uren: 9 t/m 15 u lokaal (zeven uren; om 8 u staat de zon midden in het uur op −2,83°, om 16 u op −1,00°).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 8 | 0 | 0 | 1,14 | 0,47 | 100 | – (zon < 6°) | regen (0,5 mm) | bewolkt | bewolkt | – / ✓ |
| 10 u | 8 | 0 | 0 | 0,77 | 0,40 | 100 (laag 98) | 0,09 | regen (0,1 mm) | bewolkt (oud dunne bewolking) | bewolkt | – / ✓ (oud ✗) |
| 11 u | 8 | 0 | 0 | 0,33 | 0,37 | 100 (laag 96) | 0,38 | bewolkt | bewolkt (oud dunne bewolking) | bewolkt | ✓ / ✓ (oud ✗) |
| 12 u | 8 | 0 | 0 | 0,26 | 0,39 | 100 (laag 98) | 0,41 | bewolkt | bewolkt (oud dunne bewolking) | bewolkt | ✓ / ✓ (oud ✗) |
| 13 u | 8 | 0 | 0 | 0,57 | 0,45 | 100 (laag 100) | 0,13 | bewolkt | bewolkt (oud dunne bewolking) | bewolkt | ✓ / ✓ (oud ✗) |
| 14 u | 8 | 7 | 0 | 0,25 | 0,58 | 100 (laag 100) | 0,33 | bewolkt | bewolkt (oud dunne bewolking) | bewolkt | ✓ / ✓ (oud ✗) |
| 15 u | 2 | 8 | 0 | 0,99 | 1,25 | 86 (laag 75; ongeglad 100) | – (zon < 6°) | bewolkt | bewolkt | zonnig | ✗ / ✗ |

- Een droge, grijze dag onder een dicht dek (8 achtsten van 9 t/m 14 u, k_knmi 0,37–0,58), dat 's middags openbrak: om 14 u al 0,7 uur zon op Schiphol bij 8 achtsten (k_sat 0,25, dus volgens de maat bewolkt), om 15 u 2 achtsten en 0,8 uur zon bij een lage zon. Geen neerslag gemeten. HARMONIE had een dicht laag dek de hele dag (laag 96–100 % tot 14 u) en verzon 0,6 mm motregen in de eerste twee uren. Het ensemble had bewolking van 82–88 % uit gemengde lagen (laag 11–49, midden 33–61, hoog 29–60) met een mediaan-k van 0,61–0,65 van 10 t/m 14 u; alleen 12 van de 51 leden hadden om 9 u regen. De satelliet gaf bij de lage zon om 9 en 10 u te veel licht (k_sat 1,14 en 0,77 bij k_knmi 0,47 en 0,40).
- **Dagicoon:** waargenomen bewolkt (zes uren bewolkt, één zonnig, score 0,86). HARMONIE bewolkt ✓, nieuw en oud (twee uren regen, vijf bewolkt). ECMWF bewolkt ✓, nieuw en oud (nieuw: 42 leden bewolkt, 7 half bewolkt, 2 dunne bewolking; oud: 31 bewolkt, 16 dunne bewolking, 4 half bewolkt).
- **Overeenstemming per uur** (regenuren van het model niet geteld: HARMONIE twee, ECMWF geen): HARMONIE nieuw 4 van 5, oud 4 van 5 (geen uur waarin ze verschillen). ECMWF nieuw 6 van 7, oud 1 van 7: de vijf uren van 10 t/m 14 u, mediaan-k 0,61–0,65, zijn met de ondergrens 0,70 bewolkt (goed) en met de oude 0,60 dunne bewolking (fout).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 1 van 7 uren verkeerd (15 u), ECMWF 1 van 7 (15 u).
- **Gevoeligheid:** geen uur met alleen hoge bewolking bij HARMONIE (laag overal 75 % of meer), dus niets over VEIL_HIGH of VEIL_SUN; elke combinatie uit 30/40/50 × 0,55/0,60/0,65 geeft HARMONIE 4/5 en ECMWF 6/7. Vier THIN_SUN-uren bij HARMONIE (11 t/m 14 u, k_model 0,13–0,41, alle vier bewolkt en goed voor elk paar). Bij het ensemble geeft ondergrens 0,60 1 van 7, 0,65 4 van 7, 0,70 en 0,75 6 van 7; de bovengrens maakt niets uit.
- **Wat opviel:** geen sluierdag (de zon kwam pas door toen het dek openbrak). Bij HARMONIE deden de regels van versie 37 niets; bij het ensemble maakte de ondergrens 0,70 van THIN_SUN vijf uren goed, de grootste winst op één dag voor die grens sinds 19 november. Beide modellen misten het opbreken om 15 u.

## 2026-12-20 (gecheckt op 2026-12-23)

Laatste dag met complete KNMI-uurgegevens (21 en 22 december nog leeg); daarmee zijn alle dagen t/m 20 december gecheckt. Gerekend als hierboven, met de formules van app.js (THIN_SUN, VEIL_HIGH, VEIL_SUN en de DAY-grenzen zijn sinds versie 37 niet veranderd). ECMWF 51 leden, alle met gegevens op deze dag. Lichte uren: 9 t/m 15 u lokaal (zeven uren; om 8 u staat de zon midden in het uur op −2,99°, om 16 u op −0,91°).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 8 | 0 | 0 | 1,01 | 0,90 | 100 (laag 15, midden 6, hoog 100) | – (zon < 6°) | dunne bewolking | bewolkt | bewolkt | ✗ / ✓ |
| 10 u | 8 | 0 | 0 | 0,32 | 0,50 | 100 (laag 29, midden 4, hoog 100) | 0,72 | dunne bewolking | bewolkt | bewolkt | ✗ / ✓ |
| 11 u | 8 | 0 | spoor | 0,48 | 0,31 | 75 (laag 15, midden 2, hoog 75; ongeglad 100) | 0,76 | dunne bewolking | bewolkt | bewolkt | ✗ / ✓ |
| 12 u | 8 | 0 | spoor | 0,40 | 0,43 | 50 (laag 25, midden 25, hoog 44; ongeglad 0) | 0,91 | dunne bewolking (oud half bewolkt) | bewolkt | bewolkt | ✗ / ✓ |
| 13 u | 8 | 3 | spoor | 0,27 | 0,59 | 73 (laag 59, midden 70, hoog 48; ongeglad 100) | 0,12 | regen (0,1 mm) | bewolkt | bewolkt | – / ✓ |
| 14 u | 8 | 2 | spoor | 0,42 | 0,46 | 97 (laag 44, midden 67, hoog 65) | 0,51 | bewolkt | bewolkt | bewolkt | ✓ / ✓ |
| 15 u | 8 | 7 | spoor | 0,42 | 0,61 | 98 (laag 35, midden 48, hoog 72) | – (zon < 6°) | bewolkt | bewolkt | bewolkt | ✓ / ✓ |

- De hele dag 8 achtsten, met sporen neerslag vanaf 11 u en tot 13 u geen zon; daarna 1,2 uur zon in drie uren (0,7 uur om 15 u, bij k_sat 0,42 dus volgens de maat bewolkt). HARMONIE zag van 9 t/m 12 u vrijwel alleen hoge bewolking (hoog 44–100 %, laag en midden onder 30 %) met veel zon erdoorheen (k_model 0,72–0,91), waar Schiphol en de satelliet 0,31–0,50 maten van 10 t/m 12 u. Het ensemble had wel lagere lagen onder de hoge (laag 38 → 91 %, midden 10 → 88 %) en een mediaan-k van 0,60 dalend naar 0,29. Om 9 u, bij een zon onder 4°, zijn k_sat (1,01) en k_knmi (0,90) weinig waard.
- **Dagicoon:** waargenomen bewolkt (zeven uren bewolkt, score 1,00). HARMONIE bewolkt ✓, nieuw en oud (nieuw: vier uren dunne bewolking, twee bewolkt, één regen, score 0,71). ECMWF bewolkt ✓, nieuw en oud (nieuw: 45 leden bewolkt, 6 regen; oud: 43 bewolkt, 2 dunne bewolking, 6 regen).
- **Overeenstemming per uur** (regenuren van het model niet geteld: HARMONIE één, ECMWF geen): HARMONIE nieuw 2 van 6, oud 2 van 6 (één uur verschilt: 12 u, nieuw dunne bewolking en oud half bewolkt, allebei fout). ECMWF nieuw 7 van 7, oud 7 van 7.
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 1 van 7 uren verkeerd (12 u), ECMWF 0 van 7.
- **Gevoeligheid:** vier uren met alleen hoge bewolking bij HARMONIE (9 t/m 12 u: hoog 100, 100, 75 en 44 %; k_model geen, 0,72, 0,76 en 0,91), alle vier werkelijk bewolkt. VEIL_HIGH 30 en 40 geven alle vier dunne bewolking, 50 maakt van 12 u half bewolkt (ook fout); VEIL_SUN 0,55, 0,60 en 0,65 maken niets uit. Elke combinatie geeft HARMONIE 2/6 en ECMWF 7/7. Eén THIN_SUN-uur bij HARMONIE (14 u, k_model 0,51, bewolkt, goed voor elk paar); bij het ensemble geeft elk paar 7 van 7.
- **Wat opviel:** geen sluierdag, al leek het er in HARMONIE tot 12 u wel op. De sluierregel gaf vier uren dunne bewolking en alle vier waren fout, maar de oude regels hadden dezelfde vier uren ook fout (drie keer ook dunne bewolking). De fout zit in de lagen en de straling van het model, niet in de grenzen.

## 2026-12-21 (gecheckt op 2026-12-24)

Laatste dag met complete KNMI-uurgegevens (22 en 23 december nog leeg); daarmee zijn alle dagen t/m 21 december gecheckt. Gerekend als hierboven, met de formules van app.js (THIN_SUN, VEIL_HIGH, VEIL_SUN en de DAY-grenzen zijn sinds versie 37 niet veranderd). ECMWF 51 leden, alle met gegevens op deze dag. Lichte uren: 9 t/m 15 u lokaal (zeven uren; om 16 u staat de zon midden in het uur op −0,86°, net onder de grens).

| Uur (lokaal) | N | SQ | RH (mm) | k_sat | k_knmi | Bewolking HARMONIE (glad) | k_model | Icoon HARMONIE | Icoon ECMWF | Waargenomen | ✓/✗ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 9 u | 8 | 0 | spoor | 0,90 | 0,42 | 65 (laag 65; ongeglad 83) | – (zon < 6°) | half bewolkt | half bewolkt | bewolkt | ✗ / ✗ |
| 10 u | 8 | 0 | spoor | 0,41 | 0,43 | 21 (laag 21; ongeglad 0) | 1,01 | zonnig | half bewolkt | bewolkt | ✗ / ✗ |
| 11 u | 8 | 0 | spoor | 0,55 | 0,46 | 1 | 0,95 | zonnig | half bewolkt | bewolkt | ✗ / ✗ |
| 12 u | 8 | 2 | spoor | 0,50 | 0,56 | 24 (laag 2, hoog 23; ongeglad 3) | 0,88 | zonnig | dunne bewolking | bewolkt | ✗ / ✗ |
| 13 u | 8 | 0 | spoor | 0,24 | 0,38 | 67 (laag 1, hoog 67; ongeglad 90) | 0,95 | dunne bewolking (oud half bewolkt) | bewolkt (oud dunne bewolking) | bewolkt | ✗ / ✓ (oud ✗) |
| 14 u | 8 | 0 | spoor | 0,25 | 0,38 | 80 (laag 0, hoog 80) | 0,99 | dunne bewolking (oud half bewolkt) | bewolkt | bewolkt | ✗ / ✓ |
| 15 u | 8 | 0 | 0 | 0,49 | 0,37 | 73 (laag 0, hoog 73; ongeglad 56) | – (zon < 6°) | dunne bewolking | bewolkt | bewolkt | ✗ / ✓ |

- De hele dag 8 achtsten, met sporen neerslag tot en met 14 u en alleen om 12 u 0,2 uur zon (k_knmi 0,37–0,56). HARMONIE zag het lage dek na 9 u verdwijnen (laag 65 → 21 → 1 %) en had van 10 t/m 12 u een vrijwel heldere hemel, daarna alleen hoge bewolking (67–80 %) met bijna alle zon erdoorheen (k_model 0,95–0,99, waar Schiphol 0,38 mat). Het ensemble had wel lage en middelbare lagen (mediaan laag 43–68 %, midden 18–34 %), maar gaf met een mediaan-k van 0,80 dalend naar 0,66 te veel zon. Om 9 u, bij een zon onder 4°, is k_sat (0,90) weinig waard.
- **Dagicoon:** waargenomen bewolkt (zeven uren bewolkt, score 1,00). HARMONIE half bewolkt ✗, nieuw en oud (nieuw: drie uren zonnig, één half bewolkt, drie dunne bewolking, score 0,29). ECMWF bewolkt ✓, nieuw en oud (nieuw: 34 leden bewolkt, 15 half bewolkt, 2 dunne bewolking; oud: 30 bewolkt, 14 half bewolkt, 7 dunne bewolking).
- **Overeenstemming per uur** (geen regenuren in het model): HARMONIE nieuw 0 van 7, oud 0 van 7 (twee uren verschillen: 13 en 14 u, nieuw dunne bewolking en oud half bewolkt, allebei fout). ECMWF nieuw 3 van 7, oud 2 van 7 (13 u, mediaan-k 0,67: nieuw bewolkt en goed, oud dunne bewolking en fout).
- **Bewolkingsklasse (30/70) los van de zon:** HARMONIE 5 van 7 uren verkeerd (9 t/m 13 u), ECMWF 3 van 7 (9 t/m 11 u).
- **Gevoeligheid:** drie uren met alleen hoge bewolking (≥ 30 %) bij HARMONIE (13 t/m 15 u: hoog 67, 80 en 73 %; k_model 0,95, 0,99 en geen), alle drie werkelijk bewolkt. VEIL_HIGH 30, 40 en 50 en VEIL_SUN 0,55, 0,60 en 0,65 geven alle drie steeds dunne bewolking; elke combinatie geeft HARMONIE 0/7 en ECMWF 3/7. Geen THIN_SUN-uur bij HARMONIE. Bij het ensemble geeft ondergrens 0,60 2 van 7, en 0,65, 0,70 en 0,75 3 van 7; de bovengrens maakt niets uit.
- **Wat opviel:** geen sluierdag, maar HARMONIE maakte er na de middag wel een van, net als op 20 december. Het model miste het lage dek; geen grens van de icoonregel had een van de zeven uren goed gemaakt.

## Lopende stand

- Gecheckte dagen: 16 (3 t/m 18 nov) · lichte uren: 144 · uren waarin de THIN_SUN-regel bij HARMONIE meedeed (bewolking ≥ 70 %, zon > 6°): 41.
- Overeenstemming per uur tot nu toe: HARMONIE 60/133 (45 %; de regenuren van 3, 16, 17 en 18 nov niet geteld) · ECMWF 54/91 (59 %; 4 nov niet beschikbaar, de 44 regenuren van 8, 12, 13, 15, 16, 17 en 18 nov niet geteld; als fout geteld 54/135, 40 %). Dagicoon met de regel van versie 34 (bewolkingsscore, zie hieronder): HARMONIE 10/16, ECMWF ongeveer 6/15. Met de oude mediaan: HARMONIE 8/16, ECMWF 6/15 (17 nov beide regen tegen waargenomen bewolkt, bij 11,9 mm; 18 nov ECMWF regen bij 1,0 mm; met 17 nov als goed geteld 9/16 en 7/15).
- Bewolkingsklasse (30/70) verkeerd: HARMONIE 58/144 uren, ECMWF 47/135.
- Overeenstemming per THIN_SUN-paar (HARMONIE, opgeteld over de 41 THIN_SUN-uren; 18 nov voegde zes uren toe, alle zes bewolkt, met k_model 0,24, 0,67, 0,60 (net onder), 0,75, 0,19 en 0,51; 17 nov voegde twee uren toe die voor elk paar goed zijn (k_model 0,12 bewolkt en 0,72 dunne bewolking); 16 nov voegde er geen toe; 15 nov voegde zeven uren toe, alle zeven bewolkt, met k_model 0,50, 0,62, 0,79, 0,82, 0,44, 0,11 en 0,10; 14 nov voegde vier uren toe die voor elk paar fout zijn (k_model 0,94–1,02 onder een sluier, één keer bij 2 achtsten); 12 nov voegde er geen toe, 13 nov één uur dat voor elk paar fout is (k_model 0,33 onder een laag dek waar de zon doorheen scheen): 6 nov twee uren met k_model 0,92–0,94 die voor elk paar 1/2 tellen; 4 nov k_model 0,80, 0,85 en 0,64, alle drie dunne bewolking; 7 nov k_model 0,64 bewolkt, 0,66 dunne bewolking en 0,57 bewolkt; 8 nov k_model 0,33, 0,46 en 0,62, alle drie bewolkt; 9 nov k_model 0,46 onder een dek dat al was opgebroken, voor elk paar fout; 10 nov k_model 1,00 en 0,97 onder een sluier, voor elk paar fout; 11 nov k_model 0,22, 0,89, 0,36, 0,43, 0,63, 0,55 en 0,87, alle zeven bewolkt):

  | Ondergrens \ bovengrens | 0,80 | 0,85 | 0,90 |
  |---|---|---|---|
  | 0,50 | 15/41 | 16/41 | 17/41 |
  | 0,55 | 18/41 | 19/41 | 20/41 |
  | 0,60 (huidig) | 20/41 | **21/41 (huidig)** | 22/41 |
  | 0,65 | 23/41 | 24/41 | **25/41** |
  | 0,70 | 23/41 | 24/41 | **25/41** |

  ECMWF (mediaan van de leden, getoetste lichte uren van 3 en 5 t/m 18 nov; de bovengrens maakte alleen op 10 nov verschil; 15 nov telde voor elk paar 4 van 8, 16 nov 0 van 1, 17 en 18 nov 0 van 0): met bovengrens 0,85 of 0,90 ondergrens 0,50 53/91, 0,55 53/91, 0,60–0,65 54/91, 0,70 55/91; met bovengrens 0,80 één uur meer bij ondergrens ≥ 0,55 (54, 54, 55 en 56 van 91). De verschillen zijn 1–3 uren; 7 en 11 nov wijzen naar een ondergrens van minstens 0,60, 10 en 13 nov naar een lagere.
- IJkpunt heldere hemel (5, 6, 9, 10 en 12 nov): k_model ≈ 0,94–1,03, k_sat ≈ 0,85–1,0, k_knmi ≈ 0,9–1,0 rond het middaguur.

### Sinds versie 37 (dagen vanaf 19 november 2026)

Dagen waarop de regels van versie 37 niet zijn afgesteld; nieuw = de app zoals hij nu is (versie 37, sinds versie 39 met de mistregel), oud = versie 36. Bijgewerkt op 24 december 2026.

- Dagen: 33 (19 nov t/m 21 dec) · lichte uren: 261 · sluierdagen: 4 (25, 26 en 28 nov en 1 dec; 28 nov een dikke sluier die de maat voor de helft bewolkt noemt, 1 dec een halve sluierdag: vijf van de negen uren dunne bewolking, dagklasse bewolkt).

| | Uren goed, nieuw | Uren goed, oud | Dagen goed, nieuw | Dagen goed, oud |
|---|---|---|---|---|
| HARMONIE | 115/211 | 105/211 | 20/33 | 21/33 |
| ECMWF | 143/209 | 118/209 | 21/33 | 17/33 |

- Regenuren van het model niet geteld (HARMONIE 6 op 19 nov, 3 op 21 nov, 1 op 26 nov, 7 op 29 nov, 3 op 3 dec, 1 op 6 dec, 1 op 9 dec, 4 op 10 dec, 3 op 11 dec, 1 op 12 dec, 7 op 14 dec, 1 op 16 dec, 2 op 18 dec, 5 op 19 dec en 1 op 20 dec; ECMWF 9 op 19 nov, 2 op 20 nov, 6 op 21 nov, 8 op 29 nov, 1 op 3 dec, 1 op 9 dec, 7 op 10 dec, 7 op 11 dec, 7 op 14 dec en 4 op 19 dec), en net zo de mist-uren van HARMONIE (4 op 30 nov), voor nieuw en oud. De regendagen in de dagscore (19 en 29 nov en 10 dec beide modellen, 21 nov en 9 dec ECMWF, telkens regen tegen waargenomen bewolkt, bij 3,7, 5,4, 3,5, 1,6 en 0,8 mm overdag) tellen als fout; telt men ze als goed, dan HARMONIE 23/33 nieuw en 24/33 oud, ECMWF 26/33 nieuw en 22/33 oud. 11 dec (ECMWF regen tegen waargenomen half bewolkt, bij 0,8 mm in één van de zeven lichte uren) en 14 dec (beide modellen regen tegen waargenomen bewolkt, bij motregen van hooguit 0,4 mm, 0,1 mm in één van de zeven uren) en 19 dec (beide modellen regen tegen waargenomen bewolkt, bij 1,0 mm in drie van de zeven uren) tellen hierin ook als fout: dat waren geen regendagen. 10 dec was met de eigen regenregel van de app (regen in minstens de helft van de lichte uren) een regendag; 9 dec niet (regen in twee van de zeven uren).
- 21 dec (grijze dag onder een dicht dek met sporen neerslag, geen sluier): HARMONIE 0/7 nieuw en oud, ECMWF 3/7 nieuw en 2/7 oud, dagicoon waargenomen bewolkt, HARMONIE half bewolkt ✗ en ECMWF bewolkt ✓ (nieuw en oud). Twee HARMONIE-uren waarin nieuw en oud verschillen (13 en 14 u, sluierregel: dunne bewolking tegen half bewolkt, werkelijk bewolkt, voor beide fout): nu 21, twaalf nieuw goed, twee oud goed, zeven voor beide fout. Bij ECMWF één erbij (13 u, mediaan-k 0,67, nieuw goed door de ondergrens 0,70): nu 40, 29 nieuw goed, vier oud goed, zeven voor beide fout. Geen dagicoon waarin nieuw en oud verschillen (blijft acht). De sluierregel gaf bij HARMONIE drie uren dunne bewolking (13 t/m 15 u), alle drie werkelijk bewolkt: nu 25 uren, twaalf goed. **De laatste acht uren van de sluierregel bij HARMONIE (12, 20 en 21 dec) waren alle acht fout**, maar oud had ze ook alle acht fout, dus het kostte niets tegenover versie 36; het model verzon daar een hoge laag of miste de lage bewolking eronder, en geen VEIL_HIGH uit 30/40/50 of VEIL_SUN uit 0,55/0,60/0,65 had een van de acht goed gemaakt. De stand voor VEIL_HIGH 30 tegen 40 blijft drie uren voor en twee tegen. Geen THIN_SUN-uur erbij bij HARMONIE (blijft 78, ondergrens 0,60 58 goed, 0,65 57, 0,70 58, 0,75 59); bij het ensemble won 0,70 één uur van 0,60 en staat het daar nu acht uren voor. HARMONIE kwam op score 0,29, dus niets voor het punt uit de tussenstand van 16 december. Geen tussenstand: dit is de 33e dag en nieuw is niet slechter dan oud.
- 20 dec (grijze dag onder een dicht dek met sporen neerslag, wat zon na 13 u, geen sluier): HARMONIE 2/6 nieuw en oud, ECMWF 7/7 nieuw en oud, dagicoon waargenomen bewolkt, HARMONIE en ECMWF bewolkt ✓ (nieuw en oud). Eén HARMONIE-uur waarin nieuw en oud verschillen (12 u, sluierregel: dunne bewolking tegen half bewolkt, werkelijk bewolkt, voor beide fout): nu negentien, twaalf nieuw goed, twee oud goed, vijf voor beide fout. ECMWF blijft op 39 (28 nieuw goed), de verschillende dagiconen op acht. De sluierregel gaf bij HARMONIE vier uren dunne bewolking (9 t/m 12 u), alle vier werkelijk bewolkt: nu 22 uren, twaalf goed. In drie van die vier gaf oud ook dunne bewolking, dus het kostte niets tegenover versie 36; geen VEIL_HIGH uit 30/40/50 of VEIL_SUN uit 0,55/0,60/0,65 had een van de vier goed gemaakt, en de stand voor VEIL_HIGH 30 tegen 40 blijft drie uren voor en twee tegen. Eén THIN_SUN-uur erbij bij HARMONIE (k_model 0,51, bewolkt, goed voor elk paar): sinds 19 november 78 THIN_SUN-uren, ondergrens 0,60 58 goed, 0,65 57, 0,70 58, 0,75 59; de bovengrens maakt niets uit, en bij het ensemble maakte de ondergrens deze dag niets uit. HARMONIE kwam op score 0,71, dus niets voor het punt uit de tussenstand van 16 december. Geen tussenstand: dit is de 32e dag en nieuw is niet slechter dan oud.
- 18 dec (droge, grijze dag onder een dicht dek dat om 15 u openbrak, geen sluier; ingehaald op 22 dec): HARMONIE 4/5 nieuw en oud, ECMWF 6/7 nieuw en 1/7 oud, dagicoon waargenomen bewolkt, HARMONIE en ECMWF bewolkt ✓ (nieuw en oud). Bij HARMONIE geen uur waarin nieuw en oud verschillen (blijft achttien, twaalf nieuw goed) en geen uur voor de sluierregel (blijft achttien uren, twaalf goed). Bij ECMWF vijf erbij (10 t/m 14 u, mediaan-k 0,61–0,65, alle vijf nieuw goed door de ondergrens 0,70): nu 39, 28 nieuw goed, vier oud goed, zeven voor beide fout. Geen dagicoon waarin nieuw en oud verschillen (blijft acht). Vier THIN_SUN-uren erbij bij HARMONIE (k_model 0,13–0,41, bewolkt en goed voor elk paar): sinds 19 november 77 THIN_SUN-uren, ondergrens 0,60 57 goed, 0,65 56, 0,70 57, 0,75 58; de bovengrens maakt niets uit. Bij het ensemble won 0,70 vijf uren van 0,60 (0,65 drie); daarmee staat 0,70 daar zeven uren voor op 0,60. HARMONIE kwam op score 1,00 (twee uren regen, vijf bewolkt), dus niets voor het punt uit de tussenstand van 16 december. Geen tussenstand: dit is de 31e dag en nieuw is niet slechter.
- 19 dec (donkere, natte ochtend onder een dicht dek, 1,0 mm, geen sluier): HARMONIE 1/2 nieuw en oud, ECMWF 3/3 nieuw en oud, dagicoon waargenomen bewolkt, beide modellen regen ✗ (nieuw en oud). Geen uur of dagicoon waarin nieuw en oud verschillen en geen uur voor de sluierregel: HARMONIE blijft op achttien verschillende uren (twaalf nieuw goed), ECMWF op 34 (23 nieuw goed), de sluierregel op achttien uren (twaalf goed), de verschillende dagiconen op acht. Eén THIN_SUN-uur erbij bij HARMONIE (k_model 0,21, bewolkt, goed voor elk paar): sinds 19 november 73 THIN_SUN-uren, ondergrens 0,60 53 goed, 0,65 52, 0,70 53, 0,75 54; de bovengrens maakt niets uit. HARMONIE kwam op regen, dus niets voor het punt uit de tussenstand van 16 december.
- 17 dec (grijze ochtend onder een laag dek, vanaf 12 u zon, droog, geen sluier): HARMONIE 4/7 nieuw en oud, ECMWF 3/7 nieuw en 2/7 oud, dagicoon waargenomen half bewolkt, HARMONIE en ECMWF half bewolkt ✓ (nieuw en oud). Bij HARMONIE geen uur waarin nieuw en oud verschillen (blijft achttien, twaalf nieuw goed) en geen uur voor de sluierregel (blijft achttien uren, twaalf goed). Bij ECMWF twee erbij, allebei door de sluierregel bij de leden (11 u nieuw goed, 12 u voor beide fout): nu 34, 23 nieuw goed, vier oud goed, zeven voor beide fout. Geen dagicoon waarin nieuw en oud verschillen (blijft acht). Eén THIN_SUN-uur erbij bij HARMONIE (k_model 0,45, bewolkt, goed voor elk paar): sinds 19 november 72 THIN_SUN-uren, ondergrens 0,60 52 goed, 0,65 51, 0,70 52, 0,75 53; de bovengrens maakt niets uit; bij het ensemble maakte de ondergrens deze dag niets uit. HARMONIE kwam op score 0,50, dus niets voor het punt uit de tussenstand van 16 december.
- 16 dec (dichte, grijze dag, droog, geen sluier): HARMONIE 5/6 nieuw en oud, ECMWF 4/7 nieuw en 3/7 oud, dagicoon waargenomen bewolkt, HARMONIE bewolkt ✓ (nieuw en oud), ECMWF nieuw bewolkt ✓ en oud dunne bewolking ✗. Bij HARMONIE geen uur waarin nieuw en oud verschillen (blijft achttien, twaalf nieuw goed) en geen uur voor de sluierregel (blijft achttien uren, twaalf goed). Bij ECMWF één erbij (13 u, nieuw goed door de ondergrens 0,70): nu 32, 22 nieuw goed. Dagiconen die verschillen: nu acht, vijf nieuw goed (16 dec ECMWF erbij), twee oud goed, één voor beide fout. Vijf THIN_SUN-uren erbij bij HARMONIE (k_model 0,27–0,43 bewolkt en goed voor elk paar; 0,71 bij werkelijk bewolkt, alleen goed bij ondergrens 0,75): sinds 19 november 71 THIN_SUN-uren, ondergrens 0,60 51 goed, 0,65 50, 0,70 51, 0,75 52; de bovengrens maakt niets uit. Bij het ensemble won 0,70 één uur van 0,60 (13 u) en 0,75 nog één (12 u); daarmee staat 0,70 daar twee uren voor op 0,60. HARMONIE kwam op score 0,93, dus niets voor het punt uit de tussenstand van 16 december.
- 15 dec (dichte, donkere dag, droog in de lichte uren, geen sluier): HARMONIE 7/7 nieuw en oud, ECMWF 7/7 nieuw en oud, dagicoon bewolkt ✓ voor beide modellen, nieuw en oud. Geen uur of dagicoon waarin nieuw en oud verschillen en geen uur voor de sluierregel: HARMONIE blijft op achttien verschillende uren (twaalf nieuw goed, twee oud goed, vier voor beide fout), ECMWF op 31 (21 nieuw goed), de sluierregel op achttien uren (twaalf goed), de verschillende dagiconen op zeven. Vijf THIN_SUN-uren erbij (k_model 0,10–0,40, bewolkt en goed voor elk paar): sinds 19 november 66 THIN_SUN-uren, ondergrens 0,60 47 goed, 0,65 46, 0,70–0,75 47; de bovengrens maakt niets uit. Geen modeldag tussen score 0,60 en 0,70, dus niets voor het punt uit de tussenstand van 16 december.
- 14 dec (donkere motregendag onder een dicht dek, geen sluier): HARMONIE 0/0 en ECMWF 0/0 (alle zeven uren regen in beide modellen, nieuw en oud), dagicoon waargenomen bewolkt, beide modellen regen ✗ (nieuw en oud). Geen uur of dagicoon waarin nieuw en oud verschillen, geen uur voor de sluierregel en geen THIN_SUN-uur: de tellingen van 13 dec hieronder (HARMONIE achttien verschillende uren, twaalf nieuw goed; ECMWF 31, 21 nieuw goed; sluierregel achttien uren, twaalf goed; 61 THIN_SUN-uren) blijven staan. Geen modeldag tussen score 0,60 en 0,70, dus niets voor het punt uit de tussenstand van 16 december.
- 12 dec (grijze dag met laag dek en zon door de gaten, geen sluier): HARMONIE 1/6 nieuw en oud, ECMWF 3/7 nieuw en oud, dagicoon waargenomen bewolkt, HARMONIE nieuw half bewolkt ✗ en oud bewolkt ✓, ECMWF bewolkt ✓ (nieuw en oud) · 13 dec (grijze ochtend onder een laag dek, opklaringen na 13 u, geen sluier): HARMONIE 5/7 nieuw en oud, ECMWF 4/7 nieuw en 0/7 oud, dagicoon waargenomen bewolkt, HARMONIE bewolkt ✓ (nieuw en oud), ECMWF nieuw bewolkt ✓ en oud dunne bewolking ✗. Uren waarin nieuw en oud verschillen: bij HARMONIE één erbij (12 dec 15 u, sluierregel zonder k bij hoog 51 %, werkelijk half bewolkt, voor beide fout), nu achttien (twaalf nieuw goed, twee oud goed, vier voor beide fout); bij ECMWF vier erbij (13 dec 10 t/m 13 u, mediaan-k 0,63–0,68, nieuw goed door de ondergrens 0,70), nu 31 (21 nieuw goed, vier oud goed, zes voor beide fout). Sluierregel bij HARMONIE: achttien uren, twaalf goed. VEIL_HIGH 30 tegen 40: 13 dec 15 u (hoog 30 %, dunne bewolking) pleit voor 30, nu drie uren voor en twee tegen. Dagiconen die verschillen: nu zeven, vier nieuw goed (24 nov HARMONIE, 25 en 26 nov en 13 dec ECMWF), twee oud goed (11 en 12 dec HARMONIE) en één voor beide fout. Zeven THIN_SUN-uren erbij bij HARMONIE (12 dec 0,31 goed en 0,80 fout voor elk paar; 13 dec 0,14–0,47, vier goed en één fout voor elk paar): sinds 19 november 61 THIN_SUN-uren, ondergrens 0,60 42 goed, 0,65 41, 0,70–0,75 42; de bovengrens maakt niets uit. Bij het ensemble won ondergrens 0,70 op 13 dec vier uren van 0,60 (0,65 twee); daarmee staat 0,70 daar sinds 19 november één uur voor op 0,60 (vier gewonnen, drie verloren op 30 nov en 1 dec).
- 11 dec (buiige dag, wisselend bewolkt met zon rond het middaguur, geen sluier): HARMONIE 1/4 nieuw en 0/4 oud, ECMWF 0/0 (alle uren regen), dagicoon waargenomen half bewolkt, HARMONIE nieuw bewolkt ✗ en oud half bewolkt ✓, ECMWF regen ✗ (nieuw en oud). Eén HARMONIE-uur waarin nieuw en oud verschillen (14 u, k_model 0,68 onder 74 % bewolking: nieuw bewolkt ✓, oud dunne bewolking ✗): bij HARMONIE nu zeventien verschillende uren (twaalf nieuw goed, twee oud goed, drie voor beide fout); ECMWF blijft op 27, de sluierregel op zeventien uren (twaalf goed). **Het eerste dagicoon sinds 19 november dat oud goed heeft en nieuw niet**, en dat via hetzelfde uur: met 14 u als dunne bewolking had oud twee uren half bewolkt of dunne bewolking en werd de dag half bewolkt; nieuw had er één en kwam met score 0,64 (net onder 0,65) op bewolkt. Oud was dus goed doordat het een uur fout had. Dagiconen die verschillen: nu vijf, drie nieuw goed, één oud goed, één voor beide fout. Eén THIN_SUN-uur erbij (k_model 0,68, bewolkt; goed bij ondergrens 0,70–0,75, fout bij 0,60–0,65): sinds 19 november 54 THIN_SUN-uren, ondergrens 0,60 37 goed, 0,65 36, 0,70–0,75 37; de bovengrens maakt niets uit. Geen reden voor een tussenstand vóór de vijfentwintigste dag: per uur blijft nieuw voorstaan en het verloren dagicoon hangt aan een uur dat nieuw goed had.
- 9 dec (laag dek met zon door de gaten na de middag, geen sluier): HARMONIE 3/6 nieuw en oud, ECMWF 4/6 nieuw en oud, dagicoon HARMONIE bewolkt ✓ en ECMWF regen ✗, nieuw en oud · 10 dec (regendag, 3,5 mm, geen sluier): HARMONIE 1/3 nieuw en oud, ECMWF 0/0 (alle uren regen), dagicoon beide modellen regen ✗ (nieuw en oud; zie hierboven). Op geen van beide dagen een uur of dagicoon waarin nieuw en oud verschillen en geen uur voor de sluierregel: HARMONIE blijft op zestien verschillende uren (elf nieuw goed, twee oud goed, drie voor beide fout), ECMWF op 27, de sluierregel op zeventien uren (twaalf goed). Vijf THIN_SUN-uren erbij (9 dec k_model 0,25, 0,22, 0,19 bewolkt en goed, 0,76 bij werkelijk bewolkt fout voor elk paar; 10 dec 0,23, goed): sinds 19 november 53 THIN_SUN-uren, ondergrens 0,60 37 goed, 0,65–0,75 36; de bovengrens maakt niets uit. HARMONIE verloor de uren weer op een spookopening in het lage dek (9 dec 14 en 15 u, 10 dec 14 en 15 u) en een sprong in de straling onder het dek (9 dec 12 u).
- 8 dec (dichte, donkere dag met nevel, geen sluier, de vijfde op rij): HARMONIE 7/7 nieuw en oud, ECMWF 7/7 nieuw en oud, dagicoon bewolkt ✓ voor beide modellen, nieuw en oud. Geen uur waarin nieuw en oud verschillen en geen uur voor de sluierregel: HARMONIE blijft op zestien verschillende uren (elf nieuw goed, twee oud goed, drie voor beide fout), ECMWF op 27, de sluierregel op zeventien uren (twaalf goed). Vijf THIN_SUN-uren erbij (k_model 0,07–0,55, bewolkt en goed voor elk paar): sinds 19 november 48 THIN_SUN-uren, ondergrens 0,60 33 goed, 0,65–0,75 32; de bovengrens maakt niets uit.
- 7 dec (dichte stratusdag, geen sluier, de vierde op rij): HARMONIE 7/7 nieuw en 6/7 oud, ECMWF 7/7 nieuw en oud, dagicoon bewolkt ✓ voor beide modellen, nieuw en oud. Eén HARMONIE-uur waarin nieuw en oud verschillen (13 u, k_model 0,61 onder 82 % bewolking: nieuw bewolkt ✓, oud dunne bewolking ✗): bij HARMONIE nu zestien uren waarin nieuw en oud verschillen, waarvan elf nieuw goed, twee oud goed en drie voor beide fout; bij ECMWF ongewijzigd 27. De sluierregel gaf nergens dunne bewolking (blijft zeventien uren, twaalf goed); om 14 u had HARMONIE alleen hoge bewolking (89 %) maar hield VEIL_SUN hem tegen (k_model 0,45, werkelijk bewolkt, goed bij elke waarde uit 0,55 / 0,60 / 0,65). Vijf THIN_SUN-uren erbij (k_model 0,29–0,61, alle vijf werkelijk bewolkt; ondergrens 0,60 vier goed, 0,65–0,75 alle vijf): sinds 19 november 43 THIN_SUN-uren, ondergrens 0,60 28 goed, 0,65–0,75 27; de bovengrens maakt niets uit. De voorsprong van de oude ondergrens bij HARMONIE is daarmee van twee uren naar één gegaan.
- 6 dec (dichte stratusdag, geen sluier, de derde op rij): HARMONIE 6/6 nieuw en oud (14 u regen bij 0,1 mm in het model, niet geteld), ECMWF 7/7 nieuw en oud, dagicoon bewolkt ✓ voor beide modellen, nieuw en oud. Geen uur waarin nieuw en oud verschillen en geen uur voor de sluierregel: HARMONIE blijft op vijftien verschillende uren (tien nieuw goed), ECMWF op 27, de sluierregel op zeventien uren (twaalf goed). Vier THIN_SUN-uren erbij (k_model 0,04–0,24, bewolkt en goed voor elk paar): sinds 19 november 38 THIN_SUN-uren, ondergrens 0,60 24 goed, 0,65–0,75 22; de bovengrens maakt niets uit. Na twee dagen met een spookopening in het dek had HARMONIE het hier de hele dag dicht.
- 5 dec (dichte stratusdag, geen sluier, de tweede op rij): HARMONIE 0/7 nieuw en oud, ECMWF 7/7 nieuw en oud, dagicoon HARMONIE zonnig ✗ en ECMWF bewolkt ✓, nieuw en oud. Geen uur waarin nieuw en oud verschillen, geen uur voor de sluierregel en geen THIN_SUN-uur bij HARMONIE: de tellingen hieronder (HARMONIE vijftien verschillende uren, tien nieuw goed; ECMWF 27; sluierregel zeventien uren, twaalf goed; 34 THIN_SUN-uren, ondergrens 0,60 20 goed, 0,65–0,75 18) blijven staan. HARMONIE zag het lage dek de hele dag als open (gladgemaakt 4–67 %, k_model tot 1,01) en had alle zeven uren al bij de bewolkingsklasse fout; geen grens van de icoonregel helpt daartegen.
- 4 dec (dichte stratusdag, geen sluier): HARMONIE 3/8 nieuw en oud, ECMWF 8/8 nieuw en oud, dagicoon bewolkt ✓ voor beide modellen, nieuw en oud. Eén HARMONIE-uur waarin nieuw en oud verschillen (12 u, k_model 0,89: dunne bewolking tegen half bewolkt, werkelijk bewolkt, voor beide fout): bij HARMONIE nu vijftien uren waarin nieuw en oud verschillen, waarvan tien nieuw goed, twee oud goed en drie voor beide fout; bij ECMWF ongewijzigd 27. De sluierregel deed niet mee (sluierregel bij HARMONIE blijft zeventien uren, twaalf goed). Vier THIN_SUN-uren erbij (k_model 0,49 en 0,36 bewolkt en goed; 0,89 en 0,83 bij werkelijk bewolkt, fout voor elk paar): sinds 19 november 34 THIN_SUN-uren, ondergrens 0,60 20 goed, 0,65–0,75 18; de bovengrens maakt niets uit. HARMONIE verloor de uren op een spookopening in het lage dek (9 t/m 11 u, bewolkingsklasse fout) en op sprongen in de straling onder het dek (12 en 14 u).
- 2 dec (dicht en donker, geen sluier): HARMONIE 8/9 nieuw en oud, ECMWF 9/9 nieuw en oud, dagicoon bewolkt ✓ voor beide modellen · 3 dec (motregendag, geen sluier): HARMONIE 5/5 nieuw en oud, ECMWF 7/7 nieuw en oud, dagicoon bewolkt ✓ voor beide modellen. Op geen van beide dagen een uur of dagicoon waarin nieuw en oud verschillen, en geen uur waarop de sluierregel meedeed: de tellingen van de verschillen hieronder (HARMONIE veertien uren, tien nieuw goed; ECMWF 27, zeventien nieuw goed en vier oud goed; sluierregel bij HARMONIE zeventien uren, twaalf goed) blijven zoals ze op 4 december stonden. Elf THIN_SUN-uren erbij (2 dec zeven met k_model 0,05–0,48 bewolkt en goed, plus 11 u met 0,83 bij werkelijk bewolkt, fout voor elk paar; 3 dec vier met 0,08–0,23, bewolkt en goed): sinds 19 november 30 THIN_SUN-uren, ondergrens 0,60 18 goed, 0,65–0,75 16; de bovengrens maakt niets uit.
- 1 dec (halve sluierdag: 8 achtsten, van 11 t/m 15 u zon erdoorheen): HARMONIE 5/9 nieuw en 4/9 oud, ECMWF 3/9 nieuw en 5/9 oud, dagicoon bewolkt ✓ voor beide modellen, nieuw en oud. De sluierregel maakte één HARMONIE-uur goed (11 u); de ondergrens 0,70 kostte twee ECMWF-uren (12 en 15 u, mediaan-k 0,60 en 0,61 onder een dek van middelbare bewolking). Drie THIN_SUN-uren erbij (k_model 0,25 en 0,50 bewolkt, goed; 0,22 bij werkelijk dunne bewolking, fout, voor elk paar gelijk): sinds 19 november 19 THIN_SUN-uren, ondergrens 0,60 8 goed, 0,65–0,75 6.
- Bijgewerkt met 1 dec: bij HARMONIE veertien uren waarin nieuw en oud verschillen, waarvan tien nieuw goed (1 dec 11 u erbij, door de sluierregel), en bij ECMWF 27, waarvan 17 nieuw goed en vier oud goed (1 dec 12 en 15 u erbij, na 30 nov 12 u: alle drie de ondergrens 0,60 tegen 0,70, bij een mediaan-k van 0,60–0,69). Sluierregel bij HARMONIE: zeventien uren, waarvan twaalf goed. Bij het ensemble is de oude ondergrens nu drie uren in twee dagen beter; over alle dertien dagen staat nieuw daar nog dertien uren voor (47 tegen 34), dankzij de sluierregel. Om in de tussenstand na de vijftiende dag te wegen: de ondergrens voor de leden van het ensemble apart bekijken (0,60 of 0,65), los van HARMONIE.
- 30 nov (mist en laag dek, rond het middaguur twee uren een sluier; geen sluierdag): HARMONIE 3/5 nieuw en 1/5 oud (zonder mistregel over alle negen uren 7/9 tegen 4/9), ECMWF 4/9 nieuw en 5/9 oud, dagicoon bewolkt ✓ voor beide modellen, nieuw en oud. De sluierregel maakte twee HARMONIE-uren goed (12 en 13 u); de ondergrens 0,70 kostte één ECMWF-uur (12 u, mediaan-k 0,69) en won er één bij HARMONIE als je de mistregel weglaat (11 u, k_model 0,61, weer onder een laag dek). Eén THIN_SUN-uur erbij (k_model 0,39, bewolkt, goed voor elk paar): sinds 19 november 16 THIN_SUN-uren, ondergrens 0,60 6 goed, 0,65–0,75 4.
- 29 nov (grijze regendag, geen sluier): HARMONIE 2/2 nieuw en oud, ECMWF 1/1 nieuw en oud, dagicoon beide modellen regen ✗ (nieuw en oud), bij 5,4 mm in vijf van de negen lichte uren. Geen uur waarin nieuw en oud verschillen; de mistregel deed overdag niet mee. Eén THIN_SUN-uur erbij (k_model 0,08, bewolkt, goed voor elk paar): sinds 19 november 15 THIN_SUN-uren, ondergrens 0,60 5 goed, 0,65–0,75 3.
- 26 nov (sluierdag): HARMONIE 2/8 nieuw en oud, ECMWF 8/9 nieuw en 3/9 oud, dagicoon HARMONIE bewolkt ✗ (nieuw en oud), ECMWF nieuw dunne bewolking ✓ en oud half bewolkt ✗ · 27 nov: HARMONIE 1/9 nieuw en 2/9 oud, ECMWF 2/9 nieuw en 1/9 oud, dagicoon HARMONIE bewolkt ✗, ECMWF half bewolkt ✓ (nieuw en oud) · 28 nov (dikke sluier): HARMONIE 4/9 nieuw en 2/9 oud, ECMWF 4/9 nieuw en 0/9 oud, dagicoon waargenomen bewolkt, HARMONIE dunne bewolking ✗ (nieuw en oud), ECMWF nieuw dunne bewolking ✗ en oud half bewolkt ✗.
- Sluierdagen: 25 nov en 26 nov vallen bij het ensemble sterk uit voor nieuw (0 → 7 en 3 → 8 uren, beide dagiconen goed); bij HARMONIE alleen 25 nov (1 → 5), want op 26 nov zag HARMONIE een spookdek van lage bewolking in plaats van de sluier. 28 nov: beide modellen 2 en 4 uren beter, dagicoon voor nieuw en oud fout (de maat noemt de dag bewolkt bij k_sat 0,54–0,59 in drie zonnige uren).
- Bijgewerkt met 30 nov: bij HARMONIE dertien uren waarin nieuw en oud verschillen, waarvan negen nieuw goed (er kwamen 30 nov 12 en 13 u bij, beide door de sluierregel), en bij ECMWF 25, waarvan 17 nieuw goed en twee oud goed (30 nov 12 u, ondergrens 0,60 tegen 0,70). Sluierregel bij HARMONIE: zestien uren, waarvan elf goed. De regel hieronder is de stand van 2 december; de regel van 1 dec hierboven die van 4 december.
- Uren waarin nieuw en oud verschillen: bij HARMONIE elf, waarvan zeven nieuw goed (25 nov 9 t/m 12 u, 26 nov 13 u, 28 nov 11 en 12 u, alle zeven door de sluierregel), twee oud goed (26 nov 9 u en 27 nov 10 u, k_model 0,61 en 0,63: de oude ondergrens 0,60 gaf dunne bewolking onder een laag dek dat er niet was) en twee voor beide fout (27 nov 12 u, 28 nov 9 u). Bij ECMWF 24, waarvan 17 nieuw goed, één oud goed (22 nov 8 u) en zes voor beide fout. Dagiconen die verschillen: vier, drie nieuw goed (24 nov HARMONIE, 25 en 26 nov ECMWF) en één voor beide fout (28 nov ECMWF).
- 24 nov: HARMONIE 3/9 nieuw en oud, ECMWF 6/9 nieuw en oud, dagicoon HARMONIE nieuw zonnig ✓ en oud half bewolkt ✗ (gewicht dunne bewolking 0,50 tegen 0,75), ECMWF zonnig ✓ · 25 nov (sluierdag): HARMONIE 5/9 nieuw en 1/9 oud, ECMWF 7/9 nieuw en 0/9 oud, dagicoon HARMONIE half bewolkt ✗ (nieuw en oud), ECMWF nieuw dunne bewolking ✓ en oud half bewolkt ✗.
- Sluierdag 25 nov: de sluierregel maakte vier HARMONIE-uren en zeven ECMWF-uren goed en bedierf er geen. Het dagicoon van HARMONIE bleef half bewolkt omdat de sluier in het model na 11 UTC oploste (vier van de negen uren dunne bewolking, de regel van de helft vraagt er vijf).
- Per dag: 19 nov HARMONIE 1/3 nieuw en oud, ECMWF 0/0, dagicoon beide regen ✗ · 20 nov HARMONIE 3/9 nieuw en oud, ECMWF 1/7 nieuw en oud, dagicoon HARMONIE half bewolkt ✓, ECMWF bewolkt ✗ · 21 nov HARMONIE 2/6 nieuw en oud, ECMWF 0/3 nieuw en oud, dagicoon HARMONIE bewolkt ✓, ECMWF regen ✗ · 22 nov HARMONIE 8/9 nieuw en oud, ECMWF 4/9 nieuw en 5/9 oud, dagicoon HARMONIE zonnig ✓, ECMWF half bewolkt ✗ · 23 nov HARMONIE 6/9 nieuw en oud, ECMWF 7/9 nieuw en oud, dagicoon HARMONIE zonnig ✓, ECMWF half bewolkt ✗.
- (Stand op 27 november, vóór 26–28 nov, en vervangen door de regel hierboven:) uren waarin nieuw en oud verschillen: bij HARMONIE vier (25 nov 9 t/m 12 u, alle vier nieuw goed), bij ECMWF tien (20 nov 13 u: allebei fout; 22 nov 8 u: oud goed, omdat de mediaan van de leden precies op het ene lid met de sluierregel viel; 25 nov 9 t/m 16 u: 9 t/m 15 u nieuw goed, 16 u allebei fout).
- Sluierregel: bij HARMONIE veertien uren waarop hij dunne bewolking gaf (25 nov 9 t/m 12 u, 26 nov 13 u, 28 nov 8 t/m 16 u), waarvan negen goed en vijf fout (28 nov 8, 9, 10, 14 en 16 u, alle vijf onder de dikke sluier die de maat bewolkt noemt). Uren met alleen hoge bewolking tussen 30 en 40 %, die de regel niet raakt: 23 nov 15 u (ongladgemaakt 31 %, werkelijk dunne bewolking) en 25 nov 13 u (30 %, dunne bewolking) pleiten voor VEIL_HIGH 30; 24 nov 16 u (35 %, zonnig) en 26 nov 16 u (31 %, bewolkt) ertegen, en 10 nov wees bij de afstelling op minstens 36 %. VEIL_SUN deed alleen op 28 nov mee, en daar maakt 0,65 één uur fout (15 u, k_model 0,62) zonder er een goed te maken. THIN_SUN-uren (bewolking ≥ 70 %, met k, buiten de sluierregel): 14. Ondergrens 0,60 heeft er 4 goed, 0,65–0,75 2; de bovengrens uit 0,85–0,95 maakt niets uit. Het verschil zit in 26 nov 9 u (0,61) en 27 nov 10 u (0,63), allebei onder een laag dek in HARMONIE dat er niet was (19 nov 0,13 en 0,49 en 26 nov 0,54 en 0,23 bij werkelijk dunne bewolking fout voor elk paar; 21 nov 0,52 en 0,23 bij bewolkt goed; 24 nov 0,78 en 27 nov 0,88 bij zonnig fout; 27 nov 0,44 bij half bewolkt fout; 27 nov 0,53, 0,45 en 0,49 bij dunne bewolking fout).

**Tussenstand na 5 dagen (26 november 2026): houden.**

- **De nieuwe regels zijn nog niet echt getoetst.** In vijf dagen geen sluierdag en bij HARMONIE geen enkel uur waarop de sluierregel, THIN_SUN 0,70/0,90 of de nieuwe dagregel iets veranderde: uren en dagicoon zijn voor nieuw en oud op alle 45 uren gelijk. De vier THIN_SUN-uren lagen ver van elke grens (k_model 0,13–0,52).
- **Niets wijst op slechter.** Het enige verschil in het voordeel van oud is één ECMWF-uur (22 nov 8 u) dat aan één lid van de 51 hing; het andere verschil (20 nov 13 u) was voor beide fout. Een grens bijstellen of teruggaan heeft op deze dagen geen grond.
- **Waar het wel misgaat zit buiten de regels van versie 37:** HARMONIE miste lage en dunne lagen in losse uren (bewolkingsklasse 3–6 van 9 verkeerd op 20, 21 en 23 nov), en het ensemble had vijf dagen op rij het dagicoon fout, door regen op droge of bijna droge dagen (19 en 21 nov) en een te volle lucht op heldere dagen (20, 22 en 23 nov). Daar helpt geen grens van de icoonregel tegen.
- **Vervolg:** doorgaan tot er sluierdagen bij zijn gekomen; pas dan zegt de vergelijking iets over VEIL_HIGH 40, VEIL_SUN 0,60 en de regel van de helft. Volgende tussenstand na de tiende dag, of eerder bij de eerste sluierdag.

**Tussenstand na 7 dagen, eerste sluierdag (27 november 2026): houden.**

- **De eerste sluierdag na de afstelling valt duidelijk uit voor versie 37.** Op 25 november maakte de sluierregel bij HARMONIE vier uren goed (1 → 5 van 9) en bij het ensemble zeven (0 → 7 van 9, en het dagicoon goed), zonder één uur te bederven. Sinds 19 november staat nieuw nu op 28/54 tegen 24/54 uren (HARMONIE) en 25/46 tegen 19/46 (ECMWF), en op 5/7 tegen 4/7 en 2/7 tegen 1/7 dagen. Van de uren waarop nieuw en oud verschillen, is er maar één in het voordeel van oud (22 nov 8 u, ECMWF, één lid); twee zijn voor allebei fout, de rest is voor nieuw.
- **Ook de dagregel won een dag op een gewone dag:** 24 november werd voor HARMONIE zonnig in plaats van half bewolkt, doordat dunne bewolking nu 0,50 telt.
- **VEIL_HIGH 30 in plaats van 40 is het enige om in de gaten te houden.** Op 25 november had 13 u (hoog precies 30 %) met 30 ook het dagicoon van HARMONIE goed gemaakt, en 23 nov 15 u wees ongladgemaakt dezelfde kant op; 24 nov 16 u (35 % bij een heldere hemel) was met 30 fout gebleven, en 10 november wees bij de afstelling op minstens 36 %. Eén sluierdag is te weinig om de grens te verschuiven. VEIL_SUN 0,60 en THIN_SUN 0,70/0,90 werden niet geraakt.
- **Volgende tussenstand na de tiende dag**, of eerder bij een tweede sluierdag.

**Tussenstand na 10 dagen, drie sluierdagen (30 november 2026): houden.**

- **Versie 37 blijft beter, en het verschil groeit.** Sinds 19 november staat nieuw op 35/80 tegen 30/80 uren (HARMONIE) en 39/73 tegen 23/73 (ECMWF), en op 5/10 tegen 4/10 en 4/10 tegen 2/10 dagen. De winst komt bijna helemaal van de sluierregel: zeven HARMONIE-uren en zeventien ECMWF-uren, op de drie sluierdagen. Bij het ensemble werkt hij het best: dat ziet een sluier vrijwel altijd als alleen hoge bewolking, en op 25 en 26 november maakte de regel daar van een half bewolkt dagicoon het goede dunne.
- **Voor het eerst iets in het voordeel van de oude regels: de ondergrens van THIN_SUN.** Op 26 en 27 november gaf de oude ondergrens 0,60 een HARMONIE-uur goed dat 0,70 bewolkt noemt (k_model 0,61 en 0,63). Sinds 19 november heeft 0,60 er 4 van de 14 THIN_SUN-uren goed en 0,70 2. Maar beide uren lagen onder een dicht laag dek in HARMONIE dat er niet was (de waarnemer zag een sluier of een open lucht met volle zon), dus dat oud goed was, was geluk. En 3 t/m 18 november wezen de andere kant op (0,70/0,90 25/41 tegen 0,60/0,85 21/41). Opgeteld staat 0,70 nog één à twee uren voor. Geen reden om de grens te verschuiven; wel blijven tellen.
- **De sluierregel bedierf vijf uren op 28 november, maar daar zit het in de maat.** Bij een dikke sluier (8 achtsten, tot 14 u bijna doorlopend zon op Schiphol, satelliet 0,54–0,59 in drie uren) noemt de maat de helft van de uren bewolkt. Geen VEIL_HIGH of VEIL_SUN in de buurt van de huidige waarden onderscheidt die uren: k_model was 0,66–0,85, tegen 0,62–0,98 in de goede uren. Met een satellietgrens van 0,55 in de maat was 28 november een dunne-bewolkingsdag geweest, met het dagicoon van beide modellen goed. Dat is een vraag over de maat, niet over de app.
- **VEIL_HIGH 40 houden.** Het staat twee uren voor 30 tegen twee ertegen (23 en 25 nov tegen 24 en 26 nov), plus 10 november bij de afstelling.
- **Waar HARMONIE het meeste verliest, zit buiten de icoonregels.** Op 26 en 27 november zag het model van 's ochtends tot 's middags een dicht dek van lage bewolking terwijl het open of alleen dun bewolkt was (bewolkt dagicoon op een dunne en een half bewolkte dag). Na 24 november (spookdek 's ochtends) de derde dag in een week met verzonnen lage bewolking.
- **Volgende tussenstand na de vijftiende dag**, of eerder als de oude ondergrens 0,60 er nog een paar uren bij wint.

**Tussenstand na 15 dagen, vier sluierdagen (6 december 2026): houden.**

- **Versie 37 blijft beter, bij beide modellen.** Sinds 19 november staat nieuw op 58/110 tegen 50/110 uren (HARMONIE) en 63/108 tegen 50/108 (ECMWF), en op 9/15 tegen 8/15 en 8/15 tegen 6/15 dagen. Geen enkel dagicoon is door de nieuwe regels slechter geworden: van de vier die verschillen zijn er drie nieuw goed en één voor beide fout.
- **De winst is de sluierregel, en die zit op de sluierdagen.** Bij HARMONIE gaf hij zeventien keer dunne bewolking, waarvan twaalf goed; de vijf fouten vallen alle vijf op 28 november, onder de dikke sluier die de maat bewolkt noemt. Op de elf dagen zonder sluier veranderde de regel bijna niets, en op de vier dichte of natte dagen (21 en 29 november, 2 en 3 december) helemaal niets: daar geven nieuw en oud hetzelfde.
- **De ondergrens van THIN_SUN is het enige punt waar oud voorstaat, en het is klein.** Over de 30 THIN_SUN-uren van HARMONIE sinds 19 november heeft ondergrens 0,60 er 18 goed en 0,70 16; de twee uren verschil (26 nov 9 u en 27 nov 10 u, k_model 0,61 en 0,63) lagen onder een laag dek in het model dat er niet was. De afstelling van 3 t/m 18 november wees vier uren de andere kant op (25/41 tegen 21/41). Opgeteld staat 0,70 dus nog twee uren voor: houden.
- **Bij het ensemble kostte 0,70 drie uren in twee dagen** (30 nov 12 u, 1 dec 12 en 15 u, mediaan-k 0,60–0,69 onder een dek van lage of middelbare bewolking waar de zon doorheen scheen). 2 en 3 december voegden daar niets aan toe: de mediaan-k bleef onder 0,50 en elke ondergrens gaf hetzelfde. Drie uren uit één weersituatie is te weinig voor een eigen ondergrens voor de leden; over alle vijftien dagen staat nieuw bij het ensemble dertien uren voor. Blijven tellen, en pas wegen als er uren bij komen op dagen die er niet op lijken.
- **VEIL_HIGH 40 en VEIL_SUN 0,60 houden.** Sinds de tussenstand van 30 november deed de sluierregel bij HARMONIE op drie uren mee (30 nov 12 en 13 u, 1 dec 11 u), alle drie goed bij elke waarde uit 30 / 40 / 50 en 0,55 / 0,60 / 0,65. De stand voor VEIL_HIGH 30 blijft twee uren voor en twee tegen.
- **Wat de vergelijking niet meer dekt:** sinds versie 53 (3 december) haalt de app HARMONIE en het ECMWF-ensemble van de eigen server; deze check rekent nog met dezelfde modellen via Open-Meteo. De regels zijn dezelfde, de getallen per uur kunnen iets verschillen (andere run, 50 in plaats van 51 leden). Voor de vraag of versie 37 beter is dan versie 36 maakt dat weinig uit; voor de vraag of het icoon in de app klopte wel.
- **Volgende tussenstand na de twintigste dag**, of eerder bij een nieuwe sluierdag waarop oud wint.

**Tussenstand na 20 dagen, vier sluierdagen (11 december 2026): houden.**

- **Versie 37 blijft beter, bij beide modellen.** Sinds 19 november staat nieuw op 81/145 tegen 72/145 uren (HARMONIE) en 99/144 tegen 86/144 (ECMWF), en op 13/20 tegen 12/20 en 13/20 tegen 11/20 dagen. Nog steeds is geen enkel dagicoon door de nieuwe regels slechter geworden.
- **De laatste vijf dagen (4 t/m 8 december) toetsten de sluierregel niet.** Het waren vijf dichte, donkere dagen op rij (8 achtsten, geen minuut zon), zonder één uur waarop de sluierregel dunne bewolking gaf. Bij het ensemble gaven nieuw en oud op alle 36 uren hetzelfde (36 van 36 goed). De sluierregel staat bij HARMONIE nog op zeventien uren, twaalf goed, en de stand voor VEIL_HIGH 30 tegen 40 op twee uren voor en twee tegen: houden. Op 7 december hield VEIL_SUN de regel terecht tegen (14 u, alleen hoge bewolking maar k_model 0,45).
- **De ondergrens van THIN_SUN kreeg op deze dagen wel werk, en 0,70 liep een uur in.** Er kwamen 18 THIN_SUN-uren bij HARMONIE bij; de ondergrenzen verschilden op één ervan (7 dec 13 u, k_model 0,61 onder een echt dicht dek), en dat won 0,70. Sinds 19 november heeft ondergrens 0,60 er 33 van de 48 goed en 0,70 32; met de vier uren van de afstelling (25/41 tegen 21/41) staat 0,70 opgeteld drie uren voor. De bovengrens maakte sinds 19 november nergens verschil.
- **Bij het ensemble kwam er niets bij over de ondergrens.** De drie uren die 0,70 daar kostte (30 nov en 1 dec) blijven de enige; op de vijf dichte dagen gaven 0,60 en 0,70 op elk uur hetzelfde. Geen grond voor een eigen ondergrens voor de leden.
- **Waar HARMONIE uren verliest, zit buiten de icoonregels:** op 4 en 5 december een spookopening in het lage dek (5 december 0 van 7 uren en het dagicoon zonnig op een dichte dag) en sprongen in de straling onder het dek. Op 6, 7 en 8 december had het model het dek dicht en klopten 20 van de 20 getoetste uren.
- **Wat nog ontbreekt:** een sluierdag in december (lage zon: in de randuren is er geen k en beslist de sluierregel zonder zon-eis) en heldere dagen; de laatste dag met zon was 1 december.
- **Volgende tussenstand na de vijfentwintigste dag**, of eerder bij een nieuwe sluierdag waarop oud wint.

**Tussenstand na 25 dagen, vier sluierdagen (16 december 2026): houden, met één punt om te volgen (het dagicoon rond score 0,65).**

- **Per uur blijft versie 37 duidelijk beter, bij beide modellen.** Sinds 19 november staat nieuw op 92/171 tegen 82/171 uren (HARMONIE) en 110/164 tegen 93/164 (ECMWF). Van de uren waarin nieuw en oud verschillen, zijn er bij HARMONIE twaalf nieuw goed en twee oud goed, bij het ensemble 21 tegen vier.
- **Bij het dagicoon van HARMONIE staat oud voor het eerst voor: 16/25 tegen 15/25** (bij het ensemble 15/25 nieuw tegen 12/25 oud). Het verschil zit in 11 en 12 december, twee dagen waarop het model op een score van 0,64 uitkwam, net onder DAY_CLOUDY 0,65, met minstens twee uren half bewolkt of dunne bewolking, dus half bewolkt; de waarneming was half bewolkt (11 dec) en bewolkt (12 dec). Op 11 december won oud via een uur dat het fout had (THIN_SUN 0,60 tegen 0,70), op 12 december via het gewicht van dunne bewolking (0,75 tegen 0,50). Twee dagen, twee verschillende oorzaken, en op 11 december was oud goed om de verkeerde reden. Het gewicht 0,50 was bij de afstelling nodig voor 6 november, en won 24 november (zonnig in plaats van half bewolkt). Geen grond om DAY_COVER.thin of DAY_CLOUDY te verschuiven; wel bijhouden hoe vaak een modeldag tussen 0,60 en 0,70 uitkomt en wat hij dan was.
- **De ondergrens 0,70 van THIN_SUN staat nu bij beide modellen voor of gelijk.** Bij HARMONIE geven 0,60 en 0,70 over 61 uren allebei 42 goed (0,65 41); met de afstelling van 3 t/m 18 november erbij staat 0,70 vier uren voor. Bij het ensemble maakte 13 december met vier uren goed wat 30 november en 1 december kostten: 0,70 staat nu één uur voor. De vraag uit de tussenstand van 6 december (een eigen ondergrens voor de leden) is daarmee van tafel.
- **VEIL_HIGH 40 houden, maar 30 komt dichterbij:** drie uren voor 30 (23 nov, 25 nov, 13 dec 15 u) tegen twee ertegen (24 en 26 nov), plus 10 november bij de afstelling ertegen. Alle drie de uren voor 30 hadden hoog 30–31 %; nog een paar zulke uren en het is het wegen waard. De sluierregel zelf: achttien uren bij HARMONIE, twaalf goed; de nieuwe fout (12 dec 15 u) zat in een hoge laag die het model verzon bij een lage zon, en elke VEIL_HIGH tot 50 had hem gegeven.
- **Nog steeds geen nieuwe sluierdag** sinds 1 december; wat de sluierregel en de regel van de helft op een decembersluier doen, is dus nog niet getoetst.
- **Volgende tussenstand na de dertigste dag**, of eerder als HARMONIE nog een dagicoon verliest op een score tussen 0,60 en 0,70.

**Tussenstand na 30 dagen, vier sluierdagen (21 december 2026): houden.**

- **Per uur blijft versie 37 duidelijk beter, bij beide modellen.** Sinds 19 november staat nieuw op 109/193 tegen 99/193 uren (HARMONIE) en 127/188 tegen 108/188 (ECMWF). Van de uren waarin nieuw en oud verschillen, zijn er bij HARMONIE twaalf nieuw goed en twee oud goed (vier voor beide fout), bij het ensemble 23 tegen vier (zeven voor beide fout). De vijf dagen sinds de vorige tussenstand (14, 15, 16, 17 en 19 december) voegden bij HARMONIE geen enkel verschil toe; bij het ensemble drie, twee nieuw goed.
- **Dagicoon: HARMONIE 18/30 nieuw tegen 19/30 oud, ECMWF 18/30 tegen 14/30.** Het ene dagicoon dat HARMONIE met oud meer goed heeft, blijft het verschil van 11 en 12 december (twee goed voor oud, één voor nieuw op 24 november). Sinds 16 december kwam geen modeldag tussen score 0,60 en 0,70 uit (16 dec 0,93, 17 dec 0,50, 19 dec regen), dus over DAY_CLOUDY 0,65 en het gewicht 0,50 van dunne bewolking is niets nieuws te zeggen. Bij het ensemble won nieuw er één bij (16 dec).
- **THIN_SUN 0,70/0,90 houden.** Over 73 uren bij HARMONIE geven ondergrens 0,60 en 0,70 allebei 53 goed (0,75 54); met de afstelling van 3 t/m 18 november erbij staat 0,70 vier uren voor. Bij het ensemble staat 0,70 twee uren voor op 0,60. De bovengrens maakte sinds 19 november nergens verschil.
- **VEIL_HIGH 40 en VEIL_SUN 0,60 houden.** Sinds de vorige tussenstand geen enkel uur met alleen hoge bewolking bij HARMONIE; de stand voor 30 blijft drie uren voor en twee ertegen, plus 10 november bij de afstelling ertegen.
- **Wat de laatste weken het meest kost, zit buiten de regels van versie 37:** regen in het dagicoon op dagen die geen regendag waren (11, 14 en 19 december: 0,8, 0,4 en 1,0 mm), en bij HARMONIE openingen in een laag dek die er niet waren. Daar helpt geen grens van de icoonregel tegen; het is de regenregel van het dagicoon (regen bij minstens de helft van de uren met ≥ 0,1 mm in het model) die op zulke dagen te snel regen geeft. Om te volgen, niet om nu aan te passen: telkens was het ook in werkelijkheid een natte ochtend.
- **Nog steeds geen nieuwe sluierdag** sinds 1 december. Volgende tussenstand na de vijfendertigste dag, of eerder bij een sluierdag waarop oud wint of een HARMONIE-dag tussen score 0,60 en 0,70.

### Dagicoon opnieuw berekend met de regel van versie 34 (21 november 2026)

Sinds versie 34 (16 november) maakt de app het dagicoontje niet meer met de mediaan van de lichte uren, maar met een bewolkingsscore (`dayKindOf`, zie README "Versie 34"). De uuricoontjes zijn niet veranderd, dus alles hierboven over uren en THIN_SUN blijft gelden. Alleen de dagicoontjes zijn opnieuw berekend, uit de uuricoontjes in de tabellen. De waargenomen dagklasse gaat nu ook met `dayKindOf` over de waargenomen uurklassen, zodat model en waarneming dezelfde maat krijgen.

| Dag | Waargenomen (oud → v34) | HARMONIE (oud → v34) | v34 ✓/✗ | ECMWF v34 (benadering) |
|---|---|---|---|---|
| 3 nov | bewolkt | zonnig → half bewolkt | ✗ | bewolkt ✓ |
| 4 nov | dunne bewolking → half bewolkt | half bewolkt | ✓ (was ✗) | – |
| 5 nov | zonnig | zonnig | ✓ | zonnig ✓ |
| 6 nov | zonnig | zonnig | ✓ | zonnig ✓ |
| 7 nov | bewolkt | dunne bewolking → bewolkt | ✓ (was ✗) | dunne bewolking ✗ |
| 8 nov | bewolkt | half bewolkt | ✗ | regen ✗ |
| 9 nov | zonnig | zonnig | ✓ | zonnig ✓ |
| 10 nov | half bewolkt | half bewolkt | ✓ | bewolkt ✗ |
| 11 nov | bewolkt | bewolkt | ✓ | bewolkt ✓ |
| 12 nov | dunne bewolking → bewolkt | zonnig | ✗ | regen ✗ |
| 13 nov | half bewolkt | half bewolkt | ✓ | regen ✗ |
| 14 nov | dunne bewolking | half bewolkt | ✗ | zonnig ✗ |
| 15 nov | bewolkt | bewolkt | ✓ | bewolkt ✓ |
| 16 nov | bewolkt | half bewolkt | ✗ | regen ✗ |
| 17 nov | bewolkt | regen | ✗ (regen verdedigbaar bij 11,9 mm) | regen ✗ |
| 18 nov | bewolkt | bewolkt | ✓ | regen ✗ |

- **HARMONIE: 10 van 16 dagen goed met de nieuwe regel, tegen 8 van 16 met de mediaan** (11 van 16 als 17 nov goed telt). Beide winsten (4 en 7 nov) komen doordat de nieuwe regel geen dunne bewolking meer verzint als gemiddelde van zon en bewolkt. 3 nov blijft fout maar komt een klasse dichterbij (half bewolkt in plaats van zonnig).
- **ECMWF: 6 van 15, gelijk aan de oude score.** Dit is een benadering: de app rekent per lid een dagicoon en neemt daarvan het middelste (`middleKind`), terwijl hier alleen de mediaan per uur uit het logboek beschikbaar was. De vijf fouten met regen (8, 12, 13, 16 en 18 nov) blijven. Daar ligt het aan de neerslag, niet aan de dagregel.
- **Let op bij sluierdagen:** op 4 nov waren 6 van de 9 uren dunne bewolking en de andere 3 zonnig of half bewolkt. Dat geeft een score van 61 %, onder de 65 % voor bewolkt, dus wordt de dag half bewolkt en geen dunne bewolking. Hier zitten model en waarneming allebei op half bewolkt, dus de dag telt als goed. Toch toont de app op zo'n dag een half bewolkt icoon onder een gesloten sluier. Dunne bewolking als dagicoon vraagt nu een score van minstens 65 % én meer dunne uren dan bewolkte en regenuren samen.
- De taak `regen-iconen-check` rekent vanaf 22 november het dagicoon met deze regel (per ECMWF-lid, daarna het middelste lid).

### Sluierdagen: lagenregel en dagregel doorgerekend op alle 16 dagen (21 november 2026)

Vraag van Ima: het dagicoontje van versie 34 werkt goed, behalve op sluierdagen. Doorgerekend met de HARMONIE-uren van 2 t/m 19 november (Open-Meteo, opnieuw opgehaald) en de formules uit app.js zelf (zonshoogte, heldere hemel, gladmaken, `forecastKind`, `dayKindOf`). Die herberekening geeft op alle 144 uren hetzelfde uuricoon als de tabellen hierboven (60/133 uren goed).

**Maat voor de dag.** Wat de dag was: de waargenomen uurklassen met de dagregel van versie 34 plus "dunne bewolking in minstens de helft van de lichte uren → dunne bewolking". Dat maakt 4 en 14 november dunne bewolking, de andere dagen blijven zoals in de tabel van versie 34. Tegen die maat heeft de app nu 9 van 16 dagen goed (4 en 14 november fout).

**De combinatie die het best uitkomt**

- Per uur, lagenregel: laag < 30 % en midden < 30 % en hoog ≥ 40 % → dunne bewolking, als de zon van het model minstens 0,60 van een heldere hemel is (of de zon te laag staat om dat te zeggen).
- Per uur, de rest: `THIN_SUN = [0.70, 0.90]`.
- Per dag: dunne bewolking in minstens de helft van de lichte uren → dunne bewolking; een uur dunne bewolking telt in de score als 50 % (was 75 %); een bewolkte dag wordt alleen dunne bewolking bij minstens twee keer zoveel dunne als bewolkte en regenuren (was: meer).

| | Uren goed (van 133) | Dagen goed (van 16) | Sluierdagen 4, 6, 7, 10, 14 nov |
|---|---|---|---|
| App nu | 60 | 9 | ✗ ✓ ✓ ✓ ✗ |
| Alleen THIN_SUN 0,65/0,90 | 63 | 9 | ✗ ✓ ✓ ✓ ✗ |
| Combinatie | 77 | 11 | ✓ ✓ ✓ ✓ ✓ |

- **De lagenregel verandert op de elf andere dagen geen enkel uur** (ook niet met hoog ≥ 30 %): uren met alleen hoge bewolking kwamen in deze periode alleen op de sluierdagen voor. De winst per uur zit op 4 nov (5 → 8), 7 nov (4 → 7), 10 nov (4 → 7) en 14 nov (1 → 5).
- **De ondergrens 0,70 past bij de lagenregel.** De twee sluieruren tussen 0,60 en 0,70 (4 nov 13 u en 7 nov 10 u) hebben alleen hoge bewolking en vallen dus onder de lagenregel; de vijf bewolkte uren in die band hebben lage of middelbare bewolking. Dat is het idee "de ondergrens hangt af van de lagen" uit de aanvulling van 21 november.
- **Elk onderdeel is voor één dag nodig:** zonder de regel van de helft gaan 4 en 14 nov fout, zonder de 50 % 6 nov, zonder "twee keer zoveel" 7 nov, met ondergrens 0,65 in plaats van 0,70 ook 7 nov.
- **De marges zijn smal.** De grens voor hoge bewolking werkt van 36 tot 46 % (daaronder gaat 10 nov fout, daarboven 4 nov). De zon-eis van 0,60 werkt alleen tussen 0,594 en 0,637: bij 0,55 gaat 7 nov fout (15 u, 0,594), bij 0,65 4 nov (13 u, 0,637). De winst per uur is wel stevig: elke variant met de lagenregel komt op 66–77 uren, tegen 60 nu.
- **De dagen die fout blijven** zijn 3, 8, 12 en 16 nov (HARMONIE miste een dicht dek) en 17 nov (regen tegen waargenomen bewolkt, bij 11,9 mm).

**Correctie op de THIN_SUN-tabel in de lopende stand.** De taak rekent k_model met een eigen benadering van de zonshoogte; met de formule van de app wijkt die soms een paar honderdsten af. Het belangrijkste verschil: 7 nov 9 u is 0,660, niet 0,64. Met de zon zoals de app die rekent is de tabel over dezelfde 41 uren: huidig 0,60/0,85 21/41 (gelijk), 0,65/0,90 24/41 (in de tabel 25) en 0,70/0,90 25/41. De ondergrens 0,70 is dus één uur beter dan 0,65, niet gelijk.

**Ingebouwd als versie 37 (21 november 2026)**, zie README "Versie 37". De taak `regen-iconen-check` rekent vanaf 22 november met de formules van de app, legt de nieuwe regels naast de oude van versie 36 en houdt een aparte stand bij voor de dagen vanaf 19 november, waar de regels niet op zijn afgesteld.

- **ECMWF kon niet worden nagerekend:** de ensemble-API bewaart maar een paar dagen (op 21 november alleen nog 18 november). In de verwachting van 21 november veranderen drie van de acht dagicoontjes: 22 en 25 november van half bewolkt naar dunne bewolking, 27 november van dunne bewolking naar bewolkt.
- De dagklassen in de tabel "Dagicoon opnieuw berekend met de regel van versie 34" hierboven blijven met de dagregel van versie 37 dezelfde, behalve 4 november: die is nu dunne bewolking.

Script: `backtest.py` (alleen in de sessie, niet in de repo).

### Conclusie na 7 dagen (12 november 2026)

**Voorstel: `THIN_SUN = [0.65, 0.90]`** (nu `[0.60, 0.85]`). De 30/70-grenzen laten staan.

- **Bovengrens 0,85 → 0,90.** Wint één uur (4 nov 12 u: k_model precies 0,85 onder een echte sluier, nu half bewolkt) en verliest er geen. Het ijkpunt steunt dat: een heldere hemel geeft in HARMONIE k ≈ 0,94–1,03, dus 0,90 houdt ruim afstand van echt zonnige uren, en de enige uren boven 0,90 onder een dichte modelhemel (6 nov 14 en 15 u, 0,92–0,94) blijven half bewolkt.
- **Ondergrens 0,60 → 0,65.** Wint twee uren (7 nov 9 u met 0,64 en 8 nov 12 u met 0,62, allebei werkelijk bewolkt) en verliest er één (4 nov 13 u, 0,64 onder een sluier). 0,70 is slechter voor HARMONIE (verliest 7 nov 10 u, 0,66, terecht dunne bewolking), al wint ECMWF er twee uren mee (40/49 tegen 38/49). Tussen 0,62 en 0,66 lopen sluier en dicht dek door elkaar; 0,65 is het beste compromis.
- **Samen:** 9/12 tegen 7/12 voor het huidige paar bij HARMONIE, en voor ECMWF gelijk (38/49). Een kleine steekproef (12 uren, waarvan maar 4 waarin de paren verschillen), maar de richting is in elke dag waarop de grenzen meededen dezelfde of neutraal; geen enkele dag scoorde het huidige paar beter.
- **30/70 niet verschuiven.** Van de 26 HARMONIE-uren met de verkeerde bewolkingsklasse zijn er 15 een laag wolkendek dat het model te vroeg (3 en 8 nov) of te laat (9 nov) liet breken, met modelbewolking ver van de grens (0–60 % bij 8 achtsten, of 75 % bij 0 achtsten); daar helpt geen grens tegen. De andere 11 vallen op 4, 6 en 7 nov, vooral hoge sluiers van 48–63 % die de waarnemer als gesloten dunne lucht zag (8 uren). De grens 70 omlaag halen zou die naar de zonregel sturen, maar ook gewone stapelwolken van 50–70 % raken; gerichter is de lagenregel die bij 8 nov al is genoemd: **laag en midden < 30 % en hoog ≥ 30 % en k_model ≥ 0,65 → dunne bewolking** (had 6 van die 8 uren goed gehad, en raakt de lage dekken niet). Dat is een voorstel om apart te proberen, geen onderdeel van de THIN_SUN-wijziging.
- **Gebruik de lagen ook onder de dichte hemel** (optioneel, later): de twee bewolkte uren met k_model 0,62–0,64 hadden lage bewolking (31 en 72 %), het sluieruur van 4 nov 13 u alleen hoge. Wie de ondergrens alleen voor lage bewolking wil verhogen, kan dat later met meer dagen toetsen.

De checkperiode (6 t/m 12 november) is hiermee klaar; de taak `regen-iconen-check` kan uit.

### Aanvulling na 8 dagen (13 november 2026)

De taak liep op 13 november nog een keer en voegde 10 november toe. **Het voorstel blijft `THIN_SUN = [0.65, 0.90]`**, de 30/70-grenzen blijven staan.

- **De tallies verschuiven niet.** 10 november gaf twee THIN_SUN-uren (k_model 1,00 en 0,97 onder een sluier) die voor elk paar fout zijn. Het voorstel staat nu op 9/14 tegen 7/14 voor het huidige paar; het verschil blijft twee uren, uit dezelfde vier uren van 4, 7 en 8 november.
- **Een derde sluierdag bevestigt het aandachtspunt, en laat zien waar THIN_SUN niet bij kan.** Op 4, 6, 7 en nu 10 november zag HARMONIE een cirrussluier als alleen hoge bewolking met (bijna) de volle zon. Bij 48–63 % heet dat half bewolkt (30/70), en bij ≥ 70 % met k_model ≥ 0,90 ook (bovengrens). Geen grens in de reeks vangt dat: de straling van een heel dunne sluier is in het model niet van een heldere hemel te onderscheiden. Alleen de lagen doen dat. De lagenregel uit de conclusie hierboven (laag en midden < 30 %, hoog ≥ 30 %, k_model ≥ 0,65 → dunne bewolking), ook toegepast boven de bovengrens, had op 10 november drie uren goed gemaakt (10, 11 en 12 u) en er geen bedorven (13 u, hoog 35 % bij 1 achtste, was al fout en blijft fout). Daar staat 6 november 15 u tegenover (hoog 100 %, k_model 0,94, waarnemer 0 achtsten: fout in beide varianten). Dat blijft een apart voorstel om te proberen.
- **ECMWF geeft geen reden om van 0,65 af te wijken.** Op 7 november won ondergrens 0,70 twee uren, op 10 november verloor hij er één en won 0,50–0,55 er twee. Opgeteld 39/58 voor 0,60–0,65, 40/58 voor 0,70 en 41/58 voor 0,50–0,55: binnen de ruis. Op 10 november zat de fout van het ensemble in de bewolking zelf (94–98 % bij 0–1 achtsten en volle zon).

De checkperiode is klaar; de taak `regen-iconen-check` kan uit. Er komen bij het KNMI nog wel dagen bij (11 en 12 november), maar voor de THIN_SUN-keuze voegen die naar verwachting weinig toe.

### Aanvulling na 9 dagen (14 november 2026)

De taak liep op 14 november nog een keer en voegde 11 november toe, een dichte dag met zeven THIN_SUN-uren. **Het voorstel blijft `THIN_SUN = [0.65, 0.90]`**, de 30/70-grenzen blijven staan.

- **De ondergrens 0,65 krijgt er een uur steun bij.** 11 nov 13 u (k_model 0,63, werkelijk bewolkt) is het derde bewolkte uur tussen 0,62 en 0,64, tegen één sluieruur (4 nov 13 u, 0,64). Het voorstel staat nu op 14/21 tegen 11/21 voor het huidige paar: drie uren verschil in plaats van twee. 0,70 scoort op deze dag gelijk aan 0,65 en blijft opgeteld één uur achter (13/21).
- **De bovengrens blijft een kwestie van één uur (4 nov 12 u).** Op 11 november lagen twee uren met k_model 0,87 en 0,89 onder een lucht die in werkelijkheid dicht en donker was; met 0,90 worden die dunne bewolking in plaats van half bewolkt, nog steeds fout maar een klasse dichterbij. Geen reden om van 0,90 af te wijken.
- **Nieuw aandachtspunt: de straling van HARMONIE springt onder een dik dek.** k_model ging op 11 november in opeenvolgende uren van 0,22 naar 0,89 en terug naar 0,36 bij 100 % bewolking, terwijl de waarnemingen vlak bleven (k_sat 0,39–0,51). Dat geeft een los zonnig uur in een grijze dag. Een grens lost dat niet op; k_model net als de bewolking 1-2-1 gladmaken zou het wel dempen (0,22 / 0,89 / 0,36 wordt ongeveer 0,59 voor het middelste uur, dus bewolkt). Dat is één dag, dus een idee om apart te proberen, geen onderdeel van het voorstel. De lagenregel uit de conclusie had deze uren niet geholpen (10 u had lage en middelbare bewolking; 15 u zou dunne bewolking zijn geworden, ook fout).
- **ECMWF steunt een ondergrens van minstens 0,60.** Met 0,50–0,55 was de middag van 11 november dunne bewolking geworden (3–4 uren fout); opgeteld staat 0,60–0,65 nu op 48/67, 0,70 op 49/67 en 0,50–0,55 op 46–47/67.

De checkperiode is klaar; de taak `regen-iconen-check` kan uit. Bij het KNMI ontbreken 12 en 13 november nog; zolang de taak aan staat, voegt hij die toe.

### Aanvulling na 10 dagen (15 november 2026)

De taak liep op 15 november nog een keer en voegde 12 november toe. **Het voorstel blijft `THIN_SUN = [0.65, 0.90]`** (14/21 tegen 11/21 voor het huidige paar), de 30/70-grenzen blijven staan.

- **Geen nieuwe THIN_SUN-uren.** HARMONIE had op 12 november de hele dag 0–31 % bewolking, dus de zonregel deed niet mee en de tabel hierboven is ongewijzigd. Ook voor ECMWF scoren alle paren deze dag gelijk.
- **Een derde dag waarop HARMONIE een dicht dek mist.** Na 3 en 8 november (stratus die het model liet oplossen) nu een natte ochtend met 7–8 achtsten en 0,5 mm regen waar het model 4–13 % bewolking en geen neerslag had: 1 van 9 uren goed. Dat zijn nu 21 van de 37 HARMONIE-uren met de verkeerde bewolkingsklasse; geen grens helpt daartegen. De overeenstemming per uur zakt daardoor naar 45/89 (51 %), tegen 49/71 (69 %) voor het ensemble, dat deze drie dagen de lucht wel dicht had.
- **Neerslag wordt hier niet getoetst, maar viel deze dag wel op:** het ensemble gaf 8–12 u regen (43–50 leden) en Schiphol mat om 9 en 10 u 0,3 en 0,2 mm; op 8 november gaf het ensemble ook regen terwijl er alleen sporen vielen. HARMONIE had beide dagen droog.

De checkperiode is klaar; de taak `regen-iconen-check` kan uit. Bij het KNMI ontbreken 13 en 14 november nog; zolang de taak aan staat, voegt hij die toe.

### Aanvulling na 11 dagen (16 november 2026)

De taak liep op 16 november nog een keer en voegde 13 november toe. **Het voorstel blijft `THIN_SUN = [0.65, 0.90]`** (14/22 tegen 11/22 voor het huidige paar), de 30/70-grenzen blijven staan.

- **Eén nieuw THIN_SUN-uur, voor elk paar fout.** 13 nov 9 u: HARMONIE had 78 % lage bewolking met k_model 0,33, terwijl de zon 8 minuten per 10 scheen (k_sat 0,69). Dat is een fout in de bewolking en de straling van het model, niet in de grenzen; het verschil tussen voorstel en huidig paar blijft drie uren.
- **Een dag met gebroken bewolking laat de grenzen van de maat zien.** De waarnemer sprong per uur tussen 0 en 8 achtsten bij vrijwel doorlopende zon. HARMONIE had 1 van 9 uren goed maar het dagicoon (half bewolkt) klopte. De overeenstemming per uur zakt daarmee naar 46/98 (47 %); voor het dagicoon staat HARMONIE op 6/11.
- **Het ensemble gaf voor de derde keer regen op een droge dag.** 42–50 van de 51 leden hadden van 10 tot 16 u ≥ 0,1 mm, Schiphol mat alleen sporen (ook 8 en 12 november, al viel er op 12 november wel 0,5 mm). Neerslag wordt hier niet getoetst, maar het is het vermelden waard naast de THIN_SUN-keuze.

De checkperiode is klaar; de taak `regen-iconen-check` kan uit. Bij het KNMI ontbreken 14 en 15 november nog; zolang de taak aan staat, voegt hij die toe.

### Aanvulling na 12 dagen (17 november 2026)

De taak liep op 17 november nog een keer en voegde 14 november toe. **Het voorstel blijft `THIN_SUN = [0.65, 0.90]`** (14/26 tegen 11/26 voor het huidige paar), de 30/70-grenzen blijven staan.

- **Vier nieuwe THIN_SUN-uren, voor elk paar fout.** 14 nov 9, 13, 14 en 15 u: HARMONIE had 73–94 % hoge bewolking met k_model 0,94–1,02, dus half bewolkt bij elke bovengrens; in werkelijkheid één uur zonnig en drie uren dunne bewolking. Het verschil tussen voorstel en huidig paar blijft drie uren.
- **De lagenregel wordt het belangrijkste vervolg.** Na 4, 6, 7 en 10 november is dit de vijfde sluierdag, en de tweede (met 10 november) waarop de sluier in het model de straling helemaal niet dempt. THIN_SUN kan daar niet bij; de lagenregel (laag en midden < 30 %, hoog ≥ 30 %, k_model ≥ 0,65 → dunne bewolking, ook boven de bovengrens) had op 14 november vier uren goed gemaakt en geen bedorven, op 10 november drie. Samen met de 6 van 8 uren op 4, 6 en 7 november is dat meer winst dan de THIN_SUN-wijziging zelf (drie uren). Nog steeds een apart voorstel om te proberen, met als bekend tegenvoorbeeld de uren waarop het model hoge bewolking ziet die er niet is (6 nov 15 u, 14 nov 9 u; nu al fout als half bewolkt).
- **Het ensemble miste de sluier vrijwel helemaal** (23–30 % bewolking, zonnig): 1 van 9, en 9 van 9 uren in de verkeerde bewolkingsklasse. De overeenstemming per uur staat nu op 47/107 (44 %) voor HARMONIE en 50/82 (61 %) voor het ensemble.

De checkperiode is klaar; de taak `regen-iconen-check` kan uit. Bij het KNMI ontbreken 15 en 16 november nog; zolang de taak aan staat, voegt hij die toe.

### Aanvulling na 13 dagen (18 november 2026)

De taak liep op 18 november nog een keer en voegde 15 november toe, een dichte dag met zeven THIN_SUN-uren. **Het voorstel blijft `THIN_SUN = [0.65, 0.90]`** (19/33 tegen 15/33 voor het huidige paar), de 30/70-grenzen blijven staan.

- **De ondergrens 0,65 krijgt er weer een uur steun bij.** 15 nov 10 u (k_model 0,62, werkelijk bewolkt) is het vierde bewolkte uur tussen 0,62 en 0,64, tegen één sluieruur (4 nov 13 u, 0,64). Het verschil tussen voorstel en huidig paar is nu vier uren in plaats van drie. 0,70 scoort deze dag gelijk aan 0,65 en blijft opgeteld één uur achter (18/33).
- **Een ondergrens lager dan 0,60 valt af.** 15 nov 9 u lag met k_model 0,50 precies op de laagste grens uit de reeks onder een donkere lucht (k_sat 0,19); 0,50 staat nu zes uren achter op het voorstel.
- **Twee uren die geen grens redt.** 15 nov 11 en 12 u hadden k_model 0,79 en 0,82 onder een dek dat in werkelijkheid maar een derde van de zon doorliet. Net als op 11 november (0,87 en 0,89) overschat HARMONIE de straling onder een dik dek van hoge en middelbare bewolking; nu niet als een sprong van één uur maar drie uren achtereen, dus gladmaken van k_model helpt hier niet. Wat de uren wel onderscheidt van een sluier is de middelbare bewolking (33–51 % om 9 t/m 11 u; bij de sluierdagen 0 %). Een eis "midden < 30 %" voor dunne bewolking onder een dichte hemel had 15 nov 11 u goed gemaakt (12 u niet: midden 8 %), en past bij de lagenregel uit de conclusie. Eén dag, dus een idee om met de lagenregel samen te proberen, geen onderdeel van het voorstel.
- **Het ensemble zat er op dezelfde manier naast** (mediaan k 0,68–0,76 in de ochtend, vier uren dunne bewolking) en gaf om 16 u regen (47 leden) bij alleen een spoor op Schiphol. Opgeteld blijven de ECMWF-paren binnen drie uren van elkaar.

De checkperiode is klaar; de taak `regen-iconen-check` kan uit. Bij het KNMI ontbreken 16 en 17 november nog; zolang de taak aan staat, voegt hij die toe.

### Aanvulling na 14 dagen (19 november 2026)

De taak liep op 19 november nog een keer en voegde 16 november toe. **Het voorstel blijft `THIN_SUN = [0.65, 0.90]`** (19/33 tegen 15/33 voor het huidige paar), de 30/70-grenzen blijven staan.

- **Geen nieuwe THIN_SUN-uren.** HARMONIE had op deze buiige dag nergens ≥ 70 % bewolking, dus de tabel hierboven is ongewijzigd; ook voor ECMWF scoren alle paren gelijk.
- **De grootste zwakte blijft de bewolking van HARMONIE zelf, niet de zonregel.** Voor de vierde keer (na 3, 8 en 12 november) miste het model een dicht dek: 9 van 9 uren in de verkeerde bewolkingsklasse, 0 van 7 uren goed. Daarmee komt 57 van de 126 lichte uren op een verkeerde bewolkingsklasse, tegen een winst van vier uren door de THIN_SUN-wijziging. Geen grens helpt daartegen.

De checkperiode is klaar; de taak `regen-iconen-check` kan uit. Bij het KNMI ontbreken 17 en 18 november nog; zolang de taak aan staat, voegt hij die toe.

### Aanvulling na 15 dagen (20 november 2026)

De taak liep op 20 november nog een keer en voegde 17 november toe, een regendag. **Het voorstel blijft `THIN_SUN = [0.65, 0.90]`** (21/35 tegen 17/35 voor het huidige paar), de 30/70-grenzen blijven staan.

- **Twee nieuwe THIN_SUN-uren, voor elk paar goed.** 13 u (k_model 0,12, bewolkt) en 15 u (k_model 0,72 bij een opklaring onder een laag dek, werkelijk dunne bewolking). Ze tellen voor alle paren mee, dus het verschil tussen voorstel en huidig paar blijft vier uren. Het uur van 15 u is een nuttig ijkpunt: de enige keer tot nu toe dat HARMONIE onder een laag dek de doorkomende zon goed raakte (k_sat 0,62, k_knmi 0,80), en 0,72 valt bij elk paar in de band van dunne bewolking.
- **HARMONIE zat deze dag goed** (bewolking 1 van 9 uren verkeerd, regen op het juiste moment); de maat telt de zes regenuren niet, waardoor er maar 3 getoetste uren overblijven. Het ensemble gaf ook om 15 en 16 u nog regen (46–48 leden) terwijl het al droog was: de vierde dag met regen in het ensemble op droge uren (na 8, 12 en 13 november).

De checkperiode is klaar; de taak `regen-iconen-check` kan uit. Bij het KNMI ontbreken 18 en 19 november nog; zolang de taak aan staat, voegt hij die toe.

### Aanvulling na 16 dagen (21 november 2026)

De taak liep op 21 november nog een keer en voegde 18 november toe, een grijze dag met zes THIN_SUN-uren. **Het voorstel blijft `THIN_SUN = [0.65, 0.90]`** (25/41 tegen 21/41 voor het huidige paar), de 30/70-grenzen blijven staan.

- **Ondergrens 0,70 haalt 0,65 in.** 18 nov 11 u (k_model 0,67 onder 75 % lage bewolking, werkelijk bewolkt) is het eerste uur in de band 0,65–0,70 dat voor 0,70 pleit; 7 nov 10 u (0,66, terecht dunne bewolking) pleit voor 0,65. Opgeteld staan 0,65/0,90 en 0,70/0,90 nu gelijk op 25/41, en bij ECMWF wint 0,70 één uur (55/91 tegen 54/91). Dat is één uur tegen één uur: geen reden om het voorstel te wijzigen, wel om 0,70 als gelijkwaardig alternatief te noemen.
- **Het idee uit de conclusie krijgt steun: de ondergrens hangt af van de lagen.** De bewolkte uren in de band 0,60–0,70 hadden lage bewolking waar het is nagekeken (7 nov 9 u 31 %, 8 nov 12 u 72 %, nu 18 nov 11 u 75 %; 11 nov 13 u en 15 nov 10 u niet uitgesplitst), de dunne-bewolkingsuren in die band alleen hoge (4 nov 13 u) of een opklaring (7 nov 10 u). Een ondergrens van 0,70 bij veel lage bewolking en 0,65 daarbuiten had allebei goed gehad. Nog steeds een idee om apart te proberen.
- **HARMONIE had de bewolking deze dag goed (0 van 9 uren verkeerd)**; de twee fouten zitten in de straling onder het dek (13 u: k_model 0,75 bij k_sat 0,40, net als 15 nov 11 en 12 u). Het ensemble gaf voor de vijfde dag regen op droge uren.

De checkperiode is klaar; de taak `regen-iconen-check` kan uit. Bij het KNMI ontbreken 19 en 20 november nog; zolang de taak aan staat, voegt hij die toe.
