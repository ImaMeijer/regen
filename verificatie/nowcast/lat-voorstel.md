# Voorstel voor de lat van de toetsperiode

Voorstel van Claude, 17 december 2026. **Nog niet bevestigd door Ima.** Pas na haar bevestiging komt deze tekst in
`lat.md` te staan, en pas dan laat `meet_nowcast.py --toets` de toetsdagen toe.

## Wat er getoetst wordt

De verwachting op een plek, één keer, op de 59 dagen van de steekproef vanaf 1 juni 2026. Dezelfde 52 stations en
dezelfde waarheid als in de hele meting: de radar zoals de steekproef hem mat. Een uitgifte per heel uur. Het model
kijkt 30 tot 120 minuten vooruit; het eerste kwartier blijft de verplaatste radar, zoals het in de app bedoeld is.

Vooraf ligt alles vast: de modelbestanden, de drempels en de commit van de scripts, met hun controlegetal in
`lat.md`. Na het openen verandert er niets meer aan het model op grond van deze dagen.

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

Waarom eis 2 bij 1 mm per uur geen interval vraagt: met 59 dagen is dat interval ongeveer 0,05 breed. Een echt
verschil van 0,04 zou dan nog één op de zes keer worden afgekeurd.

## Wat gemeld wordt zonder eis

Buiige en aaneengesloten dagen apart, de vergelijking met het gemiddelde en één lid van de KNMI-menging, de score per
aantal minuten vooruit, en de Brier-score.

## Wat er niet in zit

De kaart. Die verandert nog in fase D en wordt daarna getoetst op nieuwe dagen, uit het meedraaien op de server.

## Wat de uitkomst betekent

- **Gehaald:** het model mag meedraaien op de server en daarna, na een goede proef, de app in.
- **Niet gehaald:** het model komt op deze basis niet in de app. De toetsdagen worden dan gewone kiesdagen. Een tweede
  poging kan alleen op nieuwe dagen, die het meedraaien op de server oplevert.

De uitkomst wordt hoe dan ook vastgelegd in `verificatie/nowcast.md`.

## Ter vergelijking: de kiesdagen van 2026

Op de 50 kiesdagen (januari tot en met mei 2026) haalde het model 0,532 en 0,272, tegen 0,450 en 0,193 voor de
KNMI-nowcast (+18 % en +41 %) en 0,491 en 0,230 voor het venster (+0,041 en +0,042). Verwacht gedeeld door gemeten was
1,04 en 0,74. Die 0,74 valt buiten eis 3. Daarom zijn op 17 december de drempels bijgesteld op de kiesdagen (het model
zelf niet). Afgesteld op de ene helft van de dagen en gescoord op de andere: 0,527 en 0,293, met verwacht gedeeld door
gemeten 1,01 en 1,07. Met die drempels wordt de toetsperiode gescoord.

## Na het toernooi (20 december 2026)

De eisen blijven zoals hierboven. Wat verandert is het model dat getoetst wordt: de finalist van het toernooi
(versie 2 plus de groepen A en B, trager leren, `model_r4_finale_*`), met zijn drempels uit
`drempels_2026_ronde4.json`. Op de kiesdagen van 2026, afgesteld op de ene helft van de dagen en gescoord op de
andere: 0,535 en 0,312, tegen 0,450 en 0,193 voor de KNMI-nowcast (+19 % en +62 %) en 0,487 en 0,234 voor het venster
(+0,048 en +0,078). Verwacht gedeeld door gemeten 1,01 en 1,06. Na 30 minuten 0,714 en 0,506, tegen 0,666 en 0,445
voor de KNMI-nowcast. Eis 1 tot en met 4 worden daar dus gehaald. Eis 5 is op de kiesdagen niet na te gaan, die
lopen van januari tot en met mei.
