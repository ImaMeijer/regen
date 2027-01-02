# Regenverwachting voor de komende twee uur: wat het KNMI levert, getoetst aan de gemeten radar

Logboek bij het onderzoek naar een betere regenverwachting voor de komende twee uur (gestart 14 december 2026). De
toets is `backend/tools/meet_nowcast.py`; de uitgelezen dagen staan in `backend/data/onderzoek/nowcast/` (niet in git).

## Wat er gemeten wordt

Per radardag (08:05 UTC tot 08:00 UTC de dag erna) 23 uitgiften, elk heel uur van 08:00 tot en met 06:00. Elke
verwachting wordt 5 tot 120 minuten vooruit vergeleken met de gemeten radar (`nl_rdr_data_rtcor_5m`), op de 52
landstations van het KNMI en op de kaart (50,4–54,0 N, 2,6–7,8 O, cellen van ±1 km).

| Methode | Wat het is |
|---|---|
| blijft | de radar van het moment van uitgifte, niet verplaatst |
| radar | de radarverwachting van het KNMI (`radar_forecast` 2.0), wat de app toont |
| lid | één lid van de mengverwachting van radar en HARMONIE (`seamless_precipitation_ensemble_forecast_members` 1.0, proefproduct): ziet eruit als echte regen |
| gemiddelde | het gemiddelde van de 20 leden van de menging |

Maten. **CSI** op de stations: raak gedeeld door raak plus gemist plus vals alarm, per tijdvak van 5 minuten; 1 is
volmaakt. **FSS** op de kaart (Fractions Skill Score): 1 is gelijk aan de meting; een bui die een paar kilometer
naast de verwachting valt telt bij een venster van 5 km niet dubbel fout. **Nat oppervlak**: het oppervlak boven een
drempel in de verwachting gedeeld door het gemeten oppervlak; 1 is evenveel.

## De steekproef (gekozen 14 december 2026)

200 radardagen in `verificatie/nowcast/steekproef.csv`, gekozen met `meet_nowcast.py kies` uit de uurmetingen van de
KNMI-stations (uurgegevens, 33 stations met een regenmeter), dus zonder naar een verwachting of naar de radar te
kijken. Een radardag loopt van 08:00 tot 08:00 UTC.

**Soort dag**, uit de stationsuren van die dag:

- **droog:** minder dan 2 % van de stationsuren nat (minstens 0,1 mm);
- **buiig:** anders, als van de natte stationsuren minstens de helft hoogstens een half uur regen had, of als er
  op minstens 3 stationsuren onweer was;
- **aaneengesloten:** de rest.

Op de twee dagen van de proefmeting klopt dat: 1 december (front) heeft 21 % korte natte uren, 10 december (buien)
59 %. Het weercodeveld (WW) is in de uurgegevens leeg, daarom deze omweg.

**Gelaagd**, met een vast zaadje (20261214): per halfjaar (zomer april tot en met september, winter oktober tot en met
maart) 100 dagen, waarvan 10 droog en 90 nat, gelijk verdeeld over buiig en aaneengesloten. In de zomer waren er maar
34 aaneengesloten dagen; die zitten er allemaal in, en de zomer heeft daarom 56 buiige dagen.

| | buiig | aaneengesloten | droog | samen |
|---|---|---|---|---|
| zomer | 56 | 34 | 10 | 100 |
| winter | 45 | 45 | 10 | 100 |

Uit 611 dagen (8 april 2025, de eerste dag van de menging, tot en met 11 december 2026, de laatste met volledige
uurgegevens). 1 en 10 december 2026 zijn uitgesloten: die zijn bij het beproeven al bekeken. Op 36 dagen komt de
regen op uit een droge ochtend.

**Drie delen in de tijd.** Leren: tot en met 31 december 2025 (91 dagen). Kiezen: 1 januari tot en met 31 mei 2026
(50 dagen). Toetsen: vanaf 1 juni 2026 (59 dagen). Elk deel heeft zomer en winter. De toetsperiode blijft dicht tot
de methoden vastliggen: `score` laat haar weg, behalve met `--toets`. De dagen worden in die volgorde opgehaald:
eerst leren en kiezen, in willekeurige volgorde, dan toetsen.

**Ophalen.** Met de geplande Windows-taak "Regen - regenverwachting ophalen" op de laptop van Ima (loopt af op 31
december 2026). Hoogstens één verzoek per 8 seconden aan de API, zodat de server ruim genoeg overhoudt van de 1.000
per uur. Een dag duurt 7 tot 9 minuten.

Eerst alleen 's nachts (22:00 tot 07:00), maar in de nacht van 14 op 15 december sliep de laptop van 17:44 tot 08:30
en gebeurde er niets. Sinds 15 december start de taak elk half uur (`ophalen --venster altijd`) en loopt ze zolang de
laptop aan staat en aan de stroom zit; als alles er is, stopt ze zonder iets te doen. Overdag ophalen op 14 december
gaf op de server geen enkele weigering of fout. Wat er gebeurt als:

- **de klep dicht gaat:** het ophalen pauzeert. Een verzoek dat daardoor afbreekt, wordt na het wakker worden opnieuw
  gedaan. Zolang het ophalen loopt gaat Windows niet uit zichzelf slapen; de klep gaat voor.
- **het internet wegvalt:** het script wacht tot het er weer is en doet het verzoek dan opnieuw, zonder dat het als
  mislukt telt.
- **de verbinding een bundel is** (Windows noemt de kosten "Fixed" of "Variable", zoals bij een telefoon als hotspot
  of een wifi die als verbinding met datalimiet staat ingesteld): het script wacht, want een dag is ±1,8 GB.
- **de stekker eruit gaat:** Windows stopt de taak; de halve dag begint later opnieuw.

Alleen een bestand dat het KNMI niet heeft (404) wordt overgeslagen. Bij elke andere fout mislukt de dag en wordt
die later opnieuw gedaan, in plaats van met een gat bewaard; na 3 keer mislukken slaat het script de dag over
(`mislukt.json`). In de eerste 26 dagen waren alle overgeslagen uitgiften 404's van de menging (4 van 598).

## Proefmeting van 14 december 2026: twee dagen

Bedoeld om het script te beproeven. Twee dagen in december zeggen niets over de zomer en weinig over het gemiddelde.

- **10 december 2026**, buien die snel overtrokken; gemeten nat in 24 % van de vakjes op de stations.
- **1 december 2026**, een front met lichte regen; nat in 18 % van de vakjes, bijna nergens 1 mm/u of meer.

**CSI op de stations, minstens 0,1 mm/u**

| Minuten vooruit | 10 dec: blijft | radar | lid | gemiddelde | 1 dec: blijft | radar | lid | gemiddelde |
|---|---|---|---|---|---|---|---|---|
| 5–30 | 0,39 | 0,72 | 0,64 | 0,70 | 0,56 | 0,72 | 0,63 | 0,68 |
| 35–60 | 0,28 | 0,47 | 0,40 | 0,47 | 0,44 | 0,57 | 0,51 | 0,57 |
| 65–90 | 0,24 | 0,30 | 0,29 | 0,32 | 0,34 | 0,47 | 0,43 | 0,47 |
| 95–120 | 0,20 | 0,20 | 0,20 | 0,24 | 0,29 | 0,46 | 0,42 | 0,47 |

**CSI op de stations, minstens 1 mm/u, 10 december** (op 1 december te weinig gevallen: 3 tot 7 natte vakjes per rij)

| Minuten vooruit | blijft | radar | lid | gemiddelde |
|---|---|---|---|---|
| 5–30 | 0,20 | 0,65 | 0,41 | 0,58 |
| 35–60 | 0,08 | 0,29 | 0,16 | 0,24 |
| 65–90 | 0,06 | 0,19 | 0,11 | 0,17 |
| 95–120 | 0,05 | 0,09 | 0,06 | 0,11 |

**FSS op de kaart, minstens 0,1 mm/u, venster 5 km**

| Minuten vooruit | 10 dec: blijft | radar | lid | gemiddelde | 1 dec: blijft | radar | lid | gemiddelde |
|---|---|---|---|---|---|---|---|---|
| 15 | 0,70 | 0,94 | 0,89 | 0,92 | 0,82 | 0,92 | 0,87 | 0,89 |
| 30 | 0,61 | 0,86 | 0,80 | 0,84 | 0,73 | 0,85 | 0,80 | 0,83 |
| 60 | 0,53 | 0,70 | 0,65 | 0,70 | 0,64 | 0,73 | 0,70 | 0,73 |
| 90 | 0,49 | 0,58 | 0,54 | 0,59 | 0,57 | 0,67 | 0,65 | 0,69 |
| 120 | 0,46 | 0,47 | 0,47 | 0,51 | 0,51 | 0,64 | 0,62 | 0,66 |

**Nat oppervlak: verwacht gedeeld door gemeten**

| Dag en drempel | Minuten vooruit | blijft | radar | lid | gemiddelde |
|---|---|---|---|---|---|
| 10 dec, 0,1 mm/u | 60 | 1,11 | 0,83 | 0,96 | 1,38 |
| | 120 | 1,21 | 0,65 | 0,81 | 1,44 |
| 10 dec, 5 mm/u | 60 | 1,11 | 0,70 | 0,73 | 0,09 |
| | 120 | 1,23 | 0,49 | 0,59 | 0,00 |
| 1 dec, 0,1 mm/u | 60 | 0,98 | 1,04 | 1,05 | 1,18 |
| | 120 | 0,97 | 1,11 | 1,12 | 1,41 |

### Wat deze twee dagen laten zien

- **Bij buien is de radarverwachting na anderhalf uur niet beter dan niets doen.** Op 10 december was de CSI voor
  95 tot 120 minuten vooruit 0,20, gelijk aan "blijft zoals het is"; op de kaart 0,47 tegen 0,46. In het eerste half
  uur is ze wel veel beter (0,72 tegen 0,39).
- **Bij een front houdt ze het langer vol.** Op 1 december bleef de radarverwachting ook na anderhalf uur duidelijk
  beter dan niets doen (0,46 tegen 0,29).
- **De kaart loopt leeg bij buien.** Op 10 december had de radarverwachting na twee uur nog 65 % van het gemeten
  natte oppervlak en 49 % van het oppervlak boven 5 mm/u: wat wegtrekt of oplost verdwijnt, en er komt niets bij.
- **De menging van het KNMI was binnen twee uur geen verbetering.** Eén lid scoorde op beide dagen lager dan de
  radarverwachting, of na anderhalf uur gelijk. Het gemiddelde van de 20 leden scoorde in het eerste half uur iets
  lager (0,70 en 0,68 tegen 0,72), daarna gelijk, en op 10 december na anderhalf uur iets hoger (0,24 tegen 0,20).
  Dat gemiddelde is een vage kaart: op 10 december 1,4 keer te veel lichte regen en na een uur nog 9 % van het
  oppervlak boven 5 mm/u.
- Als kans (het aandeel natte leden) is de menging wel beter dan één stellige verwachting: de Brier-score voor 95
  tot 120 minuten was 0,19 tegen 0,25 (10 december) en 0,10 tegen 0,15 (1 december); lager is beter. Kansen zijn
  geen doel van het onderzoek (keuze van Ima), dit staat er voor de volledigheid.

### Wat ze niet laten zien

- Twee dagen, allebei in december. Zomerse buien, waar de ontwikkeling het zwaarst weegt, zitten er niet in.
- De 23 uitgiften van een dag en de 52 stations zijn niet onafhankelijk van elkaar; er staan daarom geen
  betrouwbaarheidsintervallen bij.
- De waarheid is dezelfde radar waar de radarverwachting uit vertrekt. Dat bevoordeelt haar in het eerste kwartier.
- HARMONIE alleen is nog niet meegenomen.

### Bij het bouwen gevonden

De bestanden van het KNMI veranderden in de loop van de tijd. Het script leest alle vormen en zet alles op hetzelfde
rooster (nagekeken: 10 december geeft met de nieuwe code precies dezelfde getallen):

- **Menging, 2025** (gezien 8 april en 15 juli): `precip_intensity` in mm/u op het radarrooster (765 × 700 cellen
  van 1 km, poolstereografisch).
- **Menging, 1 december 2026:** `precip_intensity` in mm/u op een rooster in lengte en breedte (780 × 780).
- **Menging, 10 december 2026:** `precip_accum` in mm per 5 minuten op dat rooster.
- **Radar en radarverwachting, 2025:** de grootheid heet `ACCUMULATION_[MM]` in plaats van `PRECIP_[MM]`, en de maat
  van de aarde in de projectie staat in km (`+a=6378.14`) in plaats van in meter met `+units=km`. De lezer van de
  server deelt die door 1000, waardoor elk punt buiten het rooster viel; het script vangt dat op. De server leest
  alleen nieuwe bestanden en heeft er geen last van.

Een dag kost ±48 verzoeken aan de API en ±1,8 GB aan bestanden (die na het uitlezen weggaan).

## Eerste tussenstand (14 december 2026): 26 dagen uit de steekproef

Overdag opgehaald op verzoek van Ima, de eerste 26 dagen in de volgorde van de steekproef: 20 uit de leerperiode en 6
uit de kiesperiode, 14 buiig, 9 aaneengesloten en 3 droog, 14 zomer en 12 winter. De toetsperiode is niet bekeken.
Samen 594 uitgiften; gemeten nat in 14 % van de vakjes op de stations. Geteld met `meet_nowcast.py score`, ook met
`--soort buiig` en `--soort aaneengesloten`. Een tussenstand: de dagen van de leerperiode worden later gebruikt om
te bouwen, dus dit is geen eindtoets.

**CSI op de stations, minstens 0,1 mm/u**

| Minuten vooruit | blijft | radar | lid | gemiddelde | buiig: radar | gemiddelde | aaneengesloten: radar | gemiddelde |
|---|---|---|---|---|---|---|---|---|
| 5–30 | 0,61 | 0,79 | 0,79 | 0,80 | 0,70 | 0,72 | 0,83 | 0,83 |
| 35–60 | 0,45 | 0,61 | 0,62 | 0,64 | 0,47 | 0,52 | 0,67 | 0,70 |
| 65–90 | 0,39 | 0,51 | 0,53 | 0,55 | 0,35 | 0,40 | 0,59 | 0,63 |
| 95–120 | 0,34 | 0,44 | 0,46 | 0,49 | 0,28 | 0,33 | 0,52 | 0,57 |

**CSI op de stations, minstens 1 mm/u**

| Minuten vooruit | blijft | radar | lid | gemiddelde | buiig: radar | gemiddelde |
|---|---|---|---|---|---|---|
| 5–30 | 0,43 | 0,64 | 0,58 | 0,65 | 0,61 | 0,62 |
| 35–60 | 0,25 | 0,41 | 0,39 | 0,45 | 0,36 | 0,40 |
| 65–90 | 0,20 | 0,30 | 0,30 | 0,35 | 0,24 | 0,29 |
| 95–120 | 0,16 | 0,23 | 0,25 | 0,29 | 0,17 | 0,23 |

**Verschil met de radarverwachting**, CSI op de stations, met een 90 %-interval uit een bootstrap over de 26 dagen
(hele dagen trekken), en op hoeveel natte dagen (minstens 10 natte vakjes) de methode hoger scoorde:

| Minuten vooruit | lid, 0,1 mm/u | gemiddelde, 0,1 mm/u | lid, 1 mm/u | gemiddelde, 1 mm/u |
|---|---|---|---|---|
| 5–30 | +0,00 [−0,00 +0,01] 13/23 | +0,01 [+0,00 +0,02] 18/23 | −0,05 [−0,07 −0,04] 3/20 | +0,02 [+0,01 +0,03] 13/20 |
| 35–60 | +0,01 [+0,01 +0,02] 14/23 | +0,04 [+0,03 +0,04] 22/23 | −0,02 [−0,04 +0,00] 8/21 | +0,04 [+0,02 +0,05] 15/21 |
| 65–90 | +0,02 [+0,02 +0,03] 18/23 | +0,04 [+0,04 +0,05] 20/23 | +0,01 [−0,01 +0,02] 9/19 | +0,05 [+0,03 +0,06] 15/19 |
| 95–120 | +0,02 [+0,01 +0,03] 21/23 | +0,05 [+0,04 +0,05] 22/23 | +0,02 [+0,00 +0,04] 11/20 | +0,06 [+0,03 +0,08] 13/20 |

**FSS op de kaart, venster 5 km**

| Minuten vooruit | 0,1 mm/u: blijft | radar | lid | gemiddelde | 1 mm/u: blijft | radar | lid | gemiddelde |
|---|---|---|---|---|---|---|---|---|
| 15 | 0,84 | 0,95 | 0,95 | 0,95 | 0,73 | 0,90 | 0,87 | 0,90 |
| 30 | 0,74 | 0,88 | 0,89 | 0,89 | 0,60 | 0,80 | 0,77 | 0,81 |
| 60 | 0,64 | 0,79 | 0,79 | 0,80 | 0,49 | 0,65 | 0,64 | 0,68 |
| 90 | 0,58 | 0,71 | 0,72 | 0,74 | 0,42 | 0,55 | 0,55 | 0,60 |
| 120 | 0,52 | 0,65 | 0,66 | 0,68 | 0,36 | 0,48 | 0,49 | 0,54 |

**Nat oppervlak na 120 minuten: verwacht gedeeld door gemeten**

| Drempel | blijft | radar | lid | gemiddelde | buiig: radar | lid | gemiddelde |
|---|---|---|---|---|---|---|---|
| 0,1 mm/u | 1,04 | 0,86 | 0,90 | 1,00 | 0,84 | 0,90 | 1,04 |
| 1 mm/u | 1,07 | 0,78 | 0,90 | 0,95 | 0,76 | 0,86 | 0,90 |
| 5 mm/u | 1,13 | 0,73 | 0,88 | 0,42 | 0,64 | 0,70 | 0,40 |

### Wat de 26 dagen laten zien

- **De radarverwachting is bijna altijd beter dan niets doen.** Bij 0,1 mm/u scoort ze op elke natte dag hoger, op
  één dag na in het laatste half uur; na twee uur 0,44 tegen 0,34. Bij 1 mm/u was "blijft" na anderhalf tot twee uur
  op 5 van de 20 dagen beter. Dat 10 december na anderhalf uur gelijk uitkwam was een uitzondering.
- **Bij buien zakt ze het snelst weg.** Van 0,70 in het eerste half uur naar 0,28 na anderhalf tot twee uur (bij
  aaneengesloten regen van 0,83 naar 0,52); bij 1 mm/u van 0,61 naar 0,17. Daar is de meeste winst te halen.
- **De kaart loopt leeg, vooral de zware regen.** Na twee uur heeft de radarverwachting nog 86 % van het natte
  oppervlak, 78 % boven 1 mm/u en 73 % boven 5 mm/u; bij buien 64 %. Wat Ima op de radar zag (buien die groeien
  komen er niet in voor) staat hiermee in getallen.
- **De menging van het KNMI is op deze dagen een kleine, vaste verbetering.** Het gemiddelde van de 20 leden scoort
  vanaf een half uur vooruit 0,04 tot 0,05 hoger op de stations, op 20 tot 22 van de 23 natte dagen, en het interval
  bevat 0 nergens. Na anderhalf tot twee uur is dat 8 tot 11 % hoger bij 0,1 mm/u en 17 tot 26 % bij 1 mm/u. Ook op
  de kaart iets hoger (FSS +0,02 tot +0,03 na een uur).
- **Maar het gemiddelde is geen kaart om te tonen.** Het smeert de buien uit: na twee uur nog 42 % van het oppervlak
  boven 5 mm/u, minder dan de radarverwachting zelf (73 %). Eén lid ziet er wel echt uit en houdt de zware regen
  beter vast (88 %), maar wint maar 0,02 en is in het eerste half uur bij 1 mm/u slechter (−0,05; 3 van 20 dagen
  beter).
- **Dat wijkt af van de twee proefdagen in december,** waar de menging geen verbetering was. Twee dagen kunnen toeval
  zijn; het proefproduct is tussen 1 en 10 december ook van vorm veranderd. Of de winst ook in de toetsperiode
  (vanaf juni 2026) staat, blijft open tot die wordt geopend.
- Als kans is de menging, net als op de proefdagen, duidelijk beter dan een stellige verwachting: Brier-score na 95
  tot 120 minuten 0,070 tegen 0,098 voor de radarverwachting. Geen doel van het onderzoek, voor de volledigheid.

**Gevolg voor de lat.** Het gemiddelde haalt op deze dagen bijna de voorgestelde lat uit het onderzoeksplan (CSI 10 %
hoger na een tot twee uur, FSS niet lager, nat oppervlak tussen 0,8 en 1,25 bij 0,1 en 1 mm/u), terwijl het de zware
regen wegpoetst. Voorstel: ook het oppervlak boven 5 mm/u meetellen, en een eigen methode niet alleen tegen de
radarverwachting maar ook tegen de menging van het KNMI zetten.

**Wat deze tussenstand niet zegt.** 26 van de 141 dagen buiten de toetsperiode; de natste dagen wegen in de telling
het zwaarst (14 november 2025 was voor 59 % nat). Zomerse onweersbuien zijn er weinig: de buiige zomerdagen hadden
meestal maar 1 tot 8 % natte vakjes. De waarheid is de radar, waar de radarverwachting uit vertrekt. HARMONIE alleen is
nog niet meegenomen.

## Archief voor een eigen model (fase A, gestart 15 december 2026)

Ima wil een eigen model laten leren hoe regen zich op een plek ontwikkelt, uit de radar van de laatste twee uur en
HARMONIE. Daarvoor is meer nodig dan de steekproef hierboven: die bewaart alleen uitkomsten, geen beelden. Fase A
bouwt het archief om op te trainen (oktober 2020 tot en met september 2023) en om op te kiezen en te toetsen (2026).

**Wat het KNMI heeft (nagegaan 15 december).** Naast de radar (dagbestanden vanaf 23 december 2018) staat er een
herberekening van HARMONIE openbaar, `harmonie_arome_cy43_p1_reforecast`: 1 oktober 2020 tot en met 30 september 2023,
runs om 00, 06, 12 en 18 UTC, een zip van ±650 MB met 61 uren. De runs van elk uur (`harmonie_arome_cy43_p1`) bewaart
het KNMI pas sinds 7 januari 2026. Een run van nu heeft 49 velden per uur, de herberekening 46; 45 zijn gelijk, op
hetzelfde rooster (390 × 390 punten). CAPE en CIN zitten er niet in; bliksemmetingen van het KNMI zijn niet openbaar.

