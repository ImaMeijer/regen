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

Het proefproduct van het KNMI veranderde tussen 1 en 10 december 2026 van vorm: eerst `precip_intensity` in mm/u met
`lat` en `lon`, daarna `precip_accum` in mm per 5 minuten met `latitude` en `longitude`, op hetzelfde rooster. Het
script leest beide. Een dag kost ±95 verzoeken en ±1,8 GB aan bestanden en duurt 4 tot 5 minuten.
