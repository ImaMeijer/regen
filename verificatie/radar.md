# Radarverwachting: KNMI tegen Buienradar, getoetst aan de gemeten KNMI-radar

Bewaarde verwachtingen staan in `verificatie/radar/`; de toets is `backend/tools/toets_radar.py`.

## Radartoets 2026-12-01, 52.370 / 4.900 (KNMI RAD_NL25_RAC_FM_202612012050.h5, gemaakt 2026-12-02 12:42 UTC)

| Tijd NL | Vooruit (min) | Gemeten | Gemeten 3x3 max | KNMI | KNMI 3x3 max | Buienradar |
|---|---|---|---|---|---|---|
| 21:45 | 0 | 0,60 | 0,60 | 0,60 | 0,60 | – |
| 21:50 | 5 | 0,72 | 0,72 | 0,60 | 0,60 | – |
| 21:55 | 10 | 0,36 | 0,48 | 0,24 | 0,36 | 0,39 |
| 22:00 | 15 | 0,36 | 0,48 | 0,24 | 0,36 | 0,29 |
| 22:05 | 20 | 0,36 | 0,48 | 0,48 | 0,48 | 0,29 |
| 22:10 | 25 | 0,24 | 0,24 | 0,36 | 0,48 | 0,49 |
| 22:15 | 30 | 0,24 | 0,24 | 0,36 | 0,36 | 0,49 |
| 22:20 | 35 | 0,12 | 0,24 | 0,24 | 0,24 | 0,39 |
| 22:25 | 40 | 0,12 | 0,12 | 0,24 | 0,24 | 0,29 |
| 22:30 | 45 | 0,00 | 0,00 | 0,24 | 0,24 | 0,29 |
| 22:35 | 50 | 0,00 | 0,00 | 0,12 | 0,24 | 0,29 |
| 22:40 | 55 | 0,00 | 0,00 | 0,12 | 0,12 | 0,29 |
| 22:45 | 60 | 0,00 | 0,12 | 0,00 | 0,12 | 0,29 |
| 22:50 | 65 | 0,00 | 0,12 | 0,00 | 0,00 | 0,29 |
| 22:55 | 70 | 0,12 | 0,12 | 0,00 | 0,00 | 0,21 |
| 23:00 | 75 | 0,12 | 0,12 | 0,00 | 0,00 | 0,21 |
| 23:05 | 80 | 0,00 | 0,12 | 0,12 | 0,12 | 0,21 |
| 23:10 | 85 | 0,00 | 0,00 | 0,12 | 0,12 | 0,21 |
| 23:15 | 90 | 0,00 | 0,00 | 0,00 | 0,00 | 0,29 |
| 23:20 | 95 | 0,00 | 0,12 | 0,00 | 0,00 | 0,29 |
| 23:25 | 100 | 0,12 | 0,12 | 0,00 | 0,00 | 0,21 |
| 23:30 | 105 | 0,00 | 0,12 | 0,00 | 0,00 | 0,29 |
| 23:35 | 110 | 0,12 | 0,12 | 0,00 | 0,00 | 0,29 |
| 23:40 | 115 | 0,12 | 0,12 | 0,00 | 0,00 | 0,29 |
| 23:45 | 120 | 0,12 | 0,12 | 0,00 | 0,00 | 0,39 |
| 23:50 | 125 | 0,12 | 0,12 | – | – | 0,49 |

- tot 45 min vooruit, KNMI (10 vakjes): nat goed 9, gemist 0, vals alarm 1, droog goed 0; gemiddelde afwijking 0.12 mm/u
- tot 45 min vooruit, Buienradar (8 vakjes): nat goed 7, gemist 0, vals alarm 1, droog goed 0; gemiddelde afwijking 0.17 mm/u
- 45 tot 120 min vooruit, KNMI (15 vakjes): nat goed 0, gemist 6, vals alarm 4, droog goed 5; gemiddelde afwijking 0.08 mm/u
- 45 tot 120 min vooruit, Buienradar (16 vakjes): nat goed 7, gemist 0, vals alarm 9, droog goed 0; gemiddelde afwijking 0.23 mm/u