**HARMONIE** (`backend/tools/nowcast_harmonie.py`). Een uur is één GRIB-bestand van 10 tot 15 MB in de zip of tar, en
is er los uit te halen met Range-verzoeken: een herberekende run kost zo ±105 MB (uur 1 tot en met 11) in plaats van
650, een run van 2026 76 of 164 MB in plaats van ±950. Per run blijft één bestand over met de 43 velden die beide
reeksen gemeen hebben, op Nederland met ±150 km eromheen (49,4–54,9 N, 1,15–9,45 O), als hele getallen in een vaste
stap per veld. Neerslag, wolken en de wind, temperatuur en het dauwpunt aan de grond staan op het rooster van het
model (±2 km); de andere velden (wind en temperatuur tot 300 m, druk, straling, warmte, menglaag, zicht) als
gemiddelde van 2 × 2 punten. Alles op 2 km was 20 MB per run, waarvan 95 % die andere velden; zo is het 8 tot 10 MB.

- Herberekening: 4.380 runs, uur 1 tot en met 11 (een run is er ±2,5 uur na zijn tijd en de volgende komt 6 uur later).
- 2026: de 109 dagen van kiezen en toetsen, 2.572 runs: de runs van 05 UTC tot en met 03 UTC de dag erna met uur 2 tot
  en met 6 (zoals in de app: de run van 3 uur terug), en die van 00, 06, 12 en 18 UTC met uur 1 tot en met 11 (zoals
  bij het trainen). De eerste dagen van januari 2026 staan niet bij het KNMI.

Het ophalen draait op de server als aparte, tijdelijke dienst (`backend/tools/nowcast-harmonie.service`), los van de
uitrol van de app. De app gaat voor: laagste voorrang voor processor en schijf, een harde grens van 450 MB geheugen,
wachten als `/health` niet binnen 5 seconden antwoordt, en wachten als de map groter wordt dan 25 GB of de schijf
minder dan 20 GB vrij heeft. Proef van zes runs vooraf: 11 seconden per run, 164 MB geheugen op de piek, `/health`
binnen 8 ms. In het eerste kwartier daarna: 122 MB werkgeheugen (de rest tot de zachte grens van 350 MB is schijfcache
van de weggeschreven bestanden, die het systeem zelf opruimt), geen enkele keer de harde grens geraakt, en de
modellendienst verwerkte intussen zijn eigen ensemble-run in 36 seconden. Met 7 seconden rust tussen de runs: 18
seconden per run, dus ±22 uur voor de herberekening en ±11 uur voor 2026.

**Radar** (`backend/tools/nowcast_archief.py`). Per radardag één bestand: de som per 5 minuten in honderdsten van een
mm, precies zoals het KNMI hem geeft, op het hele radarrooster (765 × 700 cellen van 1 km): de regen die over twee
uur boven Nederland is, hangt nu nog boven zee, België of Duitsland. Een dag is 3 tot 17 MB. Van oktober 2020 tot nu
zijn dat 2.265 dagen; het ophalen kost ±20 seconden per dag. De geplande taak "Regen - archief ophalen" op de laptop
(elk half uur, alleen aan de stroom, tot 31 januari 2027) haalt de radar op en haalt elke maand HARMONIE die op de
server af is hierheen, legt de groottes ernaast en ruimt hem dan pas op de server op.

**Gevonden bij het bouwen** (vijf dagen van 2021 tot 2026 nagekeken):

- Tot en met 31 januari 2023 staat in de radarbestanden "geen meting" op 0. Droog en geen meting zijn daar niet te
  onderscheiden; in het archief is 0 dus altijd droog, en alleen 65535 (buiten het bereik van de radars, ±20 % van
  het rooster) is "geen meting". Vanaf 1 februari 2023 is "geen meting" 65534 en ligt ±12 % buiten bereik.
- De ijkformule staat in 2021 met spaties (`GEO = 0.010000 * PV + 0.000000`); de lezer van de server leest dat niet,
  die van het archief wel. De grootheid heet tot 31 januari 2023 PRECIP_[MM], dan ACCUMULATION_[MM], in december 2026
  weer PRECIP_[MM].
- Het rooster is over de jaren hetzelfde op ±20 m na (rij-offset 3649,98 of 3650,0; de aardstraal 6378,14 of 6378,137
  km).
- Het dagbestand van 1 februari 2023 is 258 MB in plaats van 10 tot 47: na de wijziging van 31 januari 2023 zijn de
  bestanden een tijd groter geweest. Bewaard is die dag 7 MB.

**Nog niet gedaan in fase A:** de hoogte van de bui (`radar_tar_echotopheight_5min`, dagbestanden van 6 tot 18 MB
vanaf 2016) en de uurgegevens van de stations voor de trainingsjaren.

## Gereedschap voor fase B (15 december 2026)

Op verzoek van Ima ("Ja, installeer") staan op de laptop pysteps 2.1.0, LightGBM 4.7.0, scikit-learn 1.10.0, scipy
1.18.1 en scikit-image 0.26.0 (die laatste gebruikt pysteps om buien te herkennen), met wat ze zelf meebrengen (onder
meer xarray, netCDF4, OpenCV en pyproj; 23 pakketten in totaal). numpy, h5py en pandas zijn niet gewijzigd, en het
ophalen liep tijdens het installeren door. In `backend/pyproject.toml` staan ze als de groep `onderzoek`; de server
installeert die groep niet.

Proef op één uitgifte (5 juli 2021 05:55 UTC, uit het radarbestand van 4 juli), alleen om te zien dat alles
samenwerkt:

- Beweging uit de laatste vier beelden (Lucas-Kanade) in 2 s: mediaan 3 cellen per 5 minuten (36 km/u), van 1,8 tot
  7,9 over het rooster. Twee uur verplaatsen in 3 tot 4 s. Raakscore vanaf 0,1 mm/u op de kaart na 30, 60 en 120
  minuten: blijft hangen 0,38, 0,26 en 0,12; verplaatst 0,51, 0,41 en 0,25.
- Buien herkennen (`pysteps.feature.tstorm`): 4 kernen in 0,8 s.
- LightGBM: 200 bomen op 150.000 rijen met 20 kenmerken in 0,9 s.

Pysteps 2 werkt anders dan versie 1, waar de meeste voorbeelden en artikelen op geschreven zijn. De hulpfuncties en
de beweging nemen een xarray-dataset in plaats van een numpy-array (te maken met
`pysteps.xarray_helpers.convert_input_to_xarray_dataset`); de beweging komt terug als `velocity_x` en `velocity_y` in
die dataset, en het verplaatsen neemt nog gewoon arrays. In de beschrijving van het beeld mag `transform` niet `None`
zijn: weglaten. De projectie en de hoeken van de KNMI-radar staan in pysteps zelf (`import_knmi_hdf5`), in meters.

## Hersteld in het radararchief (15 december 2026, 22:20): de tijd van een beeld

Bij het nakijken van de stand bleek één dag mislukt (15 november 2020) en, erger, de tijd per beeld in de oude jaren
niet te kloppen.

- **De tijd.** Versie 1 van het archief nam als tijd van een beeld de eindtijd uit het bestand
  (`product_datetime_end`). In 2020 tot en met 2022 loopt die bij een kwart tot een derde van de beelden achter op de
  tijd in de bestandsnaam, tot ruim 5 minuten: op 4 juli 2021 bij 66 van de 288 beelden (hoogstens 258 s), en op 15
  november 2020 eindigt het beeld van 12:50 om 12:55:23, na dat van 12:55, waardoor die twee in de verkeerde volgorde
  stonden. In 2023 en 2024 scheelt het bij elk beeld een paar seconden (19 augustus 2023 en 15 juni 2024: hoogstens
  4 s). Vanaf 2025 zijn naam en eindtijd gelijk (12 april, 15 juli en 10 oktober 2025, 24 maart en 13 december 2026:
  geen enkel verschil). Van de 1.053 dagen die er stonden hadden er 1.052 tijden die niet op 5 minuten vielen.
- **Versie 2** neemt de tijd uit de bestandsnaam (altijd op 5 minuten) en bewaart begin en einde uit het bestand
  ernaast (`t0`, `t1`), plus het product per beeld (`p`). Alle dagen van versie 1 worden opnieuw gehaald, juni en juli
  2021 eerst; dat kost ±6 uur extra.
- **De steekproef verandert niet.** `meet_nowcast.py` leest de tijd ook uit het bestand, maar de steekproef begint in
  april 2025 en daar is die tijd gelijk aan de naam. De tussenstand blijft staan.
- **15 november 2020** mislukte op het beeld van 14:45: een noodproduct zonder ijkgegevens (`RAD_NL25_PCP_H1.5_NA`,
  over 10 minuten). De eenheid staat er niet bij, dus zo'n beeld wordt overgeslagen en in `meta` genoemd
  (`zonder_ijking`); de dag heeft 287 beelden.
- **Controle.** 13 december 2026 opnieuw gehaald geeft dezelfde beelden en tijden als versie 1. 4 juli 2021 geeft
  dezelfde beelden in dezelfde volgorde, nu met tijden op 5 minuten; de proef hierboven verandert dus niet.
- **Het product per beeld.** In 2020 en 2021 meestal `RAD_NL25_COR_H1.5_CM` en soms `..._NA` (3 van 288 op 4 juli
  2021, 11 van 287 op 15 november 2020); vanaf 2023 `RAD_NL25_COR_NA`. Wat CM en NA betekenen is niet nagezocht.
- **Grootte van de dagbestanden.** In augustus 2023 en juni 2024 nog 270 tot 280 MB per dag; 13 december 2026 is
  27 MB.

## Fase B (15 en 16 december 2026): nakijken, beweging en bronpunt, kenmerken

Uitgevoerd in de nacht van 15 op 16 december, na de kritische beoordeling in de vault (Regenapp - Onderzoek
regenverwachting twee uur, kritische beoordeling 15 december 2026). De punten K5, K8, K10, K11, K18 en K23 daaruit
zijn hier opgepakt.

### De vaste controle van het archief (`backend/tools/nowcast_controle.py`)

Elke radardag en elke HARMONIE-run krijgt een regel in `controle-radar.csv` of `controle-harmonie.csv` in de map van
het archief; wat afwijkt staat in de kolom `let_op`.

**Radar, juni en juli 2021 (61 dagen, 17.562 beelden).**

- Alle dagen in versie 2, tijden op 5 minuten. Eén dag mist 6 beelden (26 juli); de andere zijn compleet.
- Uitschieters: op 21 van de 61 dagen cellen boven 50 mm in 5 minuten, tot 96,9 mm. Wie de radar leest, kapt af op
  600 mm/u (`nowcast_kern.Radar.mmh`), zoals de server doet.
- Het bereik wisselt: op 9 dagen is het deel zonder meting een tijd 35 tot 85 % in plaats van 20 %. Een radar die
  uitvalt is in 2021 dus wel te zien, aan een groter gebied "buiten beeld". Een beeld telt alleen mee als het deel
  zonder meting hoogstens 3 procentpunt boven het laagste van die dag ligt (`Radar.usable`).
- 17 % van de beelden kwam laat af (eindtijd in het bestand meer dan een minuut na de naam).
- Eén beeld is verdacht leeg (1 juni 11:00: bijna droog tussen twee natte beelden).

**HARMONIE, alle 604 runs van 2021 die er op 15 december stonden.** Alle uren (1 tot en met 11), alle 43 velden,
vormen en waarden binnen de grenzen. In 2 runs (18 juni 18 UTC en 23 juni 06 UTC) daalt de som van de neerslag en van
de zon op een paar duizend cellen van het ene uur op het andere (tot 5,8 mm). Nagekeken tegen het bestand van het
KNMI: het zit in de bron, niet in onze opslag (grootste verschil tussen bron en opslag 0,005 mm, de afronding). Het
uur ervoor en erna komen daar kennelijk uit twee doorrekeningen. Uurwaarden uit de som worden daarom nooit negatief
gemaakt (`nowcast_kenmerken.hour_fields`). Een stap van één kwantum op en neer komt overal voor en is afronding.

### De kern: beweging, verplaatsen en bronpunt (`backend/tools/nowcast_kern.py`)

De beweging komt uit pysteps (Lucas-Kanade op de laatste vier beelden). De verplaatsing per stap is het schema van
pysteps (semi-Lagrangiaans, middelpunt van elke stap), uitgeschreven om hem per stap te kunnen bewaren. Het bronpunt
B van een cel is de plek waar de regen die over n stappen boven die cel is, nu hangt. `zelftest`:

- rooster: heen (eigen formule) en terug (pyproj) binnen 0,2 m; De Bilt ligt in cel rij 427, kolom 369;
- een vlek met 2 cellen per stap oost en 1 zuid ligt na 12 stappen precies 24 cellen oostelijker en 12 zuidelijker;
- bij een draaiende beweging ligt het bronpunt na 24 stappen binnen 0,01 cel van de exacte baan;
- pysteps vindt een opgelegde beweging van 3,00 oost en 1,00 noord terug als 3,00 en 1,00.

### Onze eigen verplaatsing tegen de radarverwachting van het KNMI (`backend/tools/nowcast_eigen.py`)

Op 43 dagen van de steekproef (16 uit leren, alle 27 uit kiezen die er waren, 23 buiig, 15 aaneengesloten, 5 droog;
903 uitgiften; de toetsperiode doet niet mee), met dezelfde stations, kaart en maten als `meet_nowcast.py`. De radar
van die dagen komt uit het archief.

**Het archief klopt met de steekproef.** De gemeten waarden op de stations uit het archief (versie 2) zijn op alle
1.126.944 vakjes gelijk aan die uit de steekproef: geen enkel verschil. Dat toetst de tijden en het rooster van het
archief voor 2025 en 2026.

**Onze verplaatsing is even goed als die van het KNMI.** Raakscore (CSI) op de stations, alleen waar elke methode een
verwachting heeft; tussen haakjes verwacht gedeeld door gemeten:

| minuten | radarverwachting KNMI | eigen verplaatsing | verschil, 90 %-interval |
|---|---|---|---|
| 5 tot 30, 0,1 mm/u | 0,77 (0,92) | 0,78 (0,95) | +0,01 [+0,01 +0,01] |
| 35 tot 60 | 0,60 (0,91) | 0,60 (0,94) | +0,00 [+0,00 +0,00] |
| 65 tot 90 | 0,50 (0,90) | 0,51 (0,93) | +0,00 [+0,00 +0,00] |
| 95 tot 120 | 0,44 (0,88) | 0,45 (0,90) | +0,00 [+0,00 +0,00] |
| 95 tot 120, 1 mm/u | 0,21 (0,76) | 0,21 (0,83) | +0,01 [+0,00 +0,01] |

Op de kaart na 120 minuten: FSS op 5 km 0,66 tegen 0,65 (0,1 mm/u) en 0,44 tegen 0,44 (1 mm/u); nat oppervlak 0,87,
0,78 en 0,70 (bij 0,1, 1 en 5 mm/u) tegen 0,84, 0,72 en 0,68. Onze verplaatsing verliest dus iets minder regen. De
mediane snelheid van de regen was 40 km/u. Na 120 minuten heeft 0,2 % van de kaart geen eigen verwachting omdat het
bronpunt buiten het radarbereik ligt.

**Twee eenvoudige meetlatten (K5): bijna de hele winst van de KNMI-menging zit in uitsmeren.**

- *kring*: regen als in een venster rond de plek minstens 30, 40 of 50 % van de cellen van de verplaatste regen nat
  is. Het venster groeit met de tijd vooruit (halve breedte 1 km per 10 minuten, dus 12 km na twee uur).
- *rek*: het natte gebied van de verplaatste regen opgerekt met 1, 2 of 3 km na twee uur.

Geen van beide gebruikt HARMONIE of leert iets; de getallen zijn vooraf gekozen en niet afgesteld.

| CSI, 0,1 mm/u | radar KNMI | gemiddelde menging | kring 30 % | kring 40 % | kring 50 % | rek 2 km |
|---|---|---|---|---|---|---|
| 5 tot 30 | 0,77 (0,92) | 0,78 (0,88) | 0,79 (1,03) | 0,79 (0,99) | 0,78 (0,94) | 0,78 (0,95) |
| 35 tot 60 | 0,60 (0,91) | 0,63 (0,91) | 0,62 (1,08) | 0,62 (0,99) | 0,61 (0,91) | 0,61 (1,09) |
| 65 tot 90 | 0,50 (0,90) | 0,55 (0,95) | 0,54 (1,10) | 0,54 (0,98) | 0,52 (0,88) | 0,52 (1,10) |
| 95 tot 120 | 0,44 (0,88) | 0,49 (1,00) | 0,49 (1,10) | 0,48 (0,96) | 0,46 (0,83) | 0,47 (1,19) |

| CSI, 1 mm/u | radar KNMI | gemiddelde menging | kring 30 % | kring 40 % | kring 50 % | rek 2 km |
|---|---|---|---|---|---|---|
| 35 tot 60 | 0,38 (0,84) | 0,42 (0,95) | 0,41 (1,11) | 0,40 (0,92) | 0,39 (0,77) | 0,39 (1,24) |
| 65 tot 90 | 0,27 (0,79) | 0,32 (0,90) | 0,31 (1,04) | 0,30 (0,82) | 0,28 (0,65) | 0,29 (1,24) |
| 95 tot 120 | 0,21 (0,76) | 0,27 (0,83) | 0,25 (0,95) | 0,24 (0,71) | 0,22 (0,53) | 0,23 (1,44) |

Verschil met de radarverwachting van het KNMI bij 95 tot 120 minuten en 0,1 mm/u: gemiddelde menging +0,05 [+0,04
+0,06], kring 30 % +0,04 [+0,03 +0,05], kring 40 % +0,03 [+0,03 +0,04], rek +0,02.

Op de kaart na 120 minuten (FSS op 5 km bij 0,1 en 1 mm/u; nat oppervlak bij 0,1, 1 en 5 mm/u):

| | FSS 0,1 | FSS 1 | oppervlak 0,1 | oppervlak 1 | oppervlak 5 |
|---|---|---|---|---|---|
| radarverwachting KNMI | 0,65 | 0,44 | 0,84 | 0,72 | 0,68 |
| gemiddelde menging | 0,69 | 0,49 | 0,98 | 0,87 | 0,31 |
| eigen verplaatsing | 0,66 | 0,44 | 0,87 | 0,78 | 0,70 |
| kring 30 % | 0,68 | 0,47 | 1,05 | 0,90 | 0,52 |
| kring 40 % | 0,67 | 0,46 | 0,91 | 0,68 | 0,31 |

Per soort dag, 65 tot 120 minuten, 0,1 mm/u: buiig radar 0,40, menging 0,46, kring 30 % 0,45, kring 40 % 0,44;
aaneengesloten radar 0,53, menging 0,57, kring 30 % 0,57, kring 40 % 0,56. In leren en kiezen apart is het beeld
hetzelfde.

Wat dit betekent:

- Een regel van drie regels code op de verplaatste radar haalt bij "regent het" 60 tot 100 % van de winst van het
  gemiddelde van de KNMI-menging. Wat HARMONIE en het mengen daar bovenop toevoegen is bij 0,1 mm/u hoogstens 0,01 en
  bij 1 mm/u ongeveer 0,02.
- De kring met 30 % houdt meer zware regen over dan het gemiddelde van de menging (0,52 tegen 0,31 van het oppervlak
  boven 5 mm/u), maar verwacht 10 % te veel regen.
- De lat die op 14 december is voorgesteld (10 % hoger dan de radarverwachting bij 60 tot 120 minuten) wordt door de
  kring met 30 % al bijna gehaald (+8 % en +11 %). Een eigen model moet dus de kring verslaan, niet de
  radarverwachting.
- Oprekken werkt slechter dan de kring: het voegt vooral vals alarm toe.

### De radar per tijdperk (K10): een eerste blik

Twee vergelijkingen, op de dagen die er zijn: juni en juli 2021 (alle 61 dagen) en de 43 steekproefdagen van 2025 en
2026 (natte dagen oververtegenwoordigd, andere maanden). De aantallen voor 2025 en 2026 zijn klein.

**Verdeling van de sterkte**, binnen de kaart van Nederland, mediaan per dag van de natte cellen: de laagste stap (0,12
mm/u) 38 % in 2021 tegen 29 % in mei tot en met augustus 2025; vanaf 1 mm/u 23 % tegen 22 %; vanaf 5 mm/u 4,5 %
tegen 3,3 %. Losse natte cellen zonder natte buur (ruis): 0,4 % tegen 0,1 %. De sterkte is dus vergelijkbaar; de
oude radar heeft meer ruis.

**Tegen de regenmeters** (uursommen van 33 KNMI-stations met een regenmeter, `daggegevens.knmi.nl`):

| | stationsuren | radar ziet van de natte uren | radar-nat maar droog in de meter | som radar / som meter | idem, uren vanaf 2 mm |
|---|---|---|---|---|---|
| juni en juli 2021, alle dagen | 46.368 | 79 % | 25 % | 0,92 | 0,74 |
| juni en juli 2021, natte dagen | 23.520 | 79 % | 21 % | 0,90 | 0,74 |
| 2025, steekproef (16 dagen) | 10.989 | 87 % | 17 % | 0,99 | 0,86 |
| 2025, april tot en met september (8 dagen) | 5.412 | 86 % | 20 % | 0,98 | 0,85 |
| 2026, januari tot en met mei (27 dagen) | 20.889 | 76 % | 14 % | 0,91 | 0,78 |

De radar van 2021 onderschat zware uren meer (0,74 tegen 0,85 in de zomer van 2025) en heeft iets meer uren die nat
zijn in de radar en droog in de meter. Het verschil is er, maar is niet groot. Een model dat op 2021 leert, leert
dus een radar die zware regen iets lager geeft dan die van nu. Dit moet opnieuw als de hele trainingsperiode en heel
2026 binnen zijn.

### De toetsperiode op slot (K8)

`meet_nowcast.py score --toets` weigert zolang `verificatie/nowcast/lat.md` niet bestaat, en een toetsdag bij naam
vraagt om `--toets`. Dat bestand is het besluit van Ima over wanneer een methode wint.

### De hoogte van de buien (`nowcast_archief.py hoogte`)

Dataset `radar_tar_echotopheight_5min`: per kalenderdag (00:00 tot 23:55 UTC) 288 beelden op hetzelfde rooster, met de
hoogte tot waar de radar nog neerslag ziet (de top van de 7 dBZ-echo). Het dagbestand is 12 tot 15 MB; bewaard in
tienden van een km is een dag 6 tot 9 MB (meer dan de 1 tot 2 MB waar ik van uitging; drie jaar is ±9 GB). Het
product dekt 49 % van het radarrooster, dus ver buiten Nederland is de hoogte onbekend. Er komen waarden tot 25,4 km
voor; boven 18 km wordt afgekapt. Opgehaald: 31 mei tot en met 1 augustus 2021 (63 dagen). Controle op 4 juli 2021,
14:00 UTC: waar het droog is heeft 2 % van de cellen een echo; bij regen van 1 tot 5 mm/u 96 %, met een mediane hoogte
van 4,7 km; boven 20 mm/u 7,2 km.

