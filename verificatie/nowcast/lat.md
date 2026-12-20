# De lat van de toetsperiode

**Bevestigd door Ima op 20 december 2026** ("Lat akkoord"), op het voorstel van 17 december in `lat-voorstel.md`,
met de aanvulling van 20 december: getoetst wordt de finalist van het toernooi. Vanaf nu telt `meet_nowcast.py
--toets` de toetsdagen mee, en `nowcast_toets.py toets` legt het model er één keer op.

## Wat er getoetst wordt

De verwachting op een plek, één keer, op de 59 dagen van de steekproef vanaf 1 juni 2026 (2 juni tot en met
11 december). Dezelfde 52 stations en dezelfde waarheid als in de hele meting: de radar zoals de steekproef hem mat.
Een uitgifte per heel uur. Het model kijkt 30 tot 120 minuten vooruit; het eerste kwartier blijft de
verplaatste radar, zoals het in de app bedoeld is.

Het model is de finalist van het toernooi: versie 2 plus de groepen A en B (275 kenmerken), trager leren (0,02),
geleerd op de 1.094 dagen van oktober 2020 tot en met september 2023, met de drempels die op de 50 kiesdagen van 2026
zijn afgesteld. Het venster krijgt zijn drempels op dezelfde manier.

## Wat vastligt

De modelbestanden en de drempels staan in `backend/data/onderzoek/fasec/` (niet in git). Hun controlegetal (SHA-256):

| Bestand | SHA-256 |
|---|---|
| `model_r4_finale.json` | `d0746477f8545e245040d18738cda2d1838f92bc0bda87ca78dca4adb0dc49a1` |
| `model_r4_finale_0.1.txt` | `893da2d85930f9c0ee03d04c25d9e43591aa324796b9fecada1e14862924c2f5` |
| `model_r4_finale_1.0.txt` | `7f36808fe25b33d71048b6433284c74a282ae1eb65b0afbec3357c702a22661b` |
| `model_r4_finale_5.0.txt` | `98f78aacd95609e546114eed4698de90337258879c03f065b031ef280b365069` |
| `drempels_2026_ronde4.json` | `0aed410545455dfa03b7f79dd2179ad858837f624912610ebea6acb980c1f31f` |

De scripts zijn die van commit `c0283f8677aa`: `nowcast_toets.py`, `nowcast_fasec.py`, `nowcast_kenmerken.py`,
`nowcast_kern.py`, `nowcast_extra_a.py`, `nowcast_extra_b.py`, `nowcast_archief.py`, `nowcast_harmonie.py`,
`meet_nowcast.py` en `regen_backend/geo.py`. `nowcast_toets.py` controleert dit alles voordat het een toetsdag
aanraakt. Na het openen verandert er niets meer aan het model op grond van deze dagen.

De toets, vanuit `backend`, met `REGEN_KENMERKEN_VERSIE=v3` en `REGEN_EXTRA=nowcast_extra_a,nowcast_extra_b`:

    python -I tools/nowcast_toets.py toets --processen 4

## De eisen

Alle vijf moeten gehaald worden. De raakscore (CSI) is steeds die na 60 tot 120 minuten, tenzij er iets anders staat.
Het interval is 90 %, uit een bootstrap over hele dagen.

1. **Beter dan wat de app nu toont.** De raakscore is minstens 10 % hoger dan die van de KNMI-nowcast, bij 0,1 en bij
   1 mm per uur, en het interval van het verschil blijft boven 0.
2. **Beter dan het venster.** Bij 0,1 mm per uur is het verschil minstens +0,02 en blijft het interval boven 0. Bij
   1 mm per uur is het verschil minstens +0,02; het interval wordt gemeld maar is geen eis.
3. **Niet te nat en niet te droog.** Het aantal keren dat regen verwacht wordt, gedeeld door het aantal keren dat het
   regende, ligt tussen 0,8 en 1,25, bij beide drempels.
4. **Het eerste half uur niet slechter.** Na 30 minuten is de raakscore bij 0,1 mm per uur niet lager dan die van de
   KNMI-nowcast, en bij 1 mm per uur hoogstens 0,01 lager.
5. **Zomer en najaar.** In juni tot en met september en in oktober tot en met december apart is de raakscore bij 0,1
   mm per uur hoger dan die van de KNMI-nowcast. De toetsperiode bevat geen winter en geen voorjaar; daarover zegt de
   toets niets.

## Wat gemeld wordt zonder eis

Buiige en aaneengesloten dagen apart, de vergelijking met het gemiddelde en één lid van de KNMI-menging, de
score per aantal minuten vooruit, en de Brier-score.

## Wat er niet in zit

De kaart. Die verandert nog in fase D en wordt daarna getoetst op nieuwe dagen, uit het meedraaien op de server.

## Wat de uitkomst betekent

- **Gehaald:** het model mag meedraaien op de server en daarna, na een goede proef, de app in.
- **Niet gehaald:** het model komt op deze basis niet in de app. De toetsdagen worden dan gewone kiesdagen. Een tweede
  poging kan alleen op nieuwe dagen, die het meedraaien op de server oplevert.

Hoe dan ook: na het openen zijn de toetsdagen geen toetsdagen meer. Een later model, zoals een neuraal netwerk, wordt
getoetst op dagen na 11 december 2026. De uitkomst wordt vastgelegd in `verificatie/nowcast.md`.
