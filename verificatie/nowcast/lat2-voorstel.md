# Voorstel voor de lat van de tweede toets

**Een voorstel van 20 december 2026, nog niet bevestigd.** Pas als Ima het bevestigt, komt de tekst in `lat2.md` en
ligt alles vast. Tot dan blijven de nieuwe dagen dicht: `meet_nowcast.py score` weigert ze zolang `lat2.md` er niet is.

De eerste toets (20 december 2026, `lat.md`) haalde vier van de vijf eisen. Bij 1 mm per uur verwachtte het model 1,33
keer zo vaak regen als er viel, en de grens is 1,25. Volgens `lat.md` kan een tweede poging alleen op nieuwe dagen.

## Wat er anders is dan bij de eerste toets

1. **De drempels.** Het model blijft precies hetzelfde: dezelfde bestanden, met hetzelfde controlegetal als in
   `lat.md`. De drempels gaan terug naar die van het leren (2020 tot 2023), die in `model_r4_finale.json` staan. Er
   wordt niets meer afgesteld op 2026. Het venster krijgt ook zijn drempels van het leren.
2. **De dagen.** Alle dagen van 12 december 2026 tot en met 10 april 2027, 120 dagen, zonder keuze. Een dag telt als
   het KNMI de gegevens heeft. De laptop haalt ze sinds 20 december op (`verificatie/nowcast.md`, "Nieuwe dagen
   ophalen"). Het model rekent ze achteraf na, met alleen wat op dat moment beschikbaar was, zoals bij de eerste toets.
3. **Eis 5.** De periode heeft geen zomer en geen najaar. De twee helften tellen apart: 12 december tot en met
   9 februari, en 10 februari tot en met 10 april.

Al het andere blijft zoals in `lat.md`: de 52 stations, de radar als waarheid, een uitgifte per heel uur, 30 tot 120
minuten vooruit, en de eisen 1 tot en met 4 met dezelfde getallen.

## Waarom de drempels van het leren

Uitgezocht op 20 december, op de trainingsjaren en op de 109 dagen van 2026 die nu allemaal kiesdagen zijn
(`backend/tools/nowcast_seizoen.py`, uitvoer in `seizoen.txt`). Verwacht/gemeten bij 1 mm per uur, na 60 tot 120
minuten:

| Drempels | Heel 2026 | januari tot en met mei | juni tot en met september | oktober tot en met december |
|---|---|---|---|---|
| Van het leren | 0,99 | 0,78 | 1,12 | 1,10 |
| Afgesteld op januari tot en met mei 2026 (de eerste toets) | 1,21 | 1,00 | 1,32 | 1,34 |
| Een drempel per halfjaar, uit de trainingsjaren | 0,99 | 0,78 | 1,11 | 1,09 |
| Afgesteld op heel 2026, kruislings | 1,00 | 0,81 | 1,11 | 1,11 |

- Over het hele jaar kloppen de drempels van het leren: 0,99.
- In de trainingsjaren is er geen vast patroon per seizoen. Januari tot en met mei geeft 0,98, juni tot en met
  september 1,04, oktober tot en met december 1,03. Een drempel per halfjaar verandert dan ook niets.
- Een deel van het jaar schommelt wel van jaar tot jaar: tussen 0,85 en 1,13 in de trainingsjaren. De 0,78 en 1,12 van
  2026 passen daarbij. Wie de drempel op zo'n deel afstelt, stelt af op die schommeling. Dat gebeurde op 17 december.
- De 1,33 van de eerste toets was geen pech: het interval is 1,23 tot 1,42.
- Bij 0,1 mm per uur speelt dit niet: 1,01 tot 1,03 in elk deel van 2026.

## Waarom 120 dagen

Eis 3 vraagt 0,8 tot 1,25. Een kort tijdvak kan daar door toeval buiten vallen, ook als de drempel goed staat. In de
trainingsjaren, elk tijdvak van zoveel dagen achter elkaar:

| Tijdvak | Laagste en hoogste bij 1 mm per uur | Buiten 0,8 tot 1,25 |
|---|---|---|
| 60 dagen | 0,59 tot 1,26 | 7 % |
| 93 dagen | 0,73 tot 1,15 | 3 % |
| 120 dagen | 0,82 tot 1,14 | 0 % |
| 180 dagen | 0,83 tot 1,11 | 0 % |

Met 120 dagen zegt eis 3 iets over het model en niet over het toeval. De eis zelf blijft zoals hij was.

## De eisen

Alle vijf moeten gehaald worden. De raakscore (CSI) is die na 60 tot 120 minuten, tenzij er iets anders staat. Het
interval is 90 %, uit een bootstrap over hele dagen.

1. **Beter dan wat de app nu toont.** De raakscore is minstens 10 % hoger dan die van de KNMI-nowcast, bij 0,1 en bij
   1 mm per uur, en het interval van het verschil blijft boven 0.
2. **Beter dan het venster.** Bij 0,1 mm per uur is het verschil minstens +0,02 en blijft het interval boven 0. Bij
   1 mm per uur is het verschil minstens +0,02; het interval wordt gemeld maar is geen eis.
3. **Niet te nat en niet te droog.** Het aantal keren dat regen verwacht wordt, gedeeld door het aantal keren dat het
   regende, ligt tussen 0,8 en 1,25, bij beide drempels.
4. **Het eerste half uur niet slechter.** Na 30 minuten is de raakscore bij 0,1 mm per uur niet lager dan die van de
   KNMI-nowcast, en bij 1 mm per uur hoogstens 0,01 lager.
5. **Beide helften.** In 12 december tot en met 9 februari en in 10 februari tot en met 10 april apart is de raakscore
   bij 0,1 mm per uur hoger dan die van de KNMI-nowcast.

## Hoe het gaat

- Bij het bevestigen worden het model, de drempels en de scripts vastgelegd, met controlegetallen en een commit, zoals
  in `lat.md`. Daarna verandert er niets meer.
- Tot en met 10 april 2027 kijkt niemand naar de nieuwe dagen. Niet naar het model, en ook niet naar de KNMI-nowcast op
  die dagen.
- Na 10 april gaat de periode één keer open. De uitkomst komt in `verificatie/nowcast.md`.

## Wat de uitkomst betekent

- **Gehaald:** het model mag meedraaien op de server, zonder dat de app het toont. Na een goede proef mag het de app
  in. Tijdens de proef wordt verwacht/gemeten elke maand geteld. De zomer zit niet in deze toets. Valt juni tot en met
  september 2027 buiten 0,8 tot 1,25, dan gaat het model niet de app in voordat dat is opgelost.
- **Niet gehaald:** dit model komt niet in de app. Er komt geen derde poging met dit model. Een volgende toets is voor
  een ander model, op weer nieuwe dagen.

## Een tweede model op dezelfde dagen

Een ander model, zoals een neuraal netwerk, mag op dezelfde dagen en met dezelfde eisen getoetst worden, als het vóór
het openen op dezelfde manier is vastgelegd. Halen beide de lat, dan wint het tweede model alleen als zijn raakscore bij
0,1 mm per uur hoger is dan die van de beslisbomen en het interval van het verschil boven 0 blijft. Anders blijft het
bij de beslisbomen: bij gelijke score wint het eenvoudigste model. Is het tweede model niet op tijd klaar, dan krijgt
het een eigen toets op dagen na 10 april 2027.

## Wat er niet in zit

- De kaart. Die wordt later getoetst, op nieuwe dagen.
- De zomer en het najaar. De eerste toets ging over juni tot en met 11 december 2026 en haalde daar alles behalve eis
  3. Met de drempels van het leren was verwacht/gemeten daar 1,11 geweest. Dat is achteraf vastgesteld en telt niet als
  toets. Daarom de bewaking in de proef.

## Wat afwijkt van lat.md

`lat.md` zegt dat de nieuwe dagen uit het meedraaien op de server komen. In dit voorstel komen ze van de laptop, die
alle gegevens ophaalt en waarop het model de dagen achteraf narekent. Voor de eerlijkheid van de toets maakt dat niet
uit: het zijn dagen die niemand heeft gezien, en het model krijgt alleen wat op dat moment beschikbaar was. Het
meedraaien op de server vraagt bouwwerk en komt na de toets, als proef.