### De kenmerken (`backend/tools/nowcast_kenmerken.py`)

Per plek P, moment van uitgifte (elk half uur) en aantal minuten vooruit (15, 30, ... 120) een rij van 170
kenmerken, met wat er daarna op P viel. Bestanden per radardag in `backend/data/onderzoek/kenmerken/v1/` (niet in
git).

| Groep | Aantal | Wat erin zit |
|---|---|---|
| De regen rond het bronpunt en de plek, nu | 20 | sterkte bij B (dat is de verwachting van alleen verplaatsen); gemiddelde, nat deel en hoogste sterkte binnen 3, 10 en 30 km van B; het deel vanaf 1 mm/u; hetzelfde op P zelf |
| De bui en de kern | 15 | de bui (aaneengesloten vanaf 0,5 mm/u) en de felle kern (vanaf 5 mm/u) waar B in of bij ligt: afstand tot de rand, oppervlak, hoogste en gemiddelde sterkte, langgerekt of rond, aantal binnen 50 km; over het hele beeld het natte deel en het aantal buien en kernen |
| Hoe het veranderde, meebewegend | 73 | dezelfde getallen voor hetzelfde stukje lucht 15, 30, 60 en 120 minuten geleden, de verschillen met nu, de groei van het oppervlak van bui en kern, of de groei versnelt, en hoe lang er al een bui bij dit stukje lucht ligt |
| Beweging | 7 | snelheid en richting bij B, de mediane snelheid, het verschil met een half uur geleden, en hoe goed verplaatsen het afgelopen half uur en uur rond B werkte |
| De hoogte van de bui | 9 | de top van de radarecho bij B, de hoogste en gemiddelde binnen 3 en 10 km, het deel hoger dan 6 km, en de verandering in een kwartier en een half uur |
| Tijd en plek | 7 | zonnetijd en dag van het jaar op het doeltijdstip, land of zee, afstand tot de kust, hoogte van het land |
| HARMONIE: regen | 12 | de regen van het model op P nu en in het uur van het doeltijdstip, gemiddeld en nat deel binnen 10 en 30 km, of die toeneemt, en of het model nu natter of droger is dan de radar; de leeftijd van de run |
| HARMONIE: de lucht | 27 | korrelhagel in de kolom, bewolking per laag, wolkenbasis, menglaag, temperatuur en dauwpunt, het verschil tussen grond, 2 m en 300 m, vocht, wind op 10 en 300 m en het verschil, windstoten, waar de wind samenkomt, druk en drukverandering, zon, warmte en verdamping |

Van HARMONIE telt alleen de nieuwste run die er op het moment van uitgifte al was (2,5 uur na de tijd van de run);
bij de herberekening is die run 2,5 tot 8,5 uur oud. De stationsmetingen zitten er nog niet in; de uurgegevens van
alle stations voor oktober 2020 tot en met oktober 2023 en voor 2026 staan wel klaar in
`backend/data/onderzoek/archief/stations/`.

**De plekken.** Per uitgifte een rooster van 6 km over de kaart (50,4 tot 54,0 N, 2,6 tot 7,8 O) met een willekeurige
verschuiving. Daaruit 40 plekken met regen binnen 30 km van de plek of van een van de bronpunten, en 10 droge
plekken. Elke rij heeft een gewicht (hoeveel plekken van het rooster ze vertegenwoordigt), zodat gewogen tellingen
voor de hele kaart gelden.

**Zelftest** (`nowcast_kenmerken.py zelftest`), op verzonnen regen. Veertig vlekken die alleen schuiven: beweging
2,00 oost en 1,00 noord teruggevonden, het gemiddelde binnen 10 km en het oppervlak van de bui veranderen 0 % in een
uur, en de verplaatste regen is gelijk aan wat er valt. Dezelfde vlekken die 30 % per uur groeien: het gemiddelde
groeit 52 %, het oppervlak neemt toe, en verplaatsen zit er 53 % naast.

**Juni en juli 2021.** 61 dagen, 2.894 uitgiften, 1.147.270 rijen, 325 MB. Rekentijd 5,0 s per uitgifte op één kern
(6,5 s met vier processen tegelijk); de twee maanden kostten 78 minuten. Gewogen is 7,0 % van de uitkomsten nat,
2,2 % vanaf 1 mm/u en 0,42 % vanaf 5 mm/u. Onbekend (NaN): de hoogte in 4 tot 5 % van de rijen (buiten het bereik van
dat product), HARMONIE in 0,8 %. Dagen met minder dan 48 uitgiften zijn de dagen die de controle al aanwees
(wisselend bereik, ontbrekende beelden).

Alleen verplaatsen op de plekken van de tabel (gewogen, CSI bij 0,1 mm/u): 0,69 na 15 minuten, 0,58 na 30, 0,46 na
60, 0,39 na 90 en 0,34 na 120; blijft hangen 0,55, 0,43, 0,33, 0,28 en 0,24. De samenhang van de regen binnen 10 km
van het bronpunt met hetzelfde stukje lucht eerder (4 juli): 0,94 na 15 minuten, 0,79 na 30, 0,61 na 60 en 0,42 na
120. Geen enkel kenmerk hangt verdacht sterk samen met de uitkomst (op 4 juli hoogstens 0,61).

### Uitgeschreven voorbeelden (`backend/tools/nowcast_voorbeeld.py`)

Acht voorbeelden met zes beelden elk (een uur en een half uur eerder, nu met plek en bronpunt, alleen verplaatst,
gemeten, HARMONIE) en de belangrijkste kenmerken in gewone woorden, in `qa/nowcast-onderzoek/voorbeelden/`
(niet in git). Alle acht zijn naast de tekst gelegd: plek, bronpunt, richting en afstand kloppen met het beeld, en de
getallen over de bui passen erbij. Twee bevindingen:

- **Radarruis in de uitkomst.** Het voorbeeld van regen die ontstond waar niets onderweg was (12 juli 2021, 23:00
  UTC, bij Luik) is geen regen: vijf cellen zijn één beeld lang nat (0,6 tot 1,9 mm/u), en vijf minuten ervoor en erna
  is er niets. Geteld over de twee maanden: van alle natte uitkomsten is 0,9 % zo'n vlekje van één beeld (vanaf 1 mm/u
  0,1 %), maar van de gevallen "nat terwijl er binnen 30 km van het bronpunt niets was" 12 % (134 van 1.085). De
  uitkomst moet daarvan worden opgeschoond voordat een model leert wanneer regen ontstaat.
- **Ruis boven zee.** Een voorbeeld op de Noordzee (25 juli) ligt in lichte, korrelige regen met strepen die geen
  regen zijn. De kaart waarbinnen plekken gekozen worden loopt ver buiten Nederland; voor het trainen is het beter de
  plekken te beperken tot waar de radar goed is.

### Wat fase B niet heeft gedaan

- De kenmerken voor alle trainingsjaren: het archief is nog niet compleet (radar opnieuw gehaald sinds 15 december
  22:20; HARMONIE op de server loopt). Het is alleen nog rekentijd: 6,5 s per uitgifte met vier processen tegelijk, dus
  ±24 uur voor drie jaar.
- De stations als kenmerken.
- ANVIL en LINDA uit pysteps als extra meetlat.
- De maten van de gebruiker (blijft het droog, wanneer begint het) en de regenmeter als tweede waarheid.

### Een proef van de hele keten: een eerste model (`backend/tools/nowcast_model.py proef`)

Dit is geen uitkomst van het onderzoek. Het is een proef of de keten van archief tot model werkt en of er niets lekt.
Leren op juni 2021 (565.324 rijen op 30 dagen, waarvan 6 dagen apart om het aantal bomen te bepalen), controleren op
juli 2021 (581.946 rijen op 31 dagen): één zomer, één maand om te leren, plekken over de hele kaart inclusief zee,
en geen dag uit 2026. Het model (LightGBM, ±100 bomen) geeft een getal tussen 0 en 1. Per aantal minuten vooruit staat
daar een drempel op waarbij er op de leerdagen evenveel regen verwacht wordt als er viel. Alles gewogen; het interval
komt uit hele dagen.

CSI op de controledagen, gemiddeld over 75 tot 120 minuten; tussen haakjes verwacht gedeeld door gemeten:

| | 0,1 mm/u | verschil met alleen verplaatsen | 1 mm/u | verschil |
|---|---|---|---|---|
| alleen verplaatsen | 0,35 (0,98) | | 0,21 (0,93) | |
| een drempel op het natte deel binnen 10 km van het bronpunt | 0,39 (1,01) | +0,04 [+0,04 +0,05] | 0,25 (1,01) | +0,04 [+0,03 +0,05] |
| model: de regen rond bronpunt en plek, nu (20 kenmerken) | 0,42 (1,04) | +0,07 [+0,06 +0,08] | 0,27 (0,95) | +0,06 [+0,03 +0,07] |
| + de bui en de kern (35) | 0,42 (0,99) | +0,06 | 0,27 (0,93) | +0,06 |
| + hoe het veranderde, meebewegend (108) | 0,43 (0,99) | +0,08 [+0,07 +0,09] | 0,29 (0,87) | +0,08 [+0,06 +0,09] |
| + beweging (115) | 0,43 (0,99) | +0,08 | 0,29 (0,89) | +0,08 |
| + de hoogte van de bui (124) | 0,43 (0,97) | +0,08 | 0,29 (0,87) | +0,08 |
| + tijd en plek (131) | 0,43 (0,97) | +0,08 | 0,29 (0,88) | +0,08 |
| + HARMONIE: regen (143) | 0,44 (1,01) | +0,08 | 0,30 (0,91) | +0,09 |
| + HARMONIE: de lucht (170) | 0,44 (1,00) | +0,09 [+0,07 +0,10] | 0,30 (0,93) | +0,09 [+0,06 +0,11] |

Per aantal minuten, 0,1 mm/u: alleen verplaatsen 0,69 (15 min), 0,44 (60), 0,31 (120); het volledige model 0,71,
0,51 en 0,41.

Waar het volledige model op leunt (aandeel in de winst van de bomen), bij 0,1 mm/u: het natte deel binnen 10 km van
het bronpunt 45 % en binnen 30 km 34 %; per groep de regen rond bronpunt en plek 84 %, hoe het veranderde 5 %,
HARMONIE samen 5 %, de bui en de kern 2 %, de hoogte 2 %. Bij 1 mm/u: het deel vanaf 1 mm/u binnen 30 en 10 km 38 %
en 23 %, het gemiddelde binnen 30 km 12 %; per groep 78 %, 7 %, 7 %, 4 % en 3 %.

Wat hieruit te lezen is, en wat niet:

- De keten werkt en er lekt niets: de winst is van een geloofwaardige grootte en komt uit kenmerken waar je het
  verwacht.
- Het grootste deel van de winst is weer het uitsmeren: het model leunt voor 80 % op het natte deel rond het
  bronpunt, en een enkele drempel daarop haalt al de helft van de winst. Dit is de zorg uit K2 van de kritische
  beoordeling, nu gemeten: een hogere raakscore op een plek zegt nog niets over de kaart.
- Wat er bovenop komt van "hoe de bui veranderde" is ongeveer +0,015 (0,1 mm/u) tot +0,02 (1 mm/u), en van HARMONIE
  +0,01. Klein, in lijn met wat anderen vonden. De hoogte van de bui en de vorm van de bui voegen in deze proef
  niets meetbaars toe. De verschillen tussen opeenvolgende regels zijn niet apart getoetst en met één maand leren kan
  dit nog verschuiven.
- Niet gedaan: de kaart die dit model geeft (nat oppervlak, FSS), dezelfde maat op de stations van de steekproef, en
  de vergelijking met de kring uit `nowcast_eigen.py` op dezelfde dagen. Dat hoort bij fase C.

### Rekentijd (K23): een eerste schatting

Gemeten op de laptop, op één kern: beweging en verplaatsing 2,2 s per uitgifte, alle kenmerken 5,0 s per uitgifte
(voor 50 plekken; de kaarten waaruit ze komen worden voor het hele beeld berekend), het model 109.000 rijen per
seconde. Voor één plek is het model dus direct klaar. Voor de hele kaart (154.775 cellen binnen de kaart, 24 tijden
vooruit) zijn het 3,7 miljoen rijen per drempel: 34 s op één kern van de laptop, en de server is langzamer en heeft er
twee. Dat past niet in een ritme van 5 minuten. Met acht tijden vooruit en cellen van 2 km zijn het 310.000 rijen,
±3 s per drempel. Voor de kaart is dus een grover rooster nodig, of de aanpak bui voor bui uit het plan. Niet op de
server zelf gemeten.

## Besluiten voor fase C (16 december 2026)

Ima, 16 december 2026, 20:30: "Akkoord met al je adviezen, ga zo door". Daarmee liggen vast:

1. **Het model wordt gemeten tegen het venster**, niet alleen tegen de radarverwachting: regen als in een venster rond de plek genoeg van de verplaatste regen nat is (halve breedte 1 km per 10 minuten vooruit). Het venster wordt op dezelfde manier afgesteld als het model (evenveel regen verwacht als er valt), en de vaste varianten met 30 en 40 procent staan ernaast.
2. **De kaart telt vanaf het begin mee**: nat oppervlak en FSS van de kaart die het model maakt, naast die van de radarverwachting en het venster.
3. **Fase C is geslaagd** als het model na 60 tot 120 minuten op een plek minstens 0,02 hoger scoort (CSI) dan het afgestelde venster, met een 90 %-interval (bootstrap over dagen) dat boven 0 blijft, bij 0,1 en bij 1 mm/u, en als de kaart niet vager is dan die van de radarverwachting: FSS op 5 km niet lager, en het natte oppervlak boven 5 mm/u minstens dat van de radarverwachting. Dit is de maat voor beslissing 1, niet de lat voor de toetsperiode.
4. **Radarruis in de uitkomst telt niet als regen**: een natte cel op het doeltijdstip waar 5 minuten ervoor en erna binnen 2 km niets nat is.
5. **Alleen plekken in Nederland met een rand van 30 km** (81.000 km2), niet de hele kaart tot ver op zee. De grens komt uit kaart.js (CBS).
6. **Instellingen kiezen binnen de trainingsjaren**: steeds één van de drie jaren (oktober tot en met september) apart houden. Januari tot en met mei 2026 laat daarna alleen zien of het geleerde overdraagt naar de radar en de HARMONIE van nu.
7. **Een eigen KNMI-sleutel voor het onderzoek**: maakt Ima aan; tot dan blijft het tempo laag.

Niet nu: de lat voor de toetsperiode (na fase C), een kopie van het archief (als het compleet is), pushen.

## Fase C (16 en 17 december 2026): het model op een plek, de kaart en 2026

Uitgevoerd volgens de besluiten hierboven, met `backend/tools/nowcast_fasec.py`. De verslagen staan in
`backend/data/onderzoek/fasec/` (kruis.txt, kaart.txt, stations2026.txt; niet in git).

### De gegevens

Kenmerken versie 2 voor alle drie de trainingsjaren: 1.094 dagen (7 oktober 2022 had geen bruikbaar radarbeeld),
een uitgifte per uur, 9.295.812 rijen, 189 kenmerken, 2,5 GB. Rekentijd ruim tien uur met drie tot zes processen. Eén
herberekende HARMONIE-run (4 juni 2022, 00 UTC) mislukte op de server drie keer en ontbreekt; voor die uren is
HARMONIE onbekend. Het archief is compleet: radar 2.265 dagen, HARMONIE 4.379 herberekende runs en 2.498 runs van
2026, de hoogte van de buien 1.445 dagen, de stations 49 maanden. De server is klaar en heeft alles opgeruimd (1 MB
over); de dienst staat stil maar is nog niet verwijderd (zie onder).

### Stap 3: het model, steeds met één jaar apart

LightGBM per drempel, geleerd op twee jaren (35 % van de rijen per dag), gescoord op het derde jaar. Twee instellingen
vergeleken (63 bladeren tegen 255 bladeren met grotere bladeren); het verschil was klein en de grote is gekozen op de
logloss. De drempel staat zo dat er op de leerdagen evenveel regen verwacht wordt als er valt.

CSI na 60 tot 120 minuten, alle drie de jaren samen (tussen haakjes verwacht gedeeld door gemeten per jaar ±1,0):

| | 0,1 mm/u | verschil met het venster [90 %] | 1 mm/u | verschil [90 %] |
|---|---|---|---|---|
| alleen verplaatsen | 0,413 | -0,035 | 0,228 | -0,039 |
| venster, afgesteld | 0,448 | | 0,267 | |
| venster 30 % | 0,448 | +0,000 | 0,271 | +0,003 |
| model | 0,507 | **+0,059 [+0,056 +0,062]** | 0,328 | **+0,061 [+0,056 +0,066]** |

Per jaar bij 0,1 mm/u: J1 0,503 tegen 0,455 voor het venster, J2 0,452 tegen 0,378, J3 0,557 tegen 0,500. Bij 1
mm/u: 0,340 tegen 0,276, 0,297 tegen 0,236, 0,342 tegen 0,283. Het model wint in elk jaar en op elk aantal minuten
vanaf 30. Na 15 minuten scoort het bij 0,1 mm/u iets beter dan het venster en bij 1 mm/u gelijk of iets slechter (J1
0,572 tegen 0,581).

### Stap 4: welke gegevens ertoe doen

Telkens een groep erbij, met dezelfde instelling, steeds een jaar apart (20 % van de rijen). CSI na 60 tot 120
minuten en wat de stap toevoegt [90 %]:

| | 0,1 mm/u | stap erbij | 1 mm/u | stap erbij |
|---|---|---|---|---|
| venster, afgesteld | 0,447 | | 0,266 | |
| radar: de regen nu, rond bronpunt en plek | 0,474 | +0,027 tegen het venster | 0,290 | +0,024 tegen het venster |
| + de bui en de kern | 0,475 | +0,001 [-0,000 +0,002] | 0,290 | +0,001 [-0,002 +0,004] |
| + hoe de bui veranderde (meebewegend) | 0,485 | **+0,010 [+0,008 +0,012]** | 0,302 | **+0,012 [+0,008 +0,015]** |
| + beweging | 0,488 | +0,003 [+0,002 +0,004] | 0,304 | +0,002 [-0,001 +0,005] |
| + hoogte van de bui | 0,491 | +0,002 [+0,001 +0,004] | 0,309 | +0,005 [+0,002 +0,008] |
| + tijd en plek | 0,491 | -0,000 | 0,306 | -0,004 |
| + stations | 0,491 | +0,000 | 0,306 | +0,000 |
| + HARMONIE: regen | 0,502 | **+0,011 [+0,009 +0,012]** | 0,321 | **+0,015 [+0,012 +0,019]** |
| + HARMONIE: de lucht | 0,504 | +0,003 [+0,001 +0,004] | 0,323 | +0,001 [-0,001 +0,004] |

Wat het volledige model het meest gebruikt (aandeel in de winst van de bomen, drie jaren samen): bij 0,1 mm/u het
natte deel binnen 30 km van het bronpunt 32 %, het venster 24 %, het natte deel binnen 10 km 21 %; per groep de regen
nu 82 %, hoe de bui veranderde 4 %, HARMONIE samen 7 %. Bij 1 mm/u het deel vanaf 1 mm/u binnen 10 km 21 %, het
gemiddelde binnen 30 km 19 %, binnen 10 km 14 %; de regen nu 72 %, de bui 7 %, hoe de bui veranderde 6 %, HARMONIE
8 %.

Wat dit zegt:

- De grootste stap is dat het model de regen van nu slimmer leest dan het venster (+0,024 tot +0,027): niet één vaste
  drempel op het natte deel, maar een afweging van het natte deel en de sterkte op meerdere afstanden, per aantal
  minuten vooruit.
- Hoe de bui veranderde (Ima's idee) voegt daar +0,010 tot +0,012 aan toe, en HARMONIE-regen +0,011 tot +0,015. Beide
  zijn duidelijk groter dan het toeval. De hoogte van de bui voegt +0,002 tot +0,005 toe. De vorm van de bui, de
  stations, tijd en plek en de rest van HARMONIE voegen niets meetbaars toe.

### Stap 5: de kaart

Op 20 natte dagen per jaar, elke drie uur, alle cellen in Nederland (42.000), met per jaar het model dat dat jaar niet
zag: 441 uitgiften. FSS op 5 km en nat oppervlak gedeeld door gemeten:

| | 0,1 mm/u FSS | oppervlak | 1 mm/u FSS | oppervlak | 5 mm/u FSS | oppervlak |
|---|---|---|---|---|---|---|
| 30 min, verplaatst | 0,88 | 0,98 | 0,74 | 0,96 | 0,42 | 0,86 |
| 30 min, venster | 0,88 | 1,01 | 0,73 | 1,02 | | |
| 30 min, model | 0,90 | 1,05 | 0,77 | 1,07 | **0,36** | **0,59** |
| 60 min, verplaatst | 0,80 | 0,95 | 0,60 | 0,94 | 0,24 | 0,83 |
| 60 min, model | 0,84 | 1,09 | 0,67 | 1,16 | 0,30 | 1,07 |
| 120 min, verplaatst | 0,70 | 0,90 | 0,42 | 0,79 | 0,11 | 0,72 |
| 120 min, venster | 0,71 | 1,00 | 0,46 | 0,97 | | |
| 120 min, model | 0,77 | 1,14 | 0,58 | 1,19 | 0,20 | 0,83 |

De kaart van het model is op elke schaal en elk tijdstip minder vaag dan die van de verplaatste radar, behalve bij
zware regen na 30 minuten. Daar is ze slechter (FSS 0,36 tegen 0,42, oppervlak 0,59 tegen 0,86). Van 60 tot 120
minuten houdt het model meer zware regen over dan verplaatsen. Wel is de kaart op deze natte dagen te nat: 9 tot 19 %
meer nat oppervlak dan gemeten bij 0,1 en 1 mm/u (de drempel is afgesteld op alle dagen samen).

### Stap 6: 2026 naast het KNMI

De 50 kiesdagen van januari tot en met mei 2026, op de 52 stations van de steekproef, met de radar van nu en de
HARMONIE van elk uur (het model leerde op de herberekening). Waarheid: de radar zoals de steekproef hem mat. CSI na 60
tot 120 minuten (verwacht gedeeld door gemeten):

| | 0,1 mm/u | verschil met het venster [90 %] | 1 mm/u | verschil [90 %] |
|---|---|---|---|---|
| KNMI-nowcast (de app nu) | 0,450 (0,87) | -0,041 | 0,193 (0,72) | -0,036 |
| KNMI-menging, gemiddelde | 0,500 (0,96) | +0,009 [+0,003 +0,013] | 0,253 (0,83) | +0,024 [+0,002 +0,046] |
| KNMI-menging, één lid | 0,471 (0,92) | -0,020 | 0,196 (0,85) | -0,034 |
| alleen verplaatsen | 0,458 (0,94) | -0,033 | 0,198 (0,78) | -0,032 |
| venster, afgesteld | 0,491 (1,05) | | 0,230 (0,87) | |
| model | **0,532** (1,04) | **+0,041 [+0,030 +0,051]** | **0,272** (0,74) | **+0,042 [+0,013 +0,066]** |

Per soort dag, 60 tot 120 minuten: bij aaneengesloten regen haalt het model 0,603 en 0,346, tegen 0,525 en 0,224 voor
de KNMI-nowcast en 0,572 en 0,323 voor het gemiddelde van de menging. Bij buien bij 0,1 mm/u 0,462 tegen 0,383 en
0,437; bij buien vanaf 1 mm/u wint niemand: model 0,189, menging 0,189, venster 0,191, nowcast 0,166.

Het geleerde draagt over, maar met minder winst dan op de trainingsjaren (+0,041 tegen +0,06), en bij 1 mm/u verwacht
het model in 2026 te weinig regen (0,74). In de eerste 15 minuten bij 1 mm/u is het model slechter dan de nowcast
(0,580 tegen 0,606).

### Beslissing 1, getoetst aan de afgesproken maat

- **Op een plek, na 60 tot 120 minuten, tegen het venster:** +0,059 en +0,061 op de trainingsjaren, +0,041 en +0,042 op
  2026, alle intervallen boven 0. De lat was 0,02. **Gehaald.**
- **De kaart:** FSS op 5 km hoger dan verplaatsen bij 0,1 en 1 mm/u op elk tijdstip; bij zware regen boven 5 mm/u van 60
  tot 120 minuten meer oppervlak en hogere FSS dan verplaatsen. **Gehaald**, met twee kanttekeningen: bij 5 mm/u na 30
  minuten is de kaart slechter, en de kaart is op natte dagen 9 tot 19 % te nat.
- Fase C is daarmee volgens de afgesproken maat geslaagd. De toetsperiode is niet geopend.

### Wat nog openstaat en wat opviel

- De drempel van het model draagt niet volledig over naar 2026 (te weinig regen bij 1 mm/u). Afstellen op 2026 kan
  pas met een aparte periode, want de kiesdagen zijn nu bekeken.
- Het model voor 5 mm/u op alle drie de jaren stopte na 3 bomen met de gekozen instelling (255 bladeren met grote
  bladeren); opnieuw geprobeerd op 17 december: weer 3 bomen. Met de kleinere instelling (63 bladeren) 89 bomen; dat
  model staat nu in `model_eind_5.0.txt`. De modellen zonder één jaar (gebruikt voor de kaart) hadden 45 tot 55 bomen.
- De eerste 15 tot 30 minuten: daar wint het model niet of nauwelijks. Voor de app ligt het voor de hand de eerste
  kwartier de verplaatste radar te houden.
- De opschoning van radarruis veranderde in de trainingsjaren weinig (op 4 juli 2021 3 van 1.860 natte uitkomsten).
- Niet gedaan: het model op de server (rekentijd), het model voor de kaart bui voor bui, en ANVIL en LINDA als extra
  meetlat.

### De server

De tijdelijke dienst `regen-onderzoek-harmonie` is klaar (alle 6.952 runs verwerkt en opgehaald, 1 MB over) en staat
stil. Verwijderen van de dienst en `/opt/regen/onderzoek` lukte op 17 december 12:55 niet: vanaf het netwerk waar de
laptop toen op zat, was de server niet te bereiken (ssh liep vast; api.regenapp.nl gaf een certificaat dat het netwerk
zelf plaatste). De bewaking op GitHub meldde geen storing. Gedaan op 17 december vanaf een ander netwerk: de dienst
en `/opt/regen/onderzoek` zijn weg, `regen-backend` en `regen-modellen` draaien, `/health` geeft 200. De bewaarde neerslag
van de app in `/var/lib/regen/onderzoek/harmonie` en `harmonie_eps` (het besluit van 14 december) is niet aangeraakt.

## Na fase C (17 december 2026): voorstel voor de lat

Het voorstel voor de lat van de toetsperiode staat in `verificatie/nowcast/lat-voorstel.md`; het is nog niet bevestigd door Ima,
dus `lat.md` bestaat niet en de toetsperiode blijft dicht. Het vervolgplan (de drempel bijstellen op de kiesdagen, de toets,
de kaart, meedraaien op de server, de app, een neuraal netwerk en een toernooi van richtingen) staat in de vault:
Regenapp - Onderzoek regenverwachting twee uur, vervolgplan 17 december 2026.

### De drempels bijgesteld op de kiesdagen van 2026 (17 december 2026)

`nowcast_fasec.py drempel2026`. Het model zelf verandert niet; alleen de drempel per aantal minuten vooruit is opnieuw
bepaald op de 50 kiesdagen (stations van de steekproef), zo dat er evenveel regen verwacht wordt als er viel. Voor het
venster hetzelfde. Om te zien of dat niet toevallig goed uitpakt: afgesteld op de ene helft van de dagen, gescoord op
de andere, en omgekeerd. CSI na 60 tot 120 minuten (verwacht gedeeld door gemeten):

| | oude drempel | afgesteld op de andere helft |
|---|---|---|
| model, 0,1 mm/u | 0,532 (1,04) | 0,527 (1,01) |
| venster, 0,1 mm/u | 0,491 (1,05) | 0,487 (1,00) |
| model, 1 mm/u | 0,272 (0,74) | 0,293 (1,07) |
| venster, 1 mm/u | 0,230 (0,87) | 0,234 (1,00) |

Bij 1 mm/u ging de drempel van het model van ±0,30 naar ±0,24: het model verwachtte te weinig regen, en dat is
verholpen. De raakscore steeg daar van 0,272 naar 0,293; het verschil met het venster is nu +0,040 bij 0,1 mm/u en
+0,059 bij 1 mm/u. De nieuwe drempels (bepaald op alle 50 dagen) staan in `fasec/drempels_2026.json` en zijn de
drempels waarmee de toetsperiode gescoord wordt. De toetsperiode is niet geopend.

### Waar het model fout zit (17 december 2026)

Foutenanalyse op de drie trainingsjaren, per jaar het model dat dat jaar niet zag, 60 tot 120 minuten, gewogen. De
situatie volgt uit kenmerken die bij uitgifte bekend zijn (regen bij het bronpunt en binnen 10 en 30 km ervan).

| situatie | plekken | missers 0,1 mm/u | vals alarm 0,1 | CSI als deze fouten weg waren | missers 1 mm/u | vals alarm 1 |
|---|---|---|---|---|---|---|
| geen regen binnen 30 km van het bronpunt | 55,5 % | 7,4 % | 0,6 % | 0,525 | 2,2 % | 0,1 % |
| regen op 10 tot 30 km | 20,7 % | 24,7 % | 4,2 % | 0,574 | 9,0 % | 0,6 % |
| vlak naast de regen (binnen 10 km) | 15,2 % | 52,8 % | 38,2 % | 0,704 | 37,6 % | 11,1 % |
| bronpunt nat | 7,5 % | 14,8 % | 56,7 % | 0,631 | 50,9 % | 88,1 % |
| bron buiten of aan de rand van de radar | 1,0 % | 0,3 % | 0,3 % | 0,507 | 0,3 % | 0,1 % |

CSI nu 0,506 (0,1 mm/u) en 0,328 (1 mm/u). Bij 1 mm/u, bronpunt nat: 41,0 % van de missers en 41,6 % van het vals alarm
waar het bronpunt nat is maar onder 1 mm/u, 9,9 % en 46,5 % waar het vanaf 1 mm/u is. De fouten zitten dus aan de rand
van bestaande regen en in de sterkte van regen die aankomt; regen die uit het niets ontstaat is 7 % van de missers.

Nagekeken voor het rapport met acht experimenten (vault, `Regenapp_acht_experimenten.md`): de radarbestanden bevatten
sinds de wijziging van 31 januari 2023 een kwaliteitsveld (`image2`, QUALITY) en een correctieveld (`image3`,
ADJUSTMENT_FACTOR in dB); gezien op 5 juli 2023, 5 december 2024 en 5 mei 2026, niet op 5 juli 2022. Het archief
bewaart alleen `image1`. De beoordeling per experiment en het aangepaste toernooiplan staan in de vault.

## Het toernooi (17 en 18 december 2026)

Ima wilde het model van fase C verder verbeteren voordat de toetsperiode opengaat: veel verbeteringen klein proberen en
de beste bevestigen. Het plan staat in de vault (Regenapp - Onderzoek regenverwachting twee uur, toernooiplan 17 december
2026), het script is `backend/tools/nowcast_toernooi.py`.

- Zoekdagen: één op de drie weken van de trainingsjaren (366 dagen). Bevestigingsdagen: de andere twee (728 dagen).
- Ronde 1, op de zoekdagen: 50 % van de rijen per dag, daarvan de helft om van te leren. Elke configuratie leert drie
  keer op twee jaren en wordt gescoord op het derde.
- Het hoofdgetal: het verschil in CSI met de basis (het model van fase C) na 60 tot 120 minuten, gemiddeld over 0,1 en
  1 mm/u, gepaard op dezelfde rijen. Het 90 %-interval komt uit een bootstrap over dagen. De ruis: de basis met een
  ander zaad. Een winnaar ligt meer dan twee keer de ruis boven de basis en het interval ligt boven 0 (`*`).

### Versie 3 van de kenmerken: drie nieuwe groepen

Drie bouwers (agents, elk in een eigen worktree en elk nagekeken door een tweede agent) maakten elk een groep kenmerken,
als losse module die `nowcast_kenmerken.py` inlaadt via `REGEN_EXTRA`:

- A, routes en randen (`nowcast_extra_a.py`, 26 kenmerken `xa_`): de beweging nog drie keer bepaald (10 en 20 minuten
  tussen de beelden, en op een afgevlakt beeld) en het verschil met het gewone bronpunt, langs en dwars op de beweging;
  een waaier van 17 routes rond het bronpunt; het venster half en dubbel zo groot en als rechthoek langs de beweging.
- B, groei en afname (`nowcast_extra_b.py`, 60 kenmerken `xb_`): groei op een vaste plek, hoe goed verplaatsen net
  werkte met de beste verschuiving, buien volgen met samensmelten en splitsen, 180 minuten terug, groei in de hoogte.
- C, buienlijnen en HARMONIE langs de route (`nowcast_extra_c.py`, 23 kenmerken `xc_`). De drie kenmerken die twee
  HARMONIE-runs vergelijken doen niet mee: in de herberekening kan de oudere run altijd worden teruggerekend, in 2026 niet.

Versie 3 heeft de 189 kenmerken van versie 2 plus deze 109, samen 298, en het herstel van de radarfout hieronder.
Berekend voor de 366 zoekdagen in zes uur met vier processen.

### De radarfout van Den Helder

Bouwer A zag bij het nakijken dat de beweging soms twee keer te snel was of bijna stilstond. De oorzaak: in het
samengestelde radarbeeld is het deel dat alleen de radar van Den Helder ziet af en toe een kopie van het beeld vijf
minuten eerder. Nooit twee keer achter elkaar, en de rest van het beeld is wel nieuw. De beweging uit vier opeenvolgende
beelden raakt daardoor van slag. De test (`nowcast_kern.is_copy`): minstens 200 natte cellen in het gebied van Den Helder
en minder dan 5 % daarvan anders dan vijf minuten eerder. Een steekproef van 27 kopieën uit 2020 tot 2022: binnen het
gebied 0 tot 1 % anders, daarbuiten 6 tot 72 %.

Hoe vaak een uitgifte een kopie heeft in een van de vier beelden voor de beweging (zoekdagen, per maand):

| periode | uitgiften met een kopie |
|---|---|
| oktober 2020 tot en met september 2021 | 0 tot 12 % (gemiddeld 5 %) |
| oktober 2021 tot en met januari 2023 | 1 tot 72 % (meestal 25 tot 70 %) |
| februari 2023 tot en met september 2023 | 0 |

Op februari 2023 tot en met mei 2026 komt de kopie nooit voor (0 van 19.595 paren). De fout is dus weg sinds februari
2023, wat samenvalt met de wijziging van het radarproduct op 31 januari 2023. In 2026 en in de app speelt hij niet.

Het herstel (versie 3, uit te zetten met `REGEN_HERSTEL_DH=0`): bij een kopie in een van de beelden van t tot t-15 komt
de beweging uit de beelden van t-30, t-20, t-10 en t, met tien minuten ertussen, gedeeld door twee. De kolom `herstel`
zegt per rij of dat gebeurde. De kolom `y_kopie` zegt per minuut vooruit of de uitkomst zelf een kopie is (alleen als vlag;
het label blijft gelijk).

Wat het herstel oplevert, gepaard: dezelfde rijen, dezelfde leertrekking, de basis op de kolommen van versie 2 met en
zonder herstel (`toernooi/radarfout_gepaard.json`, 1,3 miljoen rijen van de zoekdagen). CSI na 60 tot 120 minuten:

| | uitgiften met herstel | uitgiften zonder |
|---|---|---|
| model, 0,1 mm/u | 0,496 → 0,534 (+0,038) | 0,535 → 0,534 (−0,001) |
| model, 1 mm/u | 0,318 → 0,342 (+0,024) | 0,341 → 0,341 (0,000) |
| venster, 0,1 mm/u | 0,447 → 0,490 (+0,043) | 0,485 → 0,484 (−0,001) |
| venster, 1 mm/u | 0,268 → 0,296 (+0,028) | 0,283 → 0,281 (−0,002) |
| alleen verplaatsen, 0,1 mm/u | 0,412 → 0,451 (+0,039) | gelijk |
| alleen verplaatsen, 1 mm/u | 0,226 → 0,252 (+0,025) | gelijk |

De uitgiften met herstel zijn 17 % van het gewogen totaal (treffers, missers en vals alarm) bij 0,1 mm/u. Het herstel
maakt de verwachting goed waar de fout zat, voor het model, het venster en alleen verplaatsen ongeveer evenveel. Elders
verandert niets: het model leert niet beter van de schonere gegevens.

Gevolgen voor eerdere uitkomsten. Fase C is gemeten met de fout erin, bij het model en bij het venster. Het verschil
tussen die twee blijft daarom eerlijk (op versie 3 +0,054 tegen +0,055 op versie 2), maar de scores op 2021 en 2022 waren
te laag. In het toernooi is de basis op versie 3 0,520 en 0,337 in plaats van 0,508 en 0,323. Op 2026 (de kiesdagen, de
lat en de toetsperiode) heeft de fout geen invloed.

### Ronde 1 op versie 2: 97 configuraties

Basis: 0,508 bij 0,1 mm/u en 0,323 bij 1 mm/u, +0,055 boven het venster. Ruis (de basis tien keer met een ander zaad):
een standaardafwijking van 0,0006. Volledig scorebord: `python backend/tools/nowcast_toernooi.py stand`.

Wat won:

- Trager leren. Alle tien winnende instellingen leren met 0,03 of 0,02 per boom in plaats van 0,08; alle instellingen
  met 0,15 verliezen. De andere instellingen maken weinig uit. Trager leren (0,02) +0,0067 [+0,0050 +0,0081].
- Voorbeelden: meer rijen om van te leren +0,0032 (het eindmodel leert al op alles), het gewicht gedempt (de wortel
  van het gewicht) +0,0030, plekken bij een felle kern dubbel +0,0029.
- Gegevens: de afgeleide kenmerken samen +0,0026, de vorm van de regen +0,0026, zonder bui en kern +0,0023.
- Doel: vier klassen in één model +0,0025, met zes keer de rekentijd.

Wat niet werkte: de hoeveelheid regen voorspellen in plaats van regen of niet (−0,005 tot −0,021), stapelen met het
venster (−0,0035 tot −0,0052), het gemiddelde met het venster (−0,024), een drempel per situatie (−0,017), per seizoen
of per dag en nacht (−0,0013 en −0,0018), aparte modellen per seizoen, voor dag en nacht of voor buiig weer (−0,0015 tot
−0,0034), een model per half uur, monotone beperkingen, de uitkomst in 3x3 cellen. Zonder HARMONIE −0,014, alleen de
radar −0,018. Met de 60 belangrijkste kenmerken +0,0018 (niet zeker), met de 20 belangrijkste −0,003: het model kan met
veel minder kenmerken toe.

Ronde 1 op versie 2 liep met de radarfout erin. Op versie 3 levert trager leren +0,0031 op in plaats van +0,0067. Het
verschil zit vooral op de dagen met kopieën (+0,0023 tegen +0,0069), op de schone dagen minder (+0,0045 tegen +0,0062).
Dat laatste verschil past binnen wat een andere trekking van de leerrijen al geeft; de ruis van een ander zaad (0,0006)
onderschat dus hoeveel een winst van run tot run schommelt. Daarom zijn de kanshebbers op versie 3 opnieuw gemeten.

### Ronde 1 op versie 3: wat de groepen toevoegen

Basis (de kolommen van versie 2, met het herstel): 0,520 en 0,337, +0,054 boven het venster. Ruis 0,0005. "Schoon" zijn
de 182 zoekdagen zonder één uitgifte met een kopie, en vanaf februari 2023 zijn er 83 zoekdagen (geen kopieën meer, het
radarproduct van nu).

| configuratie | winst | 90 % | schone dagen | vanaf februari 2023 |
|---|---|---|---|---|
| alle groepen (A, B en C), trager leren | +0,0089 | +0,0071 +0,0108 | +0,0089 | +0,0085 |
| groep A | +0,0033 | +0,0013 +0,0054 | +0,0044 | +0,0043 |
| alle groepen | +0,0032 | +0,0013 +0,0052 | +0,0041 | +0,0026 |
| basis, trager leren | +0,0031 | +0,0016 +0,0046 | +0,0045 | +0,0050 |
| groep A en B | +0,0027 | +0,0006 +0,0048 | +0,0023 | +0,0023 |
| groep B zonder de groei op een vaste plek | +0,0019 | +0,0002 +0,0038 | +0,0011 | +0,0031 |
| groep B | +0,0006 | −0,0011 +0,0023 | −0,0002 | +0,0007 |
| groep C | −0,0004 | −0,0020 +0,0011 | −0,0020 | −0,0025 |
| basis, zonder uitkomsten die een kopie zijn | −0,0019 | −0,0036 −0,0004 | −0,0030 | −0,0024 |

Groep A voegt iets toe, ook op schone dagen; B en C niet. Alle groepen samen leveren met de gewone leersnelheid
evenveel op als A alleen, met trager leren meer (+0,0089 tegen +0,0031 voor de basis met trager leren): met meer
kenmerken helpt trager leren meer. Uitkomsten die een kopie zijn weglaten bij het leren helpt niet.

### Ronde 1 op versie 3: de kanshebbers en combinaties (18 december 2026)

De winnaars van versie 2 en combinaties met de nieuwe groepen, opnieuw op versie 3 (22 configuraties, klaar om 06:35).
`python backend/tools/nowcast_toernooi.py stand --versie v3`.

| configuratie | winst | 90 % | schone dagen | vanaf februari 2023 | seconden |
|---|---|---|---|---|---|
| alle groepen, trager leren, kernen dubbel | +0,0106 | +0,0088 +0,0125 | +0,0107 | +0,0100 | 563 |
| alle groepen, trager leren, gewicht gedempt | +0,0098 | +0,0078 +0,0117 | +0,0101 | +0,0076 | 528 |
| alle groepen, nog trager leren (0,01) | +0,0091 | +0,0073 +0,0110 | +0,0084 | +0,0076 | 994 |
| alle groepen, trager leren | +0,0089 | +0,0071 +0,0108 | +0,0089 | +0,0085 | 429 |
| alle groepen, trager leren, alle afgeleide | +0,0086 | +0,0067 +0,0105 | +0,0072 | +0,0072 | 512 |
| groep A en B, trager leren | +0,0084 | +0,0065 +0,0104 | +0,0088 | +0,0095 | 508 |
| alle groepen, instelling 7 | +0,0071 | +0,0051 +0,0092 | +0,0075 | +0,0053 | 261 |
| groep A, trager leren | +0,0064 | +0,0048 +0,0080 | +0,0061 | +0,0053 | 400 |
| instelling 7 | +0,0035 | +0,0016 +0,0055 | +0,0031 | +0,0008 | 175 |
| de 100 belangrijkste kenmerken | +0,0034 | +0,0014 +0,0056 | +0,0037 | +0,0031 | 89 |
| instelling 2 | +0,0030 | +0,0014 +0,0046 | +0,0008 | +0,0021 | 267 |
| instelling 13 | +0,0027 | +0,0012 +0,0041 | +0,0047 | +0,0024 | 287 |
| instelling 20 | +0,0021 | +0,0003 +0,0039 | +0,0012 | −0,0007 | 191 |
| instelling 18 | +0,0015 | −0,0005 +0,0035 | +0,0012 | +0,0006 | 133 |
| de 60 belangrijkste kenmerken | +0,0009 | −0,0014 +0,0031 | −0,0007 | −0,0024 | 70 |
| kleine bomen, veel | +0,0009 | −0,0006 +0,0023 | +0,0010 | −0,0005 | 156 |
| zonder bui en kern | −0,0002 | −0,0020 +0,0016 | +0,0003 | −0,0013 | 122 |
| alleen plekken met regen in de buurt | −0,0005 | −0,0022 +0,0011 | −0,0008 | −0,0023 | 134 |
| gewicht gedempt (wortel) | −0,0007 | −0,0022 +0,0008 | −0,0028 | −0,0017 | 138 |
| alle afgeleide | −0,0008 | −0,0025 +0,0010 | −0,0006 | −0,0011 | 126 |
| vier klassen | −0,0009 | −0,0027 +0,0009 | −0,0014 | −0,0004 | 318 |
| kernen in de buurt dubbel | −0,0014 | −0,0033 +0,0005 | +0,0005 | −0,0008 | 127 |
| afgeleid vorm van de regen | −0,0014 | −0,0029 +0,0000 | −0,0013 | −0,0024 | 131 |

Wat dit zegt:

- De nieuwe kenmerken en trager leren versterken elkaar. Groep A met trager leren +0,0064, met B erbij +0,0084, met C
  erbij +0,0089. Met de gewone leersnelheid voegde B niets toe, met trager leren +0,002. C voegt ook nu weinig toe, en
  vanaf februari 2023 is A en B zonder C het best (+0,0095).
- Nog trager leren (0,01) levert niets extra op, voor twee keer de rekentijd.
- De instellingen alleen geven op versie 3 ongeveer de helft van wat ze op versie 2 gaven.
- De kleine winnaars van versie 2 (rond +0,003: voorbeelden anders wegen, de afgeleide kenmerken, vier klassen) komen
  op versie 3 niet terug, ook niet op de schone dagen. Daar zijn de rijen op beide versies gelijk; wel verschilt de
  trekking van de leerrijen, omdat het aantal rijen op de dagen met kopieën verschilt, en het model leert op versie 2
  ook van de verstoorde uitgiften. Op versie 2 gaven ze op de schone dagen +0,001 tot +0,004, op versie 3 −0,003 tot
  +0,0005; alle zeven lager. Een winst van +0,003 uit ronde 1 is dus niet te vertrouwen. Deels is dat de trekking van
  de leerrijen, deels hielpen deze ideeën vooral om met de fout in de leergegevens om te gaan. De ruis van alleen een
  ander zaad (0,0005) is voor die beslissing te klein.
- Kernen dubbel en het gedempte gewicht helpen alleen niet, maar binnen de beste combinatie wel (+0,0017 en +0,0009).
  Dat kan echt zijn of toeval van dezelfde grootte; ronde 2 beslist.

Naar ronde 2 gaan elf configuraties: alle groepen met trager leren, met kernen dubbel, met het gedempte gewicht, met
nog trager leren en met instelling 7; A en B met trager leren; A met trager leren; als controles de basis met trager
leren, instelling 7 en alle groepen met de gewone leersnelheid; en de 100 belangrijkste kenmerken als eenvoudige
kandidaat. De ruis in ronde 2 is eerlijker gemaakt: vier keer de basis, elke keer zonder een ander tiende van de
leerrijen. Ronde 2 start vanzelf als de kenmerken van alle 728 bevestigingsdagen er zijn (verwacht rond 18:00), en
weigert zolang er een dag ontbreekt.

### Gepauzeerd (18 december 2026, 08:35)

Op verzoek stilgezet, omdat de laptop overdag nodig is. Er draait niets meer van het toernooi.

- Klaar: ronde 1 op versie 2 (97 configuraties) en op versie 3 (38), en de kenmerken van versie 3 voor alle 366
  zoekdagen en 206 van de 728 bevestigingsdagen (de vroegste en de laatste, de twee rekenaars werkten van twee kanten).
  Geen halve dagen achtergebleven; een dag wordt pas onder zijn eigen naam bewaard als hij af is, en halve bestanden
  (`.part.npz`) tellen nergens meer mee.
- Nog te doen: de kenmerken voor 522 bevestigingsdagen (van 1 april 2021 tot 21 mei 2023, met de zoekweken ertussen),
  ongeveer 7 uur met twee rekenaars; daarna ronde 2 (elf kanshebbers, vier keer ruis), ongeveer 3 uur.
- Verder gaan, vanuit `backend` in Git Bash, op de achtergrond:

      bash tools/toernooi_verder.sh

  Dat maakt eerst de kenmerken af (logs `data/onderzoek/kenmerken/reken-v3-bev-a.log` en `-b.log`), start dan ronde 2
  (log `data/onderzoek/fasec/toernooi/ronde2_v3.log`, uitkomsten in `ronde2_v3.jsonl`) en schrijft de stand naar
  `stand_ronde2.txt`. Het slaat over wat al klaar is, dus het kan ook na een tweede pauze opnieuw gestart worden.
  Ronde 2 start niet zolang er een bevestigingsdag ontbreekt.
- Hoeveel dagen nog ontbreken: `python tools/nowcast_toernooi.py bevdagen`. De winst op schone dagen en vanaf februari
  2023: `python tools/nowcast_toernooi.py schoon --ronde 2`.
- Daarna: ronde 3 (de winnaars van ronde 2 samen) en ronde 4 (de kaart met 441 uitgiften en de kiesdagen van 2026 met
  de kenmerken van versie 3). Voor ronde 4 moet het eindmodel van fase C (`train_final` in `nowcast_fasec.py`) met
  versie 3, een keuze van kolommen en de afgeleide kenmerken kunnen leren.
- De twee geplande taken van de laptop (radar en HARMONIE ophalen, de regenverwachting ophalen) horen niet bij het
  toernooi en lopen gewoon door, elk half uur.

### Ronde 2 op de bevestigingsdagen (19 december 2026)

Hervat op 19 december om 09:26 met `bash tools/toernooi_verder.sh`. De kenmerken van de laatste 522
bevestigingsdagen waren om 16:35 klaar, ronde 2 om 19:11. Elke configuratie leerde op 25 % van de rijen van elke
bevestigingsdag, steeds met één jaar apart: 728 dagen waarop in ronde 1 niets gekozen is.

De basis: CSI 0,5129 bij 0,1 mm/u en 0,3309 bij 1 mm/u na 60 tot 120 minuten, +0,0476 boven het afgestelde venster.
De ruis, nu vier keer de basis zonder steeds een ander tiende van de leerrijen: sd 0,0005 over alle dagen. De vier
liggen gemiddeld 0,0013 onder de basis (minder rijen om van te leren). Op alleen de schone dagen lopen ze uiteen van
+0,0001 tot −0,0039.

`python backend/tools/nowcast_toernooi.py stand --ronde 2` en `schoon --ronde 2`. De kolom ronde 1 is de winst op
de zoekdagen (versie 3).

| configuratie | winst | 90 % | ronde 1 | schone dagen | dagen met kopieën | vanaf februari 2023 | seconden |
|---|---|---|---|---|---|---|---|
| groep A en B, trager leren | +0,0085 | +0,0067 +0,0102 | +0,0084 | +0,0078 | +0,0089 | +0,0071 | 878 |
| alle groepen, trager leren, gewicht gedempt | +0,0084 | +0,0067 +0,0101 | +0,0098 | +0,0078 | +0,0088 | +0,0088 | 914 |
| alle groepen, nog trager leren (0,01) | +0,0083 | +0,0065 +0,0103 | +0,0091 | +0,0071 | +0,0090 | +0,0073 | 1851 |
| alle groepen, trager leren | +0,0081 | +0,0063 +0,0099 | +0,0089 | +0,0078 | +0,0083 | +0,0085 | 966 |
| alle groepen, trager leren, kernen dubbel | +0,0078 | +0,0059 +0,0096 | +0,0106 | +0,0075 | +0,0078 | +0,0080 | 1005 |
| alle groepen, instelling 7 | +0,0071 | +0,0052 +0,0091 | +0,0071 | +0,0057 | +0,0080 | +0,0061 | 470 |
| groep A, trager leren | +0,0058 | +0,0040 +0,0077 | +0,0064 | +0,0040 | +0,0069 | +0,0036 | 703 |
| basis, trager leren | +0,0045 | +0,0028 +0,0063 | +0,0031 | +0,0024 | +0,0058 | −0,0001 | 701 |
| instelling 7 | +0,0032 | +0,0016 +0,0048 | +0,0035 | +0,0034 | +0,0031 | +0,0024 | 332 |
| alle groepen, gewone leersnelheid | +0,0025 | +0,0005 +0,0046 | +0,0032 | +0,0028 | +0,0022 | +0,0033 | 297 |
| de 100 belangrijkste kenmerken | +0,0003 | −0,0018 +0,0025 | +0,0034 | +0,0003 | +0,0001 | −0,0009 | 150 |

Gepaard tegen groep A en B met trager leren (90 %-interval over de dagen): alle groepen −0,0003 [−0,0015 +0,0009],
gewicht gedempt −0,0000 [−0,0013 +0,0012], nog trager −0,0001 [−0,0012 +0,0010], kernen dubbel −0,0007 [−0,0019
+0,0005], instelling 7 −0,0013 [−0,0027 +0,0001], alleen groep A −0,0026 [−0,0042 −0,0010].

Wat dit zegt:

- De winst van ronde 1 houdt stand op 728 andere dagen: de nieuwe kenmerken met trager leren geven +0,008, even veel
  als op de zoekdagen. Dat is geen toeval.
- De beste vijf liggen binnen 0,0007 van elkaar en geen ervan verschilt aantoonbaar van groep A en B met trager leren.
  Wat in ronde 1 bovenop leek te komen (kernen dubbel, het gedempte gewicht, nog trager leren: +0,001 tot +0,002),
  was toeval.
- Groep C voegt niets toe. Groep B wel, bovenop A: +0,0026, met het interval boven 0.
- Trager leren alleen geeft +0,0045, maar vooral op de dagen met kopieën (+0,0058) en vanaf februari 2023 niets. De
  nieuwe kenmerken met de gewone leersnelheid geven +0,0025. Samen +0,008, en dat houdt stand op de schone dagen
  (+0,0078) en vanaf februari 2023 (+0,0071).
- De 100 belangrijkste kenmerken zakken naar 0. Minder kenmerken is hier niet gratis.

**Ronde 3 valt samen met ronde 2.** Volgens het plan bouwt ronde 3 combinaties van wat overleefde en wint een
combinatie alleen van haar beste onderdeel als het verschil aantoonbaar is. Die combinaties zaten al in ronde 2 (alle
groepen met kernen dubbel, gedempt gewicht, nog trager leren of instelling 7) en geen ervan wint. De finalist is dus de
eenvoudigste van de beste vijf: **versie 2 plus de groepen A en B, met trager leren (0,02)**. Dat zijn 275 kenmerken,
23 minder dan met C, en dus ook minder rekenwerk op de server.

### Ronde 4: de finale (gestart 19 december 2026, 19:31)

De finalist naast het huidige model, op de twee dingen die buiten de zoektocht bleven: de kiesdagen van 2026 en de
kaart. Om eerlijk te vergelijken leert het huidige model opnieuw, op dezelfde gegevens van versie 3 (de kolommen van
versie 2, met het herstel van de radarfout). Beide leren zoals het eindmodel van fase C: 35 % van de rijen van alle
1.094 dagen, elke tiende dag apart om af te stellen, instelling B voor 0,1 en 1 mm/u en instelling A voor 5 mm/u. De
finalist leert met snelheid 0,02.

- **2026**: de 50 kiesdagen op de stations van de steekproef, met de drempels van het leren en opnieuw afgesteld op de
  ene helft van de dagen en gescoord op de andere, zoals op 17 december. Met het gepaarde verschil tussen finalist en
  huidig model.
- **De kaart**: dezelfde uitgiften als in fase C (de dagen gekozen op de kenmerken van versie 2), per jaar de modellen
  die dat jaar niet zagen, FSS en nat oppervlak, met het gepaarde verschil in FSS op 5 km (bootstrap over de dagen).

Alles in `nowcast_fasec.py` met `--ronde4` (modellen `r4_huidig`, `r4_finale` en `..._zonder_J1` enz.), en in één keer:

    bash tools/toernooi_ronde4.sh        # vanuit backend, met REGEN_EXTRA=nowcast_extra_a,nowcast_extra_b

Volgorde: de twee modellen op alle jaren, dan 2026 (`stations2026_ronde4.txt`, `drempel2026_ronde4.txt`), dan de zes
modellen met een jaar apart, dan de kaart (`kaart_ronde4.txt`, de ruwe tellingen in `kaart_ronde4.pkl`). Log in
`data/onderzoek/fasec/toernooi/ronde4.log`. Het script slaat over wat klaar is. Een model telt pas als klaar als zijn
beschrijving (`model_<tag>.json`) er staat.

Vooraf gecontroleerd: de kenmerken van A en B, opnieuw berekend zonder C op de plekken van een opgeslagen uitgifte
(18 juni 2022), zijn precies gelijk aan wat in versie 3 staat. Alleen `bew_verschil_kmu` is leeg, omdat de vorige
uitgifte niet wordt meegegeven. Dat was in fase C bij de kaart en 2026 ook zo, en geldt voor beide modellen. Rekentijd:
een kaartuitgifte 80 seconden (fase C: ongeveer 22), een dag van 2026 ongeveer 150 seconden.

### Ronde 4: de uitslag (klaar 20 december 2026, 02:13)

Alles samen 6 uur en 42 minuten. Het huidige model op alle jaren heeft 150, 129 en 118 bomen (0,1, 1 en 5 mm/u), de
finalist 990, 550 en 330. Trager leren geeft dus vier tot zeven keer zoveel bomen: 47 MB aan modelbestanden tegen 9 MB.

**2026, de 50 kiesdagen** (`stations2026_ronde4.txt`). CSI na 60 tot 120 minuten met de drempels van het leren, en
verwacht gedeeld door gemeten:

| | 0,1 mm/u | verwacht/gemeten | 1 mm/u | verwacht/gemeten |
|---|---|---|---|---|
| KNMI-nowcast | 0,450 | 0,87 | 0,193 | 0,72 |
| KNMI-menging, gemiddelde | 0,500 | 0,96 | 0,253 | 0,83 |
| Venster (afgesteld) | 0,491 | 1,05 | 0,230 | 0,88 |
| Huidig model | 0,533 | 1,04 | 0,274 | 0,75 |
| Finalist | **0,537** | 1,02 | **0,295** | 0,78 |

- Gepaard, finalist min huidig: +0,004 [+0,001 +0,007] bij 0,1 en +0,021 [+0,014 +0,029] bij 1 mm/u.
- Met de drempels opnieuw afgesteld (op de ene helft van de dagen, gescoord op de andere, `drempel2026_ronde4.txt`):
  huidig 0,529 en 0,294, finalist 0,535 en 0,312, venster 0,487 en 0,234. Verwacht gedeeld door gemeten wordt dan
  1,01 en 1,06 voor de finalist. Gepaard finalist min huidig +0,006 [+0,004 +0,009] en +0,019 [+0,013 +0,024],
  finalist min venster +0,048 [+0,034 +0,061] en +0,078 [+0,053 +0,099]. De nieuwe drempels staan in
  `drempels_2026_ronde4.json`.
- Bij 1 mm/u op buiige dagen (24): finalist 0,212, huidig 0,188, venster 0,191, KNMI-menging 0,189. Op dagen met
  aaneengesloten regen (19): 0,371, 0,352, 0,272 en 0,323.
- Na 30 minuten: finalist 0,714 en 0,506, KNMI-nowcast 0,666 en 0,445.
- Het opnieuw geleerde huidige model scoort hier hetzelfde als het eindmodel van fase C (0,533 en 0,274 tegen 0,532
  en 0,272). Het herstel van de radarfout in de leergegevens verandert het huidige model dus niet merkbaar.

**De kaart** (`kaart_ronde4.txt`): dezelfde 441 uitgiften als in fase C, per jaar de modellen die dat jaar niet zagen.
FSS op 5 km en nat oppervlak gedeeld door gemeten:

| | 0,1 mm/u FSS | oppervlak | 1 mm/u FSS | oppervlak | 5 mm/u FSS | oppervlak |
|---|---|---|---|---|---|---|
| 30 min, verplaatst | 0,90 | 0,98 | 0,77 | 0,96 | 0,46 | 0,87 |
| 30 min, huidig | 0,91 | 1,04 | 0,80 | 1,04 | 0,39 | 0,57 |
| 30 min, finalist | 0,91 | 1,04 | 0,80 | 1,04 | **0,47** | 0,75 |
| 60 min, verplaatst | 0,82 | 0,95 | 0,63 | 0,94 | 0,28 | 0,84 |
| 60 min, huidig | 0,85 | 1,09 | 0,70 | 1,11 | 0,35 | 1,25 |
| 60 min, finalist | 0,85 | 1,08 | 0,70 | 1,13 | 0,37 | 1,31 |
| 120 min, verplaatst | 0,72 | 0,91 | 0,45 | 0,80 | 0,13 | 0,72 |
| 120 min, huidig | 0,78 | 1,13 | 0,60 | 1,18 | 0,20 | 0,93 |
| 120 min, finalist | 0,79 | 1,14 | 0,60 | 1,13 | 0,23 | 0,89 |

Gepaard verschil in FSS op 5 km, finalist min huidig (bootstrap over de dagen):

| | 30 min | 60 min | 90 min | 120 min |
|---|---|---|---|---|
| 0,1 mm/u | +0,000 [-0,000 +0,001] | +0,001 [+0,000 +0,002] | +0,003 [+0,001 +0,004] | +0,001 [-0,001 +0,003] |
| 1 mm/u | +0,006 [+0,003 +0,009] | +0,005 [+0,002 +0,008] | +0,004 [-0,002 +0,009] | +0,006 [+0,000 +0,011] |
| 5 mm/u | +0,081 [+0,051 +0,111] | +0,028 [+0,004 +0,052] | +0,056 [+0,028 +0,084] | +0,028 [+0,004 +0,052] |

- De kaart van de finalist is nergens vager dan die van het huidige model, en bij zware regen duidelijk scherper. Het
  zwakke punt van fase C, zware regen na 30 minuten, is bijna weg: FSS 0,47 tegen 0,46 voor verplaatsen (huidig
  0,39). Het natte oppervlak boven 5 mm/u blijft daar wel kleiner dan bij verplaatsen (0,75 tegen 0,87).
- Te nat op natte dagen blijft de kaart, net als het huidige model: 4 tot 14 % meer nat oppervlak dan gemeten bij
  0,1 en 1 mm/u. Bij 5 mm/u na 60 minuten 31 % te veel. Dat is werk voor fase D.
- Op de grootste schaal (45 km) bij 5 mm/u scoort de finalist van 60 tot 120 minuten iets lager dan het huidige
  model (0,59 tegen 0,63 na 60 minuten, 0,47 tegen 0,51 na 120), wel steeds hoger dan verplaatsen.
- Verplaatsen scoort hier iets hoger dan in fase C (0,90 tegen 0,88 bij 0,1 mm/u na 30 minuten). Dat komt door het
  herstel van de radarfout: bij een gekopieerd beeld komt de beweging nu uit beelden met tien minuten ertussen.

### De keuze (20 december 2026)

De afspraak uit het toernooiplan: de finalist vervangt het huidige model als hij op de bevestigingsdagen aantoonbaar
beter is, en op de kaart en op 2026 niet slechter.

- Bevestigingsdagen: +0,0085 [+0,0067 +0,0102]. **Aantoonbaar beter.**
- 2026: +0,004 en +0,021, beide intervallen boven 0, ook na het opnieuw afstellen. **Niet slechter, beter.**
- De kaart: FSS op 5 km nergens aantoonbaar lager, bij zware regen hoger. **Niet slechter.**

**De finalist wordt het model**: versie 2 plus de groepen A en B (275 kenmerken), met trager leren (0,02), instelling
B voor 0,1 en 1 mm/u en instelling A voor 5 mm/u, geleerd op alle 1.094 dagen van de drie jaren
(`model_r4_finale_*.txt`, `model_r4_finale.json`). Voor de toets gelden de drempels van de finalist uit
`drempels_2026_ronde4.json`. Het toernooi leverde daarmee 0,008 op de trainingsjaren en 0,012 op 2026 (gemiddeld over
beide drempels), binnen de verwachting van vooraf (0,005 tot 0,02).

Wat het kost: vier tot zeven keer zoveel bomen en 86 kenmerken meer. Voor een plek blijft dat direct klaar, voor de
hele kaart (fase D) telt het wel.

Volgende stap volgens het plan: Ima bevestigt de lat (`verificatie/nowcast/lat-voorstel.md`), daarna gaat de
toetsperiode één keer open, met de finalist.

## De toets (20 december 2026)

Ima bevestigde de lat op 20 december ("Lat akkoord"). De tekst staat in `verificatie/nowcast/lat.md`, met de
controlegetallen van de modelbestanden en de drempels en de commit van de scripts (`c0283f8677aa`). De toets is gedaan
met `backend/tools/nowcast_toets.py toets`, dat dit alles eerst controleerde. Voor het openen draaide hetzelfde script
op de kiesdagen van ronde 4 en gaf daar precies de getallen van `stations2026_ronde4.txt`. De hele uitvoer staat in
`verificatie/nowcast/toets.txt`.

59 dagen (2 juni tot en met 11 december 2026), 1.311 uitgiften, 340.619 keer een station na 60 tot 120 minuten. CSI
na 60 tot 120 minuten en verwacht gedeeld door gemeten:

| | 0,1 mm/u | verwacht/gemeten | 1 mm/u | verwacht/gemeten |
|---|---|---|---|---|
| KNMI-nowcast | 0,443 | 0,85 | 0,241 | 0,77 |
| KNMI-menging, gemiddelde | 0,473 | 1,23 | 0,276 | 1,00 |
| KNMI-menging, één lid | 0,429 | 0,92 | 0,216 | 0,90 |
| Alleen verplaatsen | 0,448 | 0,91 | 0,243 | 0,81 |
| Venster (afgesteld) | 0,486 | 0,95 | 0,284 | 1,03 |
| Model | **0,540** | 1,00 | **0,352** | **1,33** |

De eisen:

| Eis | 0,1 mm/u | 1 mm/u |
|---|---|---|
| 1. Minstens 10 % beter dan de KNMI-nowcast, interval boven 0 | +22 %, +0,097 [+0,088 +0,106]. Gehaald | +46 %, +0,112 [+0,096 +0,126]. Gehaald |
| 2. Minstens +0,02 boven het venster | +0,054 [+0,047 +0,062]. Gehaald | +0,068 [+0,057 +0,080]. Gehaald |
| 3. Verwacht/gemeten tussen 0,8 en 1,25 | 1,00. Gehaald | **1,33. Niet gehaald** |
| 4. Na 30 minuten niet slechter dan de KNMI-nowcast | 0,710 tegen 0,654. Gehaald | 0,550 tegen 0,478. Gehaald |
| 5. Juni tot en met september en oktober tot en met december apart beter dan de KNMI-nowcast | 0,524 tegen 0,421 en 0,556 tegen 0,466. Gehaald | (geen eis) |

**Uitkomst: de lat is niet gehaald.** Negen van de tien delen wel, ruim, maar bij 1 mm/u verwacht het model 33 % vaker
regen dan er valt, en de grens was 25 %. Zo was het afgesproken: alle vijf de eisen moeten gehaald worden. Volgens
lat.md komt het model op deze basis niet in de app, worden de toetsdagen gewone kiesdagen, en kan een tweede poging
alleen op nieuwe dagen.

Gemeld zonder eis:

- Buiige dagen (31): 0,464 en 0,300 voor het model, 0,359 en 0,198 voor de KNMI-nowcast, 0,402 en 0,230 voor het
  venster. Aaneengesloten regen (24): 0,597 en 0,393, tegen 0,508 en 0,276 en 0,550 en 0,329.
- Tegen het gemiddelde van de KNMI-menging: +0,067 [+0,058 +0,077] en +0,076 [+0,065 +0,089].
- Brier-score na 60 tot 120 minuten: model 0,0545 en 0,0232, KNMI-menging (deel van de leden met regen) 0,0668 en
  0,0273, KNMI-nowcast als ja of nee 0,0939 en 0,0396.
- Het vals alarm bij 1 mm/u is 0,54, even hoog als bij de KNMI-nowcast (0,55). Het model verwacht vaker regen en
  vindt daardoor veel meer van de regen die valt (trefkans 0,61 tegen 0,34).

### Waarom te nat (uitgezocht na de toets, telt niet mee)

- Met de drempels van het leren (2020 tot 2023) was verwacht/gemeten bij 1 mm/u op deze dagen 1,11, bij dezelfde CSI
  (0,351 tegen 0,352). In juni tot en met september 1,12, in oktober tot en met december 1,10.
- De kansen van het model kloppen hier: gemiddeld 0,036 tegen 3,7 % van de keren nat.
- Het te natte komt dus van het bijstellen van de drempels op de kiesdagen van januari tot en met mei 2026 (17
  december, en opnieuw in ronde 4). Daar was het model bij 1 mm/u te droog (0,78), dus gingen de drempels omlaag. In
  juni tot en met december was dat niet nodig. Vijf maanden winter en voorjaar waren te weinig om de drempel voor een
  heel jaar op af te stellen. Het venster had dat probleem niet (1,03).
- Dit verandert de uitslag niet. Achteraf de drempels van het leren kiezen omdat die hier beter uitkomen, is precies
  wat een toets moet voorkomen.

### Wat nu

Volgens lat.md: een tweede poging alleen op nieuwe dagen, die het meedraaien op de server oplevert. Daarvoor eerst:

- De drempel niet meer afstellen op een deel van het jaar. Of de drempels van het leren houden, of afstellen op een
  heel jaar 2026 (de kiesdagen en de oude toetsdagen samen), of een drempel per seizoen.
- Het model laten meedraaien op de server, zonder dat de app het toont. Dat levert de nieuwe dagen.
- Een nieuwe lat-afspraak voor de tweede toets: welke dagen, hoeveel, en wanneer.

Wat Ima daarover beslist, komt hier.

## Nieuwe dagen ophalen (20 december 2026)

Ima vroeg op 20 december om het ophalen niet op 31 december te laten stoppen. De tweede poging en een later model,
zoals een neuraal netwerk, hebben dagen nodig die niemand heeft bekeken, met de KNMI-nowcast ernaast om tegen te
vergelijken.

**Wat de taak deed.** Niets meer. De steekproef van 200 dagen was op 17 december compleet, en `ophalen` haalde alleen
dagen van de steekproef. Alleen de einddatum verzetten had dus niets opgeleverd.

**Wat er nu gebeurt.** Elke dag vanaf 12 december 2026 wordt opgehaald, zonder keuze. De steekproef is gekozen uit de
dagen tot en met 11 december, en lat.md noemt dezelfde grens. Alle dagen, zodat niemand achteraf de dagen kan uitzoeken
waarop een methode wint.

| Wat | Script en taak | Waar |
|---|---|---|
| KNMI-nowcast, KNMI-menging en de gemeten radar op de 52 stations | `meet_nowcast.py ophalen`, taak "Regen - regenverwachting ophalen" | `onderzoek/nowcast/nieuw/` |
| Radar per dag, compact | `nowcast_archief.py ophalen`, taak "Regen - archief ophalen" | `onderzoek/archief/radar/` |
| Hoogte van de buien | dezelfde taak | `onderzoek/archief/hoogte/` |
| HARMONIE p1, 24 runs per radardag | dezelfde taak, nieuw: rechtstreeks van het KNMI | `onderzoek/archief/harmonie/p1/` |

Beide taken lopen nu tot en met 31 december 2027 (dat was 31 december 2026 en 31 januari 2027). Ze starten elk half
uur, alleen aan de stroom, en doen niets als alles er is. Een dag is beschikbaar vanaf twee dagen later.

**De nieuwe dagen blijven dicht.** Ze staan in een eigen map, zodat geen bestaand script ze meetelt. `meet_nowcast.py
score` weigert ze tot er een tweede lat ligt in `verificatie/nowcast/lat2.md`. De eerste lat opent ze niet.

**HARMONIE.** De dienst op de server haalde HARMONIE voor de steekproef en is op 17 december opgeruimd. Voor de nieuwe
dagen haalt de laptop het zelf: per run leest hij 50 tot 160 MB en bewaart hij ongeveer 6 MB. De taak vraagt de server
niets meer (dat deed ze nog elk half uur, zonder nut).

**Een fout hersteld.** De hoogte van de buien van gisteren werd vlak na middernacht opgevraagd, als het bestand er nog
niet is. Na drie keer vragen gaf de taak die dag voorgoed op. Zo ontbraken 16, 17 en 19 december. Nu vraagt de taak een
dag pas als hij voorbij is, en een bestand dat er nog niet is wacht zes uur en telt niet als mislukt. De drie dagen
worden opnieuw gehaald. 12 januari 2026 ontbreekt echt bij het KNMI.

**Hoe lang bewaart het KNMI dit?** Nagevraagd op 20 december, het oudste bestand per reeks:

| Reeks | Oudste bestand | Zes dagen eerder |
|---|---|---|
| KNMI-nowcast (`radar_forecast` 2.0) | 14 augustus 2024 | hetzelfde |
| KNMI-menging (proefproduct) | 8 april 2025 | hetzelfde |
| HARMONIE p1 | 7 januari 2026 | hetzelfde |
| Radar per dag | 19 december 2018 | hetzelfde |
| Hoogte van de buien | 2008 | |

Er is in die zes dagen niets verdwenen. De nowcast en de menging blijven dus lang staan, en een dag die de laptop mist
is later nog op te halen. Bij HARMONIE is dat niet zeker: het archief begint op 7 januari 2026, en of het KNMI daar na
een jaar gaat opruimen, blijkt pas na 7 januari 2027. Daarom haalt de laptop HARMONIE nu op terwijl het er is. De
menging is een proefproduct en kan stoppen. De eisen van de lat hangen daar niet van af.

**Wat het kost.** Per dag ongeveer 4 GB aan verkeer en een kwartier tot een half uur, en 0,16 GB op de schijf. Dat is
ongeveer 60 GB in een jaar. Er is 215 GB vrij.

## Na de toets: de drempels uitgezocht (20 december 2026)

De vraag: verwacht het model in het ene seizoen te veel regen en in het andere te weinig? Dan zou een drempel per
seizoen helpen. Of is het de gewone schommeling van een half jaar? Script `backend/tools/nowcast_seizoen.py`, de hele
uitvoer in `verificatie/nowcast/seizoen.txt`. Alles is verwacht/gemeten na 60 tot 120 minuten, met een interval van
90 % (bootstrap over hele dagen).

**De trainingsjaren.** Elk jaar met het model dat dat jaar niet zag (`r4_finale_zonder_J*`), en de drempels van dat
model. Een kwart van de rijen, 1.094 dagen.

| | 0,1 mm/u | 1 mm/u |
|---|---|---|
| Alles | 1,00 [0,98 1,01] | 1,02 [0,99 1,05] |
| Januari tot en met mei | 1,00 [0,98 1,02] | 0,98 [0,93 1,03] |
| Juni tot en met september | 0,96 [0,94 0,99] | 1,04 [0,99 1,09] |
| Oktober tot en met december | 1,02 [1,00 1,05] | 1,03 [0,98 1,09] |

Per jaar, bij 1 mm/u, in dezelfde drie delen: 1,00, 1,05 en 1,08 (oktober 2020 tot september 2021), 0,85, 0,97 en 1,05
(het jaar erna), 1,04, 1,13 en 0,97 (het derde jaar). Er is dus geen vast patroon per seizoen. Een deel van het jaar
schommelt wel van jaar tot jaar, tussen 0,85 en 1,13.

**2026.** De 109 dagen van de steekproef (50 kiesdagen, 59 dagen van de toets, die nu ook kiesdagen zijn), 52
stations, het model `r4_finale`. Bij 1 mm/u:

| Drempels | Alles | Januari tot en met mei | Juni tot en met september | Oktober tot en met december |
|---|---|---|---|---|
| Van het leren | 0,99 [0,89 1,08] | 0,78 [0,62 0,92] | 1,12 [1,03 1,20] | 1,10 [0,88 1,25] |
| Afgesteld op januari tot en met mei (de toets) | 1,21 [1,11 1,29] | 1,00 [0,83 1,15] | 1,32 [1,23 1,42] | 1,34 [1,13 1,48] |
| Een drempel per halfjaar, uit de trainingsjaren | 0,99 | 0,78 | 1,11 | 1,09 |
| Afgesteld op heel 2026, kruislings over halve dagen | 1,00 | 0,81 | 1,11 | 1,11 |

Bij 0,1 mm/u is het met de drempels van het leren 1,02, 1,01 en 1,03 in de drie delen.

**Wat dit zegt.**

- Over het hele jaar 2026 kloppen de drempels van het leren (0,99). Ze hoefden niet bijgesteld te worden.
- De 0,78 van januari tot en met mei was de schommeling van een deel van het jaar, geen eigenschap van 2026. Het
  bijstellen daarop (17 december, mijn voorstel) schoof het hele jaar 21 % op, en de toetsdagen 33 %.
- De 1,33 van de toets was geen pech. Op de 59 toetsdagen is het interval 1,23 tot 1,42.
- Een drempel per seizoen helpt niet, en afstellen op heel 2026 komt op hetzelfde uit als de drempels van het leren.
- De raakscore hangt er nauwelijks van af: 0,332 met de drempels van het leren tegen 0,338 over de 109 dagen.

**Hoe lang moet een toets zijn voor eis 3?** In de trainingsjaren, elk tijdvak van N dagen achter elkaar (elke week
een nieuw begin), met de drempels van het leren:

| Tijdvak | 0,1 mm/u, laagste en hoogste | 1 mm/u, laagste en hoogste | 1 mm/u buiten 0,8 tot 1,25 |
|---|---|---|---|
| 60 dagen | 0,70 tot 1,10 | 0,59 tot 1,26 | 7 % van 148 |
| 93 dagen | 0,82 tot 1,07 | 0,73 tot 1,15 | 3 % van 144 |
| 120 dagen | 0,85 tot 1,07 | 0,82 tot 1,14 | 0 % van 140 |
| 180 dagen | 0,86 tot 1,06 | 0,83 tot 1,11 | 0 % van 131 |
| 365 dagen | 0,95 tot 1,04 | 0,90 tot 1,06 | 0 % van 105 |

Vanaf 120 dagen valt een model met een goede drempel niet meer door toeval buiten de band.

**Het voorstel.** In `verificatie/nowcast/lat2-voorstel.md`: hetzelfde model met de drempels van het leren, alle dagen
van 12 december 2026 tot en met 10 april 2027, dezelfde eisen, één keer open. Nog niet bevestigd door Ima.

## De lat van de tweede toets bevestigd (20 december 2026, avond)

Ima ging akkoord met het voorstel ("Ik ga akkoord"). De tekst staat in `verificatie/nowcast/lat2.md`: hetzelfde model
met de drempels van het leren, alle dagen van 12 december 2026 tot en met 10 april 2027, dezelfde eisen, eis 5 over
de twee helften. Eén keer open, op of na 12 april 2027.

**Wat er vastligt.** De vier modelbestanden met dezelfde controlegetallen als in `lat.md` (het model is bit voor bit
hetzelfde). De drempels zitten in `model_r4_finale.json`. De rekenscripts liggen vast op commit `6b03f7216eb2`. De
ophaalscripts mogen nog veranderen als het KNMI iets verandert. Elke wijziging komt hier en in de uitvoer van de
toets.

**Het slot.** `meet_nowcast.py score` en `nowcast_toets.py toets2` weigeren de nieuwe dagen vóór 12 april 2027, ook nu
`lat2.md` er is. `nowcast_toets.py gereed2` telt alleen of de bestanden er zijn.

**De proef** (`verificatie/nowcast/toets2_proef.txt`), alleen op kiesdagen:

- De hele weg op twee kiesdagen werkt, ook het vinden van een dag in de map van de nieuwe dagen.
- Op de 59 dagen van de eerste toets (nu kiesdagen) geeft het script met de drempels van het leren precies de
  getallen van "Waarom te nat": bij 1 mm/u CSI 0,351 en verwacht/gemeten 1,11.
- De soort dag (buiig, aaneengesloten, droog) uit de uurgegevens in het archief is op alle 109 dagen van 2026 dezelfde
  als in de steekproef. Zo kan de toets ook de nieuwe dagen indelen.

**Nog een gat in het ophalen, gedicht.** Het model gebruikt de uurgegevens van de stations (de st_-kenmerken). Die
waren op 16 december één keer opgehaald, tot en met 13 december. Nu haalt de taak ze ook op: per maand, een maand die
nog niet rond is hoogstens eens per twaalf uur opnieuw. Het KNMI zet ze er met ongeveer een dag vertraging neer. Bij
het opnieuw halen van december bleken 73 van de ruim 86.000 waarden sinds 16 december door het KNMI nagecorrigeerd.

## Het neurale netwerk, stap N1 en N2 (20 en 21 december 2026)

Ima vroeg op 20 december om stap N1 en N2 meteen 's nachts uit te voeren. PyTorch 2.16 (alleen de processor) staat
sinds 20 december 22:20 op de laptop, als deel van de groep `onderzoek` in `backend/pyproject.toml`. Script:
`backend/tools/nowcast_netwerk.py`, N2 in één keer met `backend/tools/netwerk_n2.sh`.

**N1, de leerdata.** Dezelfde rijen als de beslisbomen (plek, uitgifte, minuten vooruit), een tiende van de rijen van
de kenmerken van versie 3, uit de drie trainingsjaren. Per rij zes uitsneden van 32 bij 32 cellen van 2 km:

| Kanaal | Wat |
|---|---|
| 0 tot en met 3 | De radar nu, 15, 30 en 60 minuten terug, meebewegend: rond het stukje lucht dat op het doeltijdstip boven de plek is |
| 4 | De radar nu, rond de plek zelf |
| 5 | De hoogte van de buien nu, rond het bronpunt |

Daarnaast een paar getallen: minuten vooruit, de verplaatsing, de tijd van de dag en het jaar, de plek, en HARMONIE
(de 39 h_-kenmerken). Het netwerk ziet dus de radar en de hoogte als beeld, en HARMONIE alleen als getallen.

Het bronpunt komt uit de beweging die al in de kenmerken staat: plek min beweging maal tijd. Op 4 juli 2021
nagerekend: de regen in het midden van het meebewegende beeld komt in 96 van de 100 gevallen overeen met die bij het
bronpunt van de kenmerken (samenhang 0,96). Een dag kost 3 seconden.

**N2, het netwerk.** Een klein convolutienetwerk met ongeveer 210.000 gewichten en twee uitkomsten: de kans op 0,1 en
op 1 mm/u. Het leert op twee jaren en wordt beoordeeld op het derde, net als de beslisbomen (`r4_finale_zonder_J*`,
die leerden op 35 % van de rijen, het netwerk op 10 %). Vergeleken op dezelfde rijen, na 60 tot 120 minuten, met de
drempel voor elke methode zo dat evenveel nat verwacht wordt als er nat was. Daarnaast:

- een menging van netwerk en beslisbomen, met het gewicht gekozen op de ene helft van de dagen en geteld op de andere.
  Wint die, dan ziet het netwerk iets wat de beslisbomen missen.
- een variant die naast de beelden alle 275 kenmerken van de beslisbomen krijgt.

Een proef op twee maanden per jaar (twee rondes leren, 97.000 rijen) gaf op oktober en november 2022: netwerk 0,511 en
0,302, beslisbomen 0,542 en 0,331, venster 0,476 en 0,263. Dat is alleen een proef van de keten.

### Tussenstand N2: het eerste toetsjaar (20 december 2026, 23:38)

Het netwerk leerde op J1 en J2 (594.716 rijen, 6 rondes van ruim 8 minuten, de beste was ronde 5) en werd beoordeeld
op J3 (oktober 2022 tot en met september 2023, 364 dagen, 169.980 rijen na 60 tot 120 minuten). De beslisbomen zijn
`r4_finale_zonder_J3`, op dezelfde rijen.

| | 0,1 mm/u | 1 mm/u |
|---|---|---|
| Beslisbomen | 0,567 | 0,357 |
| Netwerk | 0,562 | 0,352 |
| Netwerk min beslisbomen | −0,005 [−0,009 −0,001] | −0,006 [−0,013 +0,002] |
| Menging van beide (gewicht kruislings gekozen) | 0,571 | 0,357 |
| Menging min beslisbomen | +0,005 [+0,003 +0,007] | +0,000 [−0,005 +0,005] |
| Venster | 0,512 | 0,286 |
| Alleen verplaatsen | 0,482 | 0,248 |

- Het netwerk komt tot op 0,005 à 0,006 van de beslisbomen, met een derde van hun rijen en zonder de stations en de
  uitgerekende kenmerken van de bui.
- Het is zwakker in het eerste half uur (0,765 tegen 0,801 na 15 minuten bij 0,1 mm/u) en even goed na anderhalf tot
  twee uur.
- De menging wint bij 0,1 mm/u: het netwerk ziet iets wat de beslisbomen missen. Bij 1 mm/u niet.
- Brier-score bij 0,1 mm/u: netwerk 0,0355, beslisbomen 0,0345. Het netwerk verwacht iets te vaak regen
  (gemiddelde kans 1,08 en 1,19 keer hoe vaak het regende).

De andere jaren en de variant met alle kenmerken volgen in de nacht.

### N2 op alle drie de toetsjaren (21 december 2026, 02:06)

Per jaar het netwerk dat dat jaar niet zag, naast `r4_finale_zonder_J*` op dezelfde rijen (CSI na 60 tot 120 minuten,
bij gelijke verwacht/gemeten):

| Toetsjaar | Beslisbomen 0,1 | Netwerk 0,1 | Menging 0,1 | Beslisbomen 1 | Netwerk 1 | Menging 1 |
|---|---|---|---|---|---|---|
| J1 (okt 2020 tot sep 2021) | 0,519 | 0,508 | 0,522 | 0,349 | 0,333 | 0,354 |
| J2 (okt 2021 tot sep 2022) | 0,490 | 0,484 | 0,495 | 0,344 | 0,341 | 0,352 |
| J3 (okt 2022 tot sep 2023) | 0,567 | 0,562 | 0,571 | 0,357 | 0,352 | 0,357 |

Alle drie samen (1.094 dagen):

| | 0,1 mm/u | 1 mm/u |
|---|---|---|
| Beslisbomen | 0,527 | 0,351 |
| Netwerk | 0,519, verschil −0,008 [−0,010 −0,005] | 0,342, verschil −0,008 [−0,013 −0,004] |
| Menging | 0,531, verschil +0,004 [+0,003 +0,005] | 0,354, verschil +0,004 [+0,001 +0,007] |
| Venster | 0,465 | 0,281 |
| Alleen verplaatsen | 0,431 | 0,237 |

- Het netwerk haalt van de voorsprong van de beslisbomen op het venster (0,061 en 0,070) ongeveer 87 %. Dat met een
  derde van hun rijen, zonder stations en zonder de uitgerekende kenmerken van de bui, in ongeveer 50 minuten leren
  per jaar op de processor van de laptop.
- De menging is in elk jaar minstens zo goed als de beslisbomen, en over de drie jaren samen bij beide drempels beter.
  Het netwerk ziet dus iets wat de beslisbomen missen. In het toernooi leverde stapelen niets op (ronde 1). Dat maakt
  het aannemelijk dat de winst niet alleen van het middelen van twee modellen komt, maar uitgesloten is het niet.
- De winst van de menging (+0,004) is ongeveer half zo groot als die van het hele toernooi (+0,008).
- Het netwerk is het zwakst in het eerste half uur en het sterkst na anderhalf tot twee uur. Het verwacht bij 1 mm/u
  wat te vaak regen (gemiddelde kans 1,03 tot 1,19 keer hoe vaak het regende). Dat vangt de drempel op.

### N2: de variant met alle kenmerken en de schaalproef (21 december 2026, 04:12)

**Het netwerk met alle kenmerken** krijgt naast de beelden alle 275 kenmerken van de beslisbomen. Over de drie jaren:
0,523 en 0,343, tegen 0,519 en 0,342 voor het netwerk met alleen beelden en 0,527 en 0,351 voor de beslisbomen. De
uitgerekende kenmerken helpen het netwerk dus nauwelijks, en het blijft onder de beslisbomen. De beslisbomen verwerken
zulke getallen beter. Samenwerken gaat het best via de menging.

**De schaalproef.** Hetzelfde netwerk op J3, met de helft van de leerrijen (297.000 in plaats van 595.000):

| | 0,1 mm/u | 1 mm/u |
|---|---|---|
| Netwerk, de helft van de rijen | 0,556 | 0,350 |
| Netwerk, alle rijen (10 % van de kenmerken) | 0,562 | 0,352 |
| Beslisbomen (35 % van de kenmerken) | 0,567 | 0,357 |

Twee keer zoveel rijen gaf +0,006 bij 0,1 mm/u en +0,002 bij 1 mm/u. Het netwerk is dus nog niet verzadigd. Of nog een
verdubbeling evenveel oplevert, zegt één proef niet.

### Moment A: de uitkomst

De vraag was of een klein netwerk dat de radarbeelden zelf ziet, in de buurt komt van de beslisbomen. Antwoord:

- **Ja, dichtbij.** Over de drie jaren 0,008 onder de beslisbomen, bij beide drempels. Dat is 87 % van hun voorsprong
  op het venster, met een derde van hun rijen en een klein netwerk op de processor.
- **Het ziet iets wat de beslisbomen missen.** Netwerk en beslisbomen samen zijn beter dan de beslisbomen alleen:
  +0,004 bij beide drempels. Dat is half zoveel als het hele toernooi opleverde.
- **Meer data helpt.** Met de helft van de rijen was het netwerk 0,006 zwakker bij 0,1 mm/u.
- **Niet beter dan de beslisbomen, nog niet.** Alleen is het netwerk zwakker, vooral in het eerste half uur.

De hele uitvoer staat in `verificatie/nowcast/netwerk_n2.txt`. De modellen en voorspellingen in
`backend/data/onderzoek/netwerk/` (niet in git).

### Het netwerk met evenveel data als de beslisbomen (gestart 21 december 2026, 20:06)

Ima gaf op 21 december akkoord voor de gratis vervolgstap: hetzelfde netwerk, nu met 35 % van de rijen van de
kenmerken, net als de beslisbomen (3,26 miljoen rijen in plaats van 0,93 miljoen). Verder alles gelijk: dezelfde
uitsneden, hetzelfde netwerk, 6 rondes, steeds één jaar apart. De vraag: haalt het netwerk de beslisbomen in als het
evenveel data krijgt?

- Map `backend/data/onderzoek/netwerk35/`, in één keer met `bash tools/netwerk_meer.sh` (vanuit backend, hervat waar
  het was).
- Na elk jaar rekenen ook de netwerken van N2 (10 % van de rijen) op dezelfde toetsrijen mee. Zo is het effect van
  meer data een gepaarde vergelijking. Nagerekend: die netwerken geven op hun eigen rijen precies hun eigen
  voorspellingen terug.
- Alles draait op lagere voorrang, zodat de laptop bruikbaar blijft, en houdt Windows wakker zolang het loopt.
- De leerdata waren in 31 minuten klaar (3.258.967 rijen, 20 GB aan beelden), samenvoegen en de beslisbomen in 5
  minuten. Een ronde leren duurt 39 minuten, een jaar dus bijna 4 uur. Klaar rond 09:00 op 22 december.

### Het netwerk met evenveel data: de uitslag (22 december 2026, 07:41)

De run liep van 20:06 tot 07:41 zonder fouten. Een ronde duurde 31 tot 40 minuten (J3 als eerste, toen draaide er ook
een andere sessie). CSI na 60 tot 120 minuten, de drie jaren samen, elke dag met het model dat dat jaar niet zag, op
dezelfde 2,04 miljoen toetsrijen:

| | 0,1 mm/u | 1 mm/u |
|---|---|---|
| Beslisbomen (r4_finale) | 0,527 | 0,353 |
| Netwerk, 35 % van de rijen | 0,523 | 0,351 |
| Netwerk van 20 december, 10 % van de rijen | 0,519 | 0,346 |
| Menging van beslisbomen en netwerk (35 %) | 0,531 | 0,362 |
| Venster | 0,466 | 0,282 |
| Alleen verplaatsen | 0,431 | 0,239 |

De verschillen, met het interval van 90 % (bootstrap over hele dagen):

| | 0,1 mm/u | 1 mm/u |
|---|---|---|
| Netwerk min beslisbomen | −0,005 [−0,006 −0,003] | −0,002 [−0,005 +0,001] |
| Netwerk 35 % min netwerk 10 % | +0,004 [+0,003 +0,005] | +0,005 [+0,003 +0,007] |
| Menging min beslisbomen | +0,004 [+0,003 +0,005] | +0,009 [+0,007 +0,011] |

Per jaar (0,1 en 1 mm/u):

| | J1 | J2 | J3 |
|---|---|---|---|
| Netwerk min beslisbomen | −0,006 en −0,006 | −0,006 en +0,003 | −0,002 en −0,001 |
| Netwerk 35 % min netwerk 10 % | +0,003 en +0,010 | +0,004 en +0,002 | +0,005 en +0,004 |
| Menging min beslisbomen | +0,004 en +0,008 | +0,004 en +0,011 | +0,005 en +0,009 |

Wat het zegt:

- Meer data helpt het netwerk, in elk jaar. Het gat met de beslisbomen is ongeveer gehalveerd. Bij 1 mm/u is het
  netwerk nu even goed als de beslisbomen (het verschil valt binnen het interval). Bij 0,1 mm/u blijft het 0,005 onder.
- De winst per verdubbeling van de rijen is klein en wordt niet groter. Op J3 gaf de schaalproef (een verdubbeling)
  +0,006 bij 0,1 mm/u en +0,002 bij 1 mm/u. Nu gaf 3,5 keer zoveel rijen (bijna twee verdubbelingen) +0,005 en +0,004.
  Alle rijen (nog eens anderhalve verdubbeling) levert dus waarschijnlijk een paar duizendsten op, geen grote sprong.
- Het netwerk is nog steeds het zwakst kort vooruit en het sterkst aan het eind. Na 15 minuten 0,02 tot 0,05 onder de
  beslisbomen, na 2 uur bijna gelijk (hoogstens 0,012 eronder). Bij 1 mm/u is het in J2 en J3 na anderhalf uur soms
  iets beter.
- De menging wint meer dan bij N2: bij 1 mm/u +0,009 (was +0,004), meer dan het hele toernooi opleverde (+0,008). Bij
  0,1 mm/u gelijk gebleven (+0,004). In alle drie de jaren en bij beide drempels boven de beslisbomen, met een interval
  dat ruim boven nul ligt. Het gewicht van het netwerk in de menging is 0,3 tot 0,6, gekozen op de andere helft van de
  dagen.
- Het netwerk verwacht bij 1 mm/u nog wat te vaak regen: de gemiddelde kans is 1,06 tot 1,10 keer hoe vaak het
  regende, bij de beslisbomen 0,92 tot 0,99. Voor deze CSI vangt de drempel dat op. In een toets met vaste
  leerdrempels moet dat goed in die drempels zitten.
- In alle drie de jaren was de laatste ronde de beste. Met dit leerschema (de leersnelheid loopt aan het eind af) is
  dat gewoon. Het zegt dus weinig over wat meer rondes doen.

Wat dit betekent:

- Het netwerk alleen is op de plek geen verbetering op de beslisbomen. Samen wel: de menging is nu het beste wat er
  ligt, +0,004 en +0,009 boven het model van de toets.
- De menging kan als tweede model mee in de tweede toets. `lat2.md` staat dat toe als het vóór 12 april 2027 vastligt.
  Daarvoor nodig: één netwerk op alle drie de jaren (op de laptop ongeveer een nacht), het gewicht en de leerdrempels
  vastgezet, het netwerk laten rekenen op de stations van de nieuwe dagen, en alles vastleggen met sha256 zoals bij het
  model. Dat is een à twee sessies werk. Ima beslist.
- Alle rijen op de laptop raad ik af: 57 GB aan beelden, ongeveer 2 uur per ronde, 30 tot 35 uur voor drie jaren, voor
  waarschijnlijk een paar duizendsten.
- Voor de kaart blijft huren de route (een groter netwerk op hele beelden). Deze uitslag laat zien dat meer data
  helpt, dus huren loont alleen met de volle dataset.

`nowcast_netwerk.py stand` rekent nu ook het verschil tussen het netwerk en het netwerk van 20 december uit. De andere
getallen zijn daardoor niet veranderd (nagekeken). De hele uitvoer staat in `verificatie/nowcast/netwerk_meer.txt`. De
leerdata en netwerken in `backend/data/onderzoek/netwerk35/` (26 GB, niet in git) blijven staan voor de menging.

## Live vóór de toets (besloten 21 december 2026)

Ima besloot op 21 december het model van de tweede toets alvast live te zetten, op een plek, met de drempels van het
leren, en het verschil met de KNMI-nowcast bij te houden. De afspraak staat als aanvulling onderaan
`verificatie/nowcast/lat2.md`: wat live gaat, wat blijft (de toets van april, het model verandert niet tot dan) en
wat verandert (een maandmeting op de 52 stations in `verificatie/nowcast-live.md`). Het voorstel over wat er gebeurt
als de maandmeting of de toets tegenvalt, is nog niet door Ima bevestigd. De rekenscripts en modelbestanden zijn niet
aangeraakt; `nowcast_toets.py` leest uit `lat2.md` nog dezelfde controlegetallen en dezelfde commit.

Op de staafjes: de eerste 15 minuten de KNMI-nowcast, daarna per kwartier de klasse van het model (droog, 0,1 tot 1,
vanaf 1 mm/u) met het aantal mm van de KNMI-nowcast binnen die klasse, of een gewone waarde voor de klasse uit de
trainingsjaren. Het model voor 5 mm/u gaat niet mee (niet getoetst). De kaart blijft de KNMI-nowcast.

Nagegaan voor het bouwplan:

- De hoogte van de buien is er ook live: dataset `radar_echotopheight_5min` 1.0, elke 5 minuten een bestand
  (`RAD_NL25_ETH_NA_<tijd>.h5`), ±5 minuten na de tijd. Het onderzoek gebruikte de dagbestanden
  (`radar_tar_echotopheight_5min`), die pas de dag erna komen.
- De app haalt de staafjes als een reeks mm per 5 minuten van de server (`point_json`, veld `nowcast.slots`). Vervangt
  de server die reeks, dan toont ook de bestaande iOS-app het model, zonder nieuwe build.
- De uurwaarden van de stations komen in het onderzoek uit de uurgegevens van het KNMI, die een dag later verschijnen.
  Live moeten ze uit de 10-minutenmetingen komen die de server al bewaart.
- De rekenscripts werken met elke bron die zich als het archief gedraagt (`Radar.usable/mmh`, `Hoogte.km`,
  `Harmonie.load`, `Stations.features`). Live komen er alleen nieuwe aansluitingen bij, in nieuwe bestanden.

Het bouwplan (stappen L1 tot en met L5) staat in de vault: Regenapp - Onderzoek regenverwachting twee uur, live zetten
21 december 2026.

## Wanneer verliest het model? (21 december 2026)

Op Ima's vraag na de kaartvoorbeelden van 20 december: wat leren de voorbeelden, en waar verliest het model als je
over alle metingen kijkt? Script `backend/tools/nowcast_verlies.py`; uitvoer in `verificatie/nowcast/verlies.txt`
(2026, snel), `verlies-diep.txt` (per plek), `verlies-dagen.txt` (per dag en per uitgifte) en `verlies-weertype.txt`.
Alleen dagen die open zijn: de drie trainingsjaren en de 109 dagen van 2026 tot en met 11 december. De nieuwe dagen
vanaf 12 december zijn niet aangeraakt; het model, de drempels en de rekenscripts van de toets ook niet. Het model is
r4_finale met de drempels van het leren, zoals in de tweede toets en live. In de trainingsjaren rekent per jaar het
model dat dat jaar niet zag, tegen alleen verplaatsen (dat in 2026 even goed scoort als de KNMI-nowcast); in 2026
tegen de KNMI-nowcast zelf, op de 52 stations.

### Wat de zes kaartvoorbeelden lieten zien

Het model wint als regen aankomt, groeit of ontstaat; de nowcast kan dan alleen verplaatsen. Het verliest op twee
manieren: het tekent een groot gebied met zware regen te groot (13 september, ruim twee keer zoveel oppervlak vanaf
1 mm/u als er viel), en het laat lichte buien verdwijnen die bleven komen (26 oktober). Op de kaart is het model een
verzachter: losse buien worden kleiner of verdwijnen, grote gebieden worden groter.

### Hoe we zochten

Het model kan twee dingen die verplaatsen niet kan: regen bijtekenen waar de verplaatste radar droog is, en regen
weghalen waar die nat is. Elk gaat soms mis: bijgetekend en het bleef droog (te nat), weggehaald en het regende toch
(te droog). Per plek, per dag en per weertype is gekeken welke omstandigheden bij de fouten horen.

### Per plek: geen duidelijke zwakke plek

Na 60 tot 120 minuten, bij 0,1 mm/u, in de trainingsjaren:

- Bijtekenen gebeurt bij 2,2 % van alle keren en is in 54 % terecht. Fout vaker als er weinig regen rond het bronpunt
  is en HARMONIE droog is (53 % fout), zelden als het rond het bronpunt breed regent en HARMONIE ook nat is (17 tot
  26 % fout).
- Weghalen gebeurt bij 1,7 % van alle keren en is in 79 % terecht. Fout vaker als het breed regent, als verplaatsen het
  afgelopen uur goed werkte, en bij korrelhagel in HARMONIE (buien): 27 tot 28 % fout; bij een losse bui zonder
  korrelhagel 5 tot 9 %.
- Geen enkel kenmerk scheidt de fouten scherp (onderscheidend vermogen 0,40 tot 0,61, waar 0,50 niets is). De fouten
  zitten verspreid aan de randen van regengebieden, waar het model per definitie twijfelt.
- Bij 1 mm/u is bijtekenen in 55 % fout, vooral als het rond het bronpunt licht regent, HARMONIE weinig geeft en de
  regen niet toeneemt (60 % fout, 70 % van het bijtekenen). Daar komt het te nat bij 1 mm/u vandaan.

### Per dag en per weertype: losse buien

De trainingsjaren per dag (605 natte dagen bij 0,1 mm/u, 445 bij 1 mm/u). Het weertype komt uit de omstandigheden
van die dag, gemiddeld over de plekken met regen in de buurt:

| Weertype | Dagen | Model slechter dan verplaatsen, 0,1 mm/u | 1 mm/u | Verwacht/gemeten model (0,1 mm/u) |
|---|---|---|---|---|
| Grote regengebieden (meer dan een kwart van het beeld nat) | 129 | 0 % | 5 % | 1,09 |
| Buiig, middelgrote buien (100 tot 2.000 km2) | 264 | 3 % | 19 % | 0,93 |
| Koude buien (tot 6 °C, korrelhagel in HARMONIE) | 109 | 11 % | 25 % | 0,88 |
| Kleine zomerbuien (vanaf 12 °C, buien tot 100 km2) | 26 | 31 % | 29 % (7 dagen) | 0,52 |
| Weinig regen, kleine buien (beeld minder dan 7 % nat) | 70 | 31 % | 36 % (11 dagen) | 0,44 |
| Alle natte dagen | 605 | 5 % | 13 % | |

- Op alle 31 dagen waar het model bij 0,1 mm/u verliest, is het te droog: het verwacht minder regen dan verplaatsen.
  Het laat losse buien verdwijnen. Meestal klopt dat (een kleine losse bui is na een uur vaak weg), maar op sommige
  dagen blijven ze bestaan of komen er steeds nieuwe bij.
- Over de dagen volgt het model wel hoe lang buien die dag blijven bestaan (samenhang 0,84 tussen wat er bleef en wat
  het model zegt). Het mist vooral de dagen met heel weinig, heel kleine buien: daar zegt het bijna niets.
- Per maand wint het model overal (bij 0,1 mm/u +0,074 in april tot +0,113 in februari).
- De slechtste dagen zijn van twee soorten: zomerdagen met trage, kleine buien (1 en 7 juni 2021) en koude dagen met
  snelle buien uit zee (2 tot 5 °C, korrelhagel, ongeveer 30 tot 75 km/u; 5 januari 2021, 20 januari 2022, 30 januari 2023).

### 2026 tegen de KNMI-nowcast (snel, zonder kenmerken)

525 natte uitgiften: model slechter op 6 %, gelijk 12 %, beter 82 %. Van de 15 slechtste uitgiften is het model in 10
te droog (koude buien in januari, lichte buien op 26 oktober en 1 november) en in 5 te nat (13 september, 21 januari,
6 februari). Bij 1 mm/u is het model te nat waar het al matig regent (verwacht/gemeten 1,27 als het op het station
matig regent, tegen 0,82 voor de nowcast) en verwacht te weinig waar het nog droog is (0,83): het smeert de sterkte uit.

### Zonder HARMONIE: te droog

Zes van de vijftien slechtste uitgiften van 2026 vallen op 1 tot en met 4 januari. Het KNMI-archief van HARMONIE
begint pas op 7 januari: op die dagen rekende het model zonder HARMONIE. Daar was het bij 1 mm/u slechter dan de
nowcast (0,103 tegen 0,151) en verwachtte het maar 0,21 keer zoveel regen als er viel. Om weer en ontbrekende
HARMONIE uit elkaar te halen: hetzelfde model op dezelfde rijen, met en zonder HARMONIE (150 willekeurige dagen uit de
trainingsjaren, 60 tot 120 minuten):

| | Met HARMONIE | Zonder | Alleen verplaatsen |
|---|---|---|---|
| 0,1 mm/u: raakscore (verwacht/gemeten) | 0,547 (1,05) | 0,489 (0,73) | 0,449 (0,95) |
| 1 mm/u | 0,359 (1,06) | 0,290 (0,62) | 0,240 (0,87) |

Zonder HARMONIE wint het model nog van verplaatsen, maar het wordt veel te droog: het heeft nooit zonder geleerd. Het
bouwplan voor live valt bij een ontbrekende bron terug op de KNMI-nowcast; dat is dus terecht, ook voor HARMONIE.

### Wat we ervan leren

- Het model is het sterkst bij grote regengebieden en het zwakst bij losse, kleine buien. Daar is het te droog.
- Voor live: dit is precies het weer van de komende weken (koude buien uit zee). De maandmeting kan de dagen met
  losse buien apart laten zien, zodat een tegenvaller daar opvalt. Tegen de KNMI-nowcast ligt het in 2026 anders
  (zie hieronder): daar valt vooral koud weer op, met te veel regen.
- Voor een later model (niet dit model, dat tot april vastligt): kenmerken die zeggen of er vandaag steeds nieuwe buien
  ontstaan. Bijvoorbeeld hoeveel buien er het afgelopen uur in het beeld zijn ontstaan, en welk deel van de buien van een
  uur geleden nog bestaat. Het netwerk op radarbeelden kan dat misschien zelf zien; de toets op deze weertypen is
  daarvoor een goede maat.

### 2026 met de kenmerken erbij

De kenmerken op de 52 stations zijn opnieuw uitgerekend voor de 109 dagen van 2026 (januari tot en met 11 december), met
de drempels van het leren. Controle: de kansen zijn gelijk aan die van de eerste toets, op 16 rijen van 8 december na
(hoogstens 0,034 verschil). Geen enkel ja/nee verandert. De nieuwe dagen vanaf 12 december zijn niet aangeraakt.

Per plek hetzelfde beeld als in de trainingsjaren, nu tegen de echte KNMI-nowcast (60 tot 120 minuten):

- Bij 0,1 mm/u tekent het model bij 4,1 % van alle keren regen bij; terecht in 55 % (trainingsjaren 54 %). Het haalt bij
  2,0 % regen weg; terecht in 74 % (trainingsjaren 79 %). Bij 1 mm/u is bijtekenen in 56 % fout (trainingsjaren 55 %).
- De bomen uit de trainingsjaren houden stand: bijtekenen is in 52 % fout als er weinig regen rond het bronpunt is en
  HARMONIE weinig geeft, en in 24 % als het breed regent en HARMONIE regen op de plek geeft. Bij 1 mm/u is bijtekenen in
  61 % fout bij weinig HARMONIE-regen en een kleinere bui.

Per uitgifte, alleen de 481 uitgiften met HARMONIE en genoeg regen (0,1 mm/u): model slechter 5 %, gelijk 12 %, beter
83 %. De 44 uitgiften zonder HARMONIE (1 tot en met 5 januari en één op 10 maart) staan apart: daar is het model in 27 %
slechter, bij 1 mm/u in 60 %.

| Weertype (2026, met HARMONIE) | Uitgiften | Model slechter dan de KNMI-nowcast | Verwacht/gemeten model | KNMI-nowcast |
|---|---|---|---|---|
| Grote regengebieden | 312 | 5 % | 1,11 | 0,87 |
| Buiig, middelgrote buien | 102 | 4 % | 1,03 | 0,69 |
| Koude buien (tot 6 °C, korrelhagel in HARMONIE) | 17 | 6 % | 1,09 | 0,92 |
| Kleine zomerbuien | 7 | 0 van 7 | 0,84 | 0,44 |
| Weinig regen, kleine buien | 1 | | | |

- 2026 kan de zwakte bij losse, kleine buien nauwelijks toetsen. Op de 52 stations hebben vooral uitgiften met grote
  regengebieden genoeg regen; kleine buien halen die grens zelden.
- Waar ze er wel zijn, verliest het model niet vaker van de KNMI-nowcast, omdat die zelf ook buien laat verdwijnen: bij
  buiige uitgiften verwacht hij 0,69 keer zoveel regen als er valt, bij kleine zomerbuien 0,44 keer (alleen verplaatsen
  in de trainingsjaren: 0,95 en 0,87). De zwakte bij losse buien is dus een zwakte tegen gewoon verplaatsen, niet tegen
  de KNMI-nowcast.
- Wat wel opvalt in 2026: koud weer. Bij een temperatuur tot 7 °C is het model in 11 % van de uitgiften slechter (98
  uitgiften), daarboven in 3 % (383). Per maand: november en december 12 %, januari en februari 8 %, maart tot en met
  oktober 3 %. In koud weer is de winst ook kleiner (mediaan +0,045 tegen +0,105). Het verlies is daar meestal te nat (8
  van de 11), niet te droog: winterse regen waar het model meer regen verwacht dan de nowcast en het droog bleef
  (onder meer 17 en 21 januari, 6 en 11 februari, 11 november).
- De twee slechtste uitgiften met HARMONIE zijn wel te droog: lichte, losse buien op 26 oktober en 1 november.
- Bij 1 mm/u (294 uitgiften met HARMONIE): model slechter in 11 %, te droog en te nat ongeveer even vaak (16 en 14).
- Een eerste beslisboom per uitgifte wees op een temperatuurinversie (2 m kouder dan 300 m). Dat bleek vooral de dagen
  zonder HARMONIE te zijn, waar dat kenmerk ontbreekt; met HARMONIE zijn het maar 13 uitgiften. Geen conclusie.

Wat dit toevoegt:

- Voor live, deze weken: in koud weer wint het model minder vaak van de KNMI-nowcast en zit het er vaker naast door te
  veel regen. Het blijft op de meeste uitgiften beter, maar de maandmeting van december en januari zal waarschijnlijk
  minder mooi zijn dan het jaargemiddelde. Laat de maandmeting de koude dagen (tot 7 °C) apart zien.
- Het terugvallen op de KNMI-nowcast als HARMONIE ontbreekt is ook in 2026 terecht: 27 % slechter zonder, 5 % met.

Uitvoer: `nowcast/verlies-weertype.txt`, `nowcast/verlies-dagen.txt` en `nowcast/verlies-diep.txt` (met 2026).

## Beslisbomen en netwerk samen op 2026 (24 december 2026)

De menging uit `nowcast/menging.md`, vastgezet op de trainingsjaren, nagerekend op de open dagen van 2026: 106 dagen, 4
uitgiften per dag (415 in totaal), 52 stations, 60 tot 120 minuten vooruit, met het hoogtebeeld van 5 minuten eerder
zoals live. Er is niets op 2026 afgesteld. Drie van de 109 open dagen (1, 2 en 4 januari) doen niet mee, omdat het
HARMONIE-archief op 7 januari begint. Interval 90 %, bootstrap over dagen.

| | 0,1 mm/u: CSI | verwacht/gemeten | 1 mm/u: CSI | verwacht/gemeten |
|---|---|---|---|---|
| KNMI-nowcast | 0,453 | 0,85 | 0,246 | 0,73 |
| Beslisbomen | 0,552 | 1,05 | 0,364 | 1,07 |
| Menging | 0,554 | 1,03 | 0,376 | 1,02 |
| Menging min beslisbomen | +0,002 (-0,001 tot +0,005) | | +0,012 (+0,004 tot +0,020) | |
| Menging min KNMI-nowcast | +0,102 (+0,090 tot +0,114) | | +0,130 (+0,106 tot +0,153) | |

- Vanaf 1 mm/u voegt het netwerk iets toe, ongeveer evenveel als in de trainingsjaren (+0,008). Bij 0,1 mm/u is geen
  verschil aangetoond (trainingsjaren: +0,004).
- De menging is nergens slechter en verwacht bijna precies zo vaak regen als er valt.
- De regel in `lat2.md` voor een tweede model kijkt alleen naar 0,1 mm/u. Met een uitkomst als deze blijven het in april
  de beslisbomen, ook al is de menging beter bij 1 mm/u. Of die regel zo blijft, beslist Ima, vóór de dagen opengaan.
- Vier uitgiften per dag in plaats van een per uur: de getallen zijn niet één op één te vergelijken met de 0,538 en
  0,332 van 21 december. De verschillen in de tabel zijn wel op dezelfde uitgiften gemeten.

Nadoen: `python -I tools/nowcast_live.py open2026` (45 minuten met 2 processen). Uitvoer in
`backend/data/onderzoek/live/open2026.txt`.

## Beslisbomen en netwerk op de server, zonder dat de app het toont (24 december 2026)

Besluit van Ima op 24 december. De dienst `regen-nowcast` (`tools/nowcast_server.py`, beschreven in `backend/README.md`)
rekent na elk radarbeeld voor de 52 stations en 148 vaste, willekeurige plekken in Nederland en bewaart de kansen, de
klassen en de KNMI-nowcast op de stations. Er wordt niets naast de gemeten regen gelegd (`nowcast/lat2.md`).

Gemeten op de server, op de eerste ochtend:

| | |
|---|---|
| Rekentijd per beeld, 200 plekken | 33 tot 41 s |
| Rekentijd per beeld, 500 plekken (losse proef van twee rondes) | 52 tot 57 s |
| Geheugen in rust | ±0,45 GB |
| Geheugen, piek van de dienst | 1,25 GB (grens 1,5 GB) |
| Minst beschikbaar geheugen op de hele server, 10:10 tot 10:38 | 1,6 GB (om 10:31, tijdens het verwerken van HARMONIE) |
| Antwoord van de app terwijl het model rekent | gemiddeld 5 ms, hoogstens 15 ms (229 metingen); in rust hetzelfde |
| Rondes gelukt | 7 van de 7 sinds de herstart van 10:09 |

- **Rekent de server hetzelfde?** Drie uitgiften (08:45, 09:05 en 09:10 UTC) zijn op de laptop nagerekend, met de
  bestanden van het KNMI en dezelfde HARMONIE-run: alle klassen gelijk, alle kansen gelijk tot op de afronding.
- **De andere verwerking op de server** is niet merkbaar trager. De ECMWF-run van 00 UTC liep deels samen met het
  installeren en de proeven en duurde 71 minuten; van 18 tot en met 23 december was dat 41 minuten tot 2 uur.
- **Eerste start mislukt.** Na een ronde stond de dienst bijna stil: hij zat boven de zachte geheugengrens (MemoryHigh)
  en zonder wisselbestand kan er dan niets weg. Nu geeft hij vrijgekomen geheugen meteen terug, is er alleen een harde
  grens, en begint hij opnieuw als een ronde langer dan tien minuten duurt.
- **Nog te doen (L3):** een à twee weken blijven controleren of de uitkomst gelijk blijft en hoe vaak een ronde mislukt
  of een bron ontbreekt (`status.json`, `python -I tools/nowcast_server.py vergelijk`).

## Meerdere weermodellen naast elkaar (27 december 2026)

Idee van Ima: HARMONIE gaf winst naast de radar, en er zijn meer weermodellen met vakken van ongeveer 2 km die Nederland
dekken. Combineer ze, kijk wanneer elk model slecht scoort en laat ze elkaars zwakke plekken aanvullen. Twee stappen,
allebei alleen op de open dagen van 2026 (steekproef, 8 januari tot en met 11 december). De nieuwe dagen vanaf 12
december zijn niet aangeraakt, en het vastgelegde model en de rekenscripts van de toets ook niet. Alles staat in één
nieuw script, `backend/tools/nowcast_modellen.py`, dat alleen leest.

### Stap 1: verse en meerdere runs van HARMONIE, uit ons eigen archief

**Wat er ligt.** Van elke uur-run van HARMONIE op de steekproefdagen staan de uren 2 tot en met 6 in het archief, en van
de runs van 00, 06, 12 en 18 UTC de uren 1 tot en met 11. Voor een verwachting van een tot twee uur vooruit zijn er dus
runs van 1 tot 5 uur oud, plus de run "zoals bij het leren" (de nieuwste van 00, 06, 12 of 18 UTC, 3 tot 8 uur oud).
Live is een run er na 2,5 uur, dus de nieuwste is dan 3 uur oud; daarmee rekende het model ook op 2026.

**Hoe gemeten.** 106 dagen, 2.352 uitgiften (elk uur), 52 stations, 60 tot 120 minuten vooruit: 611.468 rijen, waarvan
556.868 waar de runs van 2, 3 en 4 uur oud er allemaal zijn. De kansen van het model zijn die van de beslisbomen uit de
verliesanalyse van 21 december (dezelfde als in de toets). Van HARMONIE nemen we de regen in het uur van het doel: op het
punt, het gemiddelde binnen 10 en 30 km, het natte deel binnen 30 km en het maximum binnen 30 km (dezelfde vensters als
de kenmerken van het model). De grens voor "nat" is steeds zo gekozen dat er evenveel nat wordt verwacht als gemeten
(behalve bij de KNMI-nowcast), anders is vergelijken oneerlijk. Interval 90 %, bootstrap over dagen. Controle: het punt
uit de run van 3 uur oud is in 100 % van de rijen gelijk aan het kenmerk `h_regen` van het model.

**HARMONIE alleen, naar leeftijd van de run** (CSI; 0,1 mm/u met het natte deel binnen 30 km, 1 mm/u met het gemiddelde
binnen 30 km, de beste van de vijf):

| | 0,1 mm/u | 1 mm/u |
|---|---|---|
| Ons model (beslisbomen) | 0,545 | 0,344 |
| KNMI-nowcast (eigen grens, verwacht/gemeten 0,86 en 0,75) | 0,452 | 0,230 |
| HARMONIE, run 2 uur oud (live niet beschikbaar) | 0,395 | 0,211 |
| HARMONIE, run 3 uur oud (live de nieuwste) | 0,389 | 0,206 |
| HARMONIE, run 4 uur oud | 0,386 | 0,210 |
| 2 uur min 3 uur | +0,006 (+0,002 tot +0,009) | +0,005 (-0,003 tot +0,012) |
| 4 uur min 3 uur | -0,003 (-0,007 tot +0,000) | +0,004 (-0,002 tot +0,011) |
| Run zoals bij het leren (3 tot 8 uur oud) min 3 uur (1 mm/u: gemiddelde binnen 10 km) | -0,001 (-0,007 tot +0,005) | +0,002 (-0,005 tot +0,010) |
| Run 1 uur oud min 3 uur (alleen 75-120 min; bestaat live niet) | +0,009 (+0,002 tot +0,015) | +0,011 (+0,001 tot +0,023) |

**Meerdere runs gemiddeld** (HARMONIE alleen, verschil met alleen de run van 3 uur oud, gemiddelde binnen 10 km):

| | 0,1 mm/u | 1 mm/u |
|---|---|---|
| Runs van 3 en 4 uur oud | +0,015 (+0,011 tot +0,018) | +0,020 (+0,012 tot +0,027) |
| Runs van 3 en 4 uur oud en de leerrun | +0,017 (+0,012 tot +0,021) | +0,024 (+0,015 tot +0,032) |
| Runs van 2, 3 en 4 uur oud | +0,021 (+0,016 tot +0,025) | +0,032 (+0,022 tot +0,041) |

**Bovenop ons model.** Een klein model (LightGBM, 200 bomen) krijgt de twee kansen van ons model en de minuten, en
daarnaast de kenmerken van een of meer runs en hoe ze samen uitvallen. Het leert op negen tienden van de dagen en
voorspelt het andere tiende, drie indelingen gemiddeld. S0 (alleen ons model) haalt hetzelfde als het model zelf (0,544
en 0,345), dus het kleine model verliest niets.

| Verschil met alleen ons model | 0,1 mm/u | 1 mm/u |
|---|---|---|
| + de run van 3 uur oud (die het model al heeft) | +0,000 (-0,001 tot +0,002) | +0,001 (-0,002 tot +0,003) |
| + runs van 3 en 4 uur oud en de leerrun (wat live kan) | +0,000 (-0,002 tot +0,002) | +0,000 (-0,004 tot +0,004) |
| + ook de run van 2 uur oud (als die er was) | +0,002 (-0,000 tot +0,003) | +0,000 (-0,005 tot +0,005) |
| Alleen de run van 2 uur oud erbij | +0,002 (+0,000 tot +0,003) | +0,003 (-0,000 tot +0,006) |

Op buiige dagen (275.028 rijen) is geen enkele variant beter (-0,004 tot +0,002); op dagen met aaneengesloten regen
hoogstens +0,003 bij 0,1 mm/u en +0,004 bij 1 mm/u (dat laatste niet aangetoond).

- **HARMONIE alleen is na een tot twee uur veel zwakker dan ons model**, en ook zwakker dan de KNMI-nowcast.
- **Een verse run is niet beter dan een oude.** Tussen 2 en 8 uur oud maakt de leeftijd bijna niets uit. De gedachte
  dat de bijdrage van HARMONIE te laag gemeten was doordat de runs bij het leren 2,5 tot 8,5 uur oud waren, klopt dus
  niet. Pas een run van 1 uur oud is iets beter, en die bestaat live niet.
- **Runs maken deels verschillende fouten.** Het gemiddelde van twee of drie runs is voor HARMONIE zelf duidelijk beter
  dan één run. Dat is het mechanisme achter het idee om modellen te combineren.
- **Bovenop ons model voegt het niets aantoonbaars toe.** Wat meerdere runs weten, haalt het model al uit één run en uit
  de radar. Een winst groter dan ongeveer 0,003 zou hier zichtbaar zijn geweest.
- **Wat dit niet meet:** een model dat helemaal opnieuw leert met meerdere runs, en andere modellen dan HARMONIE. Het
  archief geeft hoogstens drie runs tegelijk; live zijn er meer.
- **Fout onderweg:** de eerste uitdraai van de stapelmodellen gebruikte niet de grens "evenveel nat als gemeten" maar
  kans boven 0,5 (verwacht/gemeten 0,79 en 0,44). Hersteld in `bias1`; de tabellen hierboven zijn van na het herstel.

Nadoen: `python -I tools/nowcast_modellen.py runs` (5 minuten voor de gegevens, ±12 minuten voor de stapelmodellen;
tussenuitkomsten in `backend/data/onderzoek/modellen/runs/` en `stapel/`). Uitvoer in `nowcast/modellen-runs.txt`.

### Stap 2: ICON-D2 en AROME erbij (ophalen gestart 27 december 2026, 20:11)

**Wat er te halen is** (nagegaan op 27 december):

- Open-Meteo bewaart per run sinds 2 april 2026 (1 april geeft "niet beschikbaar"), één run per drie uur per model
  (00, 03 ... 21 UTC; een run van 10 UTC bestaat er niet), op te vragen per punt via `single-runs-api.open-meteo.com`.
  HARMONIE (KNMI), ICON-D2 (Duitse weerdienst) en AROME (Météo-France, rooster 0,01 graad) dekken alle 52 stations.
  De uur-runs van ICON-D2 (ICON-D2-RUC) zijn er via deze weg niet.
- Kwartierwaarden zijn alleen bij ICON-D2 echt; bij HARMONIE en AROME is het de uursom gedeeld door vier.
- De openbare bestandenopslag van Open-Meteo (`openmeteo.s3.amazonaws.com`, map `data_run/`) heeft hele kaarten per
  run, ook van ICON-D2-RUC, maar alleen van ongeveer de laatste drie maanden (op 27 december vanaf 24 september) en ook
  daar één run per drie uur. Niet gebruikt; het bestandsformaat vraagt een extra pakket.
- Grenzen van de gratis dienst: 600 verzoeken per minuut, 5.000 per uur, 10.000 per dag. Een verzoek voor n plekken telt
  als n (afgelezen uit het antwoord: 11 voor 11 plekken met 9 kolommen, 62,4 voor 52 plekken met 12 kolommen).

**Wat we ophalen.** Voor de 80 open dagen sinds 2 april de runs van 00, 03 ... 21 UTC en de eerste twee van de dag erna
(730 runs), van de drie modellen: neerslag per uur en per kwartier en de onstabiliteit (CAPE) per uur, 12 uur vooruit,
op het roosterpunt bij elk station. Geen omgeving, want elk extra punt telt als een verzoek. De stations gaan in vijf
groepen van 10 of 11, elk verspreid van zuid naar noord, en de dagen in de volgorde van de steekproef: de eerste groep
past in één dag (8.030 van 9.000), daarna is er voor alle 80 dagen een uitkomst op 11 stations. De andere vier groepen
kosten nog ruim vier dagen. Het script telt zelf en blijft onder 9.000 per dag en 4.500 per uur.

**Controle.** Waar Open-Meteo en ons archief dezelfde HARMONIE-run hebben (eerste 13 dagen, 3.795 rijen) is het verschil
op het punt gemiddeld 0,011 mm en in 99 % van de rijen hoogstens 0,1 mm. De uren betekenen dus hetzelfde.

**Aan de geplande taak gehangen (27 december, 21:40, akkoord van Ima).** Het ophalen liep eerst als los proces en zou bij
een herstart van de laptop stoppen. Daarom doet de taak "Regen - archief ophalen" (elk half uur, alleen aan de stroom)
nu na het archief ook een stukje van hoogstens 20 minuten: `nowcast_archief.py` roept `nowcast_modellen.ophalen(minutes=20)`
aan. Dit is de reden voor de wijziging in `nowcast_archief.py`, een script dat alleen ophaalt (`nowcast/lat2.md` staat dat
toe); aan wat het voor de toets ophaalt is niets veranderd. Een stukje stopt zodra de tijd om is, een grens van de
dienst binnen die tijd niet meer vrijkomt of de dienst niet antwoordt, en gaat de volgende keer verder. Een slot (`openmeteo/ophalen.lock`)
zorgt dat er nooit twee tegelijk ophalen. Als alles binnen is doet het niets meer. Beproefd: een stukje van een minuut
haalde 41 runs, een tweede proces tegelijk werd geweigerd, en de taak met de hand gedraaid haalde 42 runs tot de
daggrens (8.990) en stopte.

Stand 27 december 21:40: groep 0 compleet op 3 runs na die Open-Meteo niet heeft (29 augustus 00, 11 september 09 en
18 oktober 06 UTC; als één model een run mist, weigert de dienst het hele verzoek), dus 77 van de 80 dagen. Groep 1: 90
van 730. De teller loopt over 24 uur, dus het gaat elke avond vanaf ongeveer 20:10 verder; nog ruim drie avonden.

**Wanneer het loopt.** De taak start elk half uur (om :01 en :31), alleen als de laptop aan de stroom hangt, wakker is
en Ima is aangemeld; hij wekt de laptop niet uit de slaapstand, en een gemiste keer wordt ingehaald zodra het kan. Aan
de stroom gaat de laptop volgens de instelling niet uit zichzelf slapen. De rem is niet de laptop maar de teller van
de dienst: die loopt over 24 uur, en de 9.000 van 27 december zijn tussen 20:11 en 21:40 gebruikt. Ze komen dus een dag
later op dezelfde tijden weer vrij. 's Nachts aanlaten helpt niet; wat telt is dat de laptop elke avond tussen ongeveer
20:15 en 22:00 aan de stroom staat. Staat hij dan uit, dan gebeurt het zodra hij weer aan is, en schuift het venster
mee naar dat tijdstip.

**Vanzelf meten als alles binnen is (27 december, 21:55, akkoord van Ima).** Zodra er niets meer op te halen is, draait
dezelfde taak één keer `meet` op alle stations (`finish` in `nowcast_modellen.py`): op lagere voorrang, ongeveer een uur,
uitvoer in `nowcast/modellen-andere.txt`. Wordt het afgebroken, dan begint het de volgende keer opnieuw en blijft wat al
gerekend is bewaard; na drie mislukte pogingen niet meer. `stand` zegt of de meting gedaan is. Beproefd met een
nagemaakte meting: één keer aangeroepen, daarna niet meer; een meting die mislukt stopt na drie pogingen.

Stand: `python -I tools/nowcast_modellen.py stand`; logboek `backend/data/onderzoek/modellen/ophalen.log`. Met de hand
kan ook: `... ophalen` (loopt door en wacht bij een grens) of `... ophalen --minuten 20`. De meting is
`python -I tools/nowcast_modellen.py meet`, uitvoer in `nowcast/modellen-andere.txt`.

### Stap 2: eerste uitkomst, op de eerste groep stations (27 december 2026, 21:44)

Een tussenstand: 80 dagen, de 11 stations van groep 0 en op 9 dagen ook de 11 van groep 1, 93.269 rijen (een zesde van
stap 1). Van elk model de regen in het uur van het doel op het roosterpunt bij het station, uit de nieuwste run van
minstens 3 uur oud (dus 3 tot 5 uur) en de run daarvoor. Grens weer zo dat er ongeveer evenveel nat wordt verwacht als
gemeten; bij de waarden van Open-Meteo, afgerond op 0,1 mm, lukt dat niet precies (verwacht/gemeten 1,00 tot 1,15).

**Elk model alleen** (CSI, nieuwste run, op het punt):

| | 0,1 mm/u | 1 mm/u | buiige dagen, 0,1 mm/u | aaneengesloten, 0,1 mm/u |
|---|---|---|---|---|
| Ons model (beslisbomen) | 0,549 | 0,337 | 0,490 | 0,604 |
| KNMI-nowcast (eigen grens) | 0,440 | 0,236 | | |
| ICON-D2 | 0,407 | 0,213 | 0,337 | 0,487 |
| HARMONIE | 0,365 | 0,162 | 0,290 | 0,450 |
| AROME | 0,342 | 0,172 | 0,265 | 0,449 |
| De drie samen (gemiddelde van twee runs elk) | 0,406 | 0,211 | 0,322 | 0,492 |

(De twee kolommen per soort dag zijn met de nieuwste en de vorige run samen en een eigen grens per soort.) Ter
vergelijking, HARMONIE uit ons eigen archief op dezelfde rijen: punt 0,356, nat deel binnen 30 km 0,392. De omgeving
meenemen scheelt dus ongeveer 0,035, en dat ontbreekt hier bij alle drie.

**Wat ons model mist** (0,1 mm/u): van de 3.382 missers zegt HARMONIE bij 33 % wel "nat", ICON-D2 bij 31 % en AROME bij
32 %. Maar ze zeggen ook "nat" op 6,3, 4,8 en 5,9 % van de 78.287 droge rijen die wij ook droog hadden. Minstens twee
van de drie: 28 % van de missers en 3,6 % van die droge rijen, dat is ±950 keer raak tegen ±2.800 keer vals alarm. Een
simpele regel "als de modellen regen zeggen, wij ook" maakt het dus slechter (CSI ±0,51).

**Bovenop ons model** (klein model zoals in stap 1; verschil met alleen ons model):

| | 0,1 mm/u | 1 mm/u |
|---|---|---|
| + HARMONIE (Open-Meteo, punt) | -0,003 (-0,005 tot +0,000) | -0,002 (-0,009 tot +0,004) |
| + ICON-D2 | +0,002 (-0,001 tot +0,006) | +0,000 (-0,008 tot +0,007) |
| + AROME | +0,005 (+0,001 tot +0,008) | -0,007 (-0,016 tot +0,001) |
| + ICON-D2 en AROME | +0,003 (-0,001 tot +0,007) | -0,002 (-0,013 tot +0,007) |
| + HARMONIE eigen archief, 3 runs met omgeving (S2 uit stap 1) | -0,002 (-0,006 tot +0,004) | -0,013 (-0,022 tot -0,006) |
| + S2 + ICON-D2 en AROME | +0,004 (-0,000 tot +0,008) | -0,009 (-0,022 tot +0,002) |

Met de leeftijden zoals ze live zouden zijn (HARMONIE 3, ICON-D2 2, AROME 4 uur; de laatste twee alleen uit tweede hand)
is het beeld hetzelfde: ICON-D2 alleen 0,414 en 0,220, AROME 0,336 en 0,165; bovenop ons model + ICON-D2 +0,002 en
+0,004 (niet aangetoond), + AROME +0,003 (niet aangetoond) en -0,009 (-0,018 tot -0,001: net aantoonbaar slechter,
bij deze kleine proef eerder ruis van het kleine model dan een eigenschap van AROME).

- **ICON-D2 is van de drie het beste**, bij lichte en bij matige regen, en het duidelijkst op buiige dagen. AROME en
  HARMONIE zijn ongeveer even goed; AROME is op buiige dagen het zwakst. Het gemiddelde van de drie is niet beter dan
  ICON-D2 alleen.
- **Alle drie blijven ver onder ons model**, en bij lichte regen ook onder de KNMI-nowcast.
- **Bovenop ons model is nog niets aangetoond.** Bij lichte regen wijzen ICON-D2 en AROME licht de goede kant op
  (+0,002 tot +0,005), maar dat is zo groot als de ruis van deze proef: HARMONIE erbij geeft hier -0,003, wat op
  zichzelf niets kan betekenen. Bij 1 mm/u is de proef met een zesde van de rijen te klein: dezelfde variant S2 die in
  stap 1 op alle stations +0,000 gaf, geeft hier -0,013. Daar leert het kleine model ruis.
- **Wat er nog komt:** alle 52 stations (bijna vijf keer zoveel rijen), rond 31 december. Dan `meet` opnieuw. Pas dan is
  te zeggen of er een winst van enkele duizendsten in zit of niets.

Uitvoer: `nowcast/modellen-andere.txt` (wordt bij elke meting overschreven); deze tussenstand is bewaard als
`nowcast/modellen-andere-groep0.txt`.
