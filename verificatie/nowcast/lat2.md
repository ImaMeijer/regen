# De lat van de tweede toets

**Bevestigd door Ima op 20 december 2026** ("Ik ga akkoord"), op het voorstel van dezelfde dag in
`lat2-voorstel.md`. Daar staat ook waarom: de drempels, en waarom 120 dagen.

De eerste toets (20 december 2026, `lat.md`) haalde vier van de vijf eisen. Bij 1 mm per uur verwachtte het model 1,33
keer zo vaak regen als er viel, en de grens is 1,25. Dit is de tweede en laatste poging met dit model.

## Wat er getoetst wordt

De verwachting op een plek, één keer, op alle dagen van 12 december 2026 tot en met 10 april 2027 (120 dagen), zonder
keuze. Een dag telt als het KNMI de gegevens heeft. Dezelfde 52 stations en dezelfde waarheid als in de hele meting:
de radar zoals `meet_nowcast.py` hem meet. Een uitgifte per heel uur. Het model kijkt 30 tot 120 minuten vooruit; het
eerste kwartier blijft de verplaatste radar.

Het model is hetzelfde als bij de eerste toets, tot op het bestand: de finalist van het toernooi (versie 2 plus de
groepen A en B, 275 kenmerken, trager leren), geleerd op de 1.094 dagen van oktober 2020 tot en met september 2023.
De drempels zijn die van het leren, die in `model_r4_finale.json` staan. Er wordt niets afgesteld op 2026. Het
venster krijgt ook zijn drempels van het leren, uit hetzelfde bestand.

De dagen komen van de laptop, die sinds 20 december alles ophaalt wat het model en de toets nodig hebben (zie
`verificatie/nowcast.md`, "Nieuwe dagen ophalen"). Het model rekent ze achteraf na, met alleen wat op dat moment
beschikbaar was, zoals bij de eerste toets.

## Wat vastligt

De modelbestanden staan in `backend/data/onderzoek/fasec/` (niet in git). Hun controlegetal (SHA-256), hetzelfde als
in `lat.md`:

| Bestand | SHA-256 |
|---|---|
| `model_r4_finale.json` | `d0746477f8545e245040d18738cda2d1838f92bc0bda87ca78dca4adb0dc49a1` |
| `model_r4_finale_0.1.txt` | `893da2d85930f9c0ee03d04c25d9e43591aa324796b9fecada1e14862924c2f5` |
| `model_r4_finale_1.0.txt` | `7f36808fe25b33d71048b6433284c74a282ae1eb65b0afbec3357c702a22661b` |
| `model_r4_finale_5.0.txt` | `98f78aacd95609e546114eed4698de90337258879c03f065b031ef280b365069` |

De drempels van het model en van het venster staan in `model_r4_finale.json` en vallen dus onder het eerste
controlegetal.

De rekenscripts zijn die van commit `6b03f7216eb2`: `nowcast_toets.py`, `nowcast_fasec.py`, `nowcast_kenmerken.py`,
`nowcast_kern.py`, `nowcast_extra_a.py`, `nowcast_extra_b.py` en `regen_backend/geo.py`. Wijkt een ervan af, dan gaat
de toets niet open.

De scripts die alleen ophalen (`meet_nowcast.py`, `nowcast_archief.py`, `nowcast_harmonie.py`) mogen tot de toets nog
veranderen, als het KNMI iets aan zijn bestanden verandert of het ophalen hapert. Zo'n wijziging verandert niet hoe
bestaande gegevens gelezen worden, staat met de reden in `verificatie/nowcast.md`, en `nowcast_toets.py toets2` zet
elke wijziging sinds deze commit in zijn uitvoer.

De toets, vanuit `backend`, met `REGEN_KENMERKEN_VERSIE=v3` en `REGEN_EXTRA=nowcast_extra_a,nowcast_extra_b`, op of
na 12 april 2027:

    python -I tools/nowcast_toets.py toets2 --processen 4

Ervoor kan `python -I tools/nowcast_toets.py gereed2` laten zien welke dagen compleet zijn. Dat telt alleen bestanden
en rekent niets uit. De proef op kiesdagen staat in `toets2_proef.txt`.

## Tot 10 april

Niemand kijkt naar de nieuwe dagen. Niet naar het model, en ook niet naar de KNMI-nowcast op die dagen.
`meet_nowcast.py score` en `nowcast_toets.py toets2` weigeren ze vóór 12 april 2027.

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

## Wat gemeld wordt zonder eis

Buiige en aaneengesloten dagen apart (met dezelfde regel als de steekproef, uit de uurgegevens van de stations), de
vergelijking met het gemiddelde en één lid van de KNMI-menging, de score per aantal minuten vooruit, en de
Brier-score.

## Wat de uitkomst betekent

- **Gehaald:** het model mag meedraaien op de server, zonder dat de app het toont. Na een goede proef mag het de app
  in. Tijdens de proef wordt verwacht/gemeten elke maand geteld. De zomer zit niet in deze toets. Valt juni tot en met
  september 2027 buiten 0,8 tot 1,25, dan gaat het model niet de app in voordat dat is opgelost.
- **Niet gehaald:** dit model komt niet in de app. Er komt geen derde poging met dit model. Een volgende toets is voor
  een ander model, op weer nieuwe dagen.

## Een tweede model op dezelfde dagen

*De regel voor welk model wint is op 24 december 2026 aangepast, zie de laatste aanvulling onderaan.*

Een ander model, zoals een neuraal netwerk, mag op dezelfde dagen en met dezelfde eisen getoetst worden, als het vóór
12 april 2027 op dezelfde manier is vastgelegd: een aanvulling op dit bestand met de controlegetallen en de commit van
zijn scripts. Halen beide de lat, dan wint het tweede model alleen als zijn raakscore bij 0,1 mm per uur hoger is dan
die van de beslisbomen en het interval van het verschil boven 0 blijft. Anders blijft het bij de beslisbomen: bij
gelijke score wint het eenvoudigste model. Is het tweede model niet op tijd klaar, dan krijgt het een eigen toets op
dagen na 10 april 2027.

## Wat er niet in zit

- De kaart. Die wordt later getoetst, op nieuwe dagen.
- De zomer en het najaar. De eerste toets ging over juni tot en met 11 december 2026 en haalde daar alles behalve eis
  3. Met de drempels van het leren was verwacht/gemeten daar 1,11 geweest. Dat is achteraf vastgesteld en telt niet als
  toets. Daarom de bewaking in de proef.

## Wat afwijkt van lat.md

`lat.md` zegt dat de nieuwe dagen uit het meedraaien op de server komen. Hier komen ze van de laptop, die alle
gegevens ophaalt en waarop het model de dagen achteraf narekent. Voor de eerlijkheid van de toets maakt dat niet uit:
het zijn dagen die niemand heeft gezien, en het model krijgt alleen wat op dat moment beschikbaar was. Het meedraaien
op de server komt na de toets, als proef.

De uitkomst wordt vastgelegd in `verificatie/nowcast.md`.

## Aanvulling van 21 december 2026: het model gaat live vóór de toets

**Besloten door Ima op 21 december 2026**, na de vraag waarom het model niet alvast live mag: "Ja ik wil live met de
drempel voor de ingreep (0.99 over het jaar waarde) op je plek. Het zou wel fijn zijn als we af en toe nog het verschil
kunnen meten en dit kunnen bijhouden (met normale nowcast)."

Waarom dat kan: de eerste toets haalde de eisen over de raakscore ruim (22 en 46 % beter dan de KNMI-nowcast). Hij
zakte alleen op eis 3, door de drempels die op januari tot en met mei 2026 waren bijgesteld. Met de drempels van het
leren is verwacht/gemeten over heel 2026 0,99. De toets van april blijft de bevestiging.

### Wat live gaat

- Het model van deze lat, tot op het bestand (dezelfde controlegetallen), met de drempels van het leren. Alleen 0,1
  en 1 mm per uur: het model voor 5 mm per uur is niet getoetst en gaat niet mee.
- Alleen op een plek: de staafjes voor de komende twee uur. De kaart blijft de KNMI-nowcast.
- De eerste 15 minuten blijven de KNMI-nowcast. Daarna zegt het model per kwartier droog, licht (0,1 tot 1 mm per uur)
  of vanaf 1 mm per uur. Het aantal mm komt van de KNMI-nowcast, binnen die klasse gehouden. Valt de KNMI-nowcast
  buiten de klasse, dan komt er een vaste, gewone waarde voor die klasse, bepaald op de trainingsjaren. Zo zegt de app
  bij 0,1 en 1 mm per uur precies wat het getoetste model zegt.
- Alleen op plekken in Nederland met 30 km rand, waar het model op geleerd heeft. Daarbuiten blijft de KNMI-nowcast.

### Wat blijft

- De toets op of na 12 april 2027: dezelfde dagen van de laptop, dezelfde eisen, dezelfde rekenscripts. De laptop
  rekent de dagen achteraf na, zoals hierboven staat.
- Het model en de drempels veranderen niet tot de toets, ook niet als we in de app iets zien wat ons niet bevalt.
  Teruggaan naar de KNMI-nowcast mag altijd: dat raakt de toets niet.
- Een tweede model (het netwerk, of netwerk en beslisbomen samen) mag nog op dezelfde dagen, als het vóór 12 april is
  vastgelegd zonder ooit op de nieuwe dagen te hebben gerekend. Wie de maandcijfers hieronder kent, weet hoe de
  beslisbomen het op deze dagen doen. Bij het tweede model wordt daarom niets op grond van die cijfers gekozen.

### Wat verandert

- "Tot 10 april kijkt niemand naar de nieuwe dagen" geldt niet meer helemaal. Het model is elke dag in de app te zien,
  en Ima wil het verschil met de KNMI-nowcast bijhouden. Dat gaat zo: de server bewaart voor de 52 stations bij elke
  uitgifte wat de app toonde en wat de KNMI-nowcast zei. Eens per maand legt de laptop dat naast de gemeten radar, op
  de hele uren zoals de toets: de raakscore bij 0,1 en 1 mm per uur na 60 tot 120 minuten, en verwacht/gemeten, voor
  het live model en voor de KNMI-nowcast. De uitkomst komt in `verificatie/nowcast-live.md`. Dat is een meting, geen
  toets. Er hangt niets van af, behalve het eerste punt van het voorstel hieronder.
- De uitkomst van de server mag naast de narekening van de laptop gelegd worden, zonder de gemeten regen, om te zien
  dat de keten op de server hetzelfde rekent.
- "Wat de uitkomst betekent" hierboven geldt niet meer zoals het er staat. Daarvoor in de plaats komt het voorstel
  hieronder.

### Voorstel van Claude, nog niet bevestigd door Ima

- Scoort het live model in een maand bij 0,1 mm per uur lager dan de KNMI-nowcast, dan zoek ik eerst een fout in de
  keten. Is er geen fout, dan beslist Ima of de app teruggaat naar de KNMI-nowcast.
- Toets gehaald: het model blijft. De kaart volgt pas na een eigen toets.
- Toets niet gehaald op eis 1, 2, 4 of 5: de app gaat terug naar de KNMI-nowcast.
- Toets alleen niet gehaald op eis 3: het model blijft, en de drempels worden daarna opnieuw bepaald op een heel jaar.

Het bouwplan staat in de vault: Regenapp - Onderzoek regenverwachting twee uur, live zetten 21 december 2026.

## Aanvulling van 22 december 2026: het hoogtebeeld

**Akkoord van Ima op 22 december 2026.** Aanleiding is de onafhankelijke review van dezelfde dag.

Hierboven staat twee keer dat het model alleen krijgt wat op dat moment beschikbaar was. Voor de hoogte van de buien
klopt dat niet. Het KNMI publiceert dat beeld pas 5 tot 6 minuten na zijn tijd, de radar meestal na 1 tot 2 minuten.
De eerste toets gebruikte het beeld alsof het er al was, en de tweede toets doet dat ook.

**Voor de toets verandert er niets.** Dezelfde modelbestanden, drempels, rekenscripts, dagen en eisen.

**Live gebruikt het model alle hoogtebeelden van 5 minuten eerder**, zodat de server niet hoeft te wachten. Ontbreekt
de hoogte, dan rekent het model door zonder. Ontbreekt een andere bron, dan toont de app de KNMI-nowcast.

Wat dat scheelt, gemeten met het model van deze lat op de 109 open dagen van 2026 (2.424 uitgiften, tot en met 11
december; de nieuwe dagen zijn niet gebruikt). De raakscore na 60 tot 120 minuten, met een interval van 95 % over weken:

| | 0,1 mm per uur | 1 mm per uur |
|---|---|---|
| Hoogtebeeld zoals in de toets | 0,539 | 0,332 |
| Beeld van 5 minuten eerder, zoals live | 0,538 | 0,332 |
| Verschil | -0,0008 (-0,0019 tot +0,0006) | -0,0006 (-0,0033 tot +0,0018) |
| Uitspraken die anders uitvallen | 1,1 % | 0,4 % |
| Zonder hoogte | 0,534 | 0,321 |

Het verschil is niet aangetoond. De toets zegt dus ook iets over het model dat live staat, maar niet tot op elke
uitspraak: de zin hierboven dat de app precies zegt wat het getoetste model zegt, geldt op dit verschil na.

Een narekening op de laptop die laat zien of de server hetzelfde rekent, gebruikt ook de beelden van 5 minuten eerder.

## Aanvulling van 24 december 2026: een tweede model, beslisbomen en netwerk samen

**Besluit van Ima, 24 december 2026** ("Ja, vastleggen"). De menging van beslisbomen en netwerk doet als tweede model
mee op dezelfde dagen, met dezelfde vijf eisen. Dit is het geval uit "Een tweede model op dezelfde dagen" hierboven.

**Wat vastligt.** Het gewicht, de drempels en de controlegetallen van alle modelbestanden staan in `menging.md`, in
dezelfde map. Alles komt uit de trainingsjaren 2020 tot 2023. Er wordt niets meer aan veranderd. De berekening is die
van de klasse `Model` in `backend/tools/nowcast_live.py`, met `nowcast_menging.py` en `nowcast_netwerk.py`, zoals in
de commit waarmee deze aanvulling in de repo kwam.

**De volgorde.** De menging is vastgezet op 24 december om 08:41 en rekende om 08:49 voor het eerst op een nieuwe dag,
live op de laptop. Niets is gekozen met kennis van de dagen vanaf 12 december. Wie in de app op de laptop kijkt, ziet
wel wat het model zegt, maar de uitkomsten worden niet bewaard en niet naast de gemeten regen gelegd.

**Hoe het getoetst wordt.** Op dezelfde uitgiften, stations en kenmerken als de beslisbomen, dus ook met hetzelfde
hoogtebeeld. Het verschil met de beslisbomen is gepaard.

**Wat nog moet, vóór 12 april 2027.** Het script dat de menging op de nieuwe dagen narekent en naast de beslisbomen
zet, bestaat nog niet. Het komt in een eigen bestand, want de rekenscripts van de eerste toets blijven zoals ze zijn.
Het wordt eerst geprobeerd op dagen die al open zijn. Is het niet op tijd klaar, dan krijgt de menging een eigen toets
op dagen na 10 april 2027.

**Wat niet verandert.** De toets van de beslisbomen, hun modelbestanden, drempels en rekenscripts. Ook het besluit van
21 december over wat live komt blijft staan: dat gaat over de beslisbomen, tot Ima anders beslist.

## Aanvulling van 24 december 2026: wanneer het tweede model wint

**Besluit van Ima, 24 december 2026** ("Verder mag je ook die ene regel van de toets in april aanpassen"), op advies van
Claude van dezelfde dag.

**De regel was:** halen beide modellen de lat, dan wint het tweede alleen als het bij 0,1 mm per uur beter is en het
interval van het verschil boven 0 blijft.

**De regel wordt:** halen beide modellen de lat, dan wint het tweede als het bij 0,1 of bij 1 mm per uur beter is dan de
beslisbomen met het interval van het verschil boven 0, en bij de andere drempel niet aantoonbaar slechter is (het
interval ligt daar niet helemaal onder 0). Anders blijft het bij de beslisbomen. De maat blijft de raakscore na 60 tot
120 minuten, met een interval van 90 % uit een bootstrap over hele dagen, gepaard op dezelfde uitgiften.

**Waarom.** Op de open dagen van 2026 is de menging bij 1 mm per uur aantoonbaar beter (+0,012) en bij 0,1 mm per uur
gelijk (+0,002, niet aangetoond). De oude regel keek alleen naar de drempel waar het netwerk weinig toevoegt. Zie
`verificatie/nowcast.md`, "Beslisbomen en netwerk samen op 2026".

**Is dit nog eerlijk?** De reden komt van dagen tot en met 11 december 2026. Op de dagen daarna is nog niets naast de
gemeten regen gelegd, ook niet voor de maandmeting. Wel heeft het tweede model nu twee kansen in plaats van een, dus het
wint iets eerder door toeval. Daar staat tegenover dat het bij de andere drempel niet slechter mag zijn. De vijf eisen
van de lat blijven voor beide modellen hetzelfde.

**Op de server.** Ima besloot dezelfde dag dat beslisbomen en netwerk samen op de server gaan meedraaien, zonder dat de
app het toont. Voor het tonen in de app is een apart besluit nodig.

## Aanvulling van 26 december 2026: naar de app, eerst alleen voor Ima

**Besluit van Ima, 26 december 2026** ("Ja, ga bouwen"), op dit voorstel van Claude van dezelfde dag:

- **Beslisbomen en netwerk gaan samen de app in**, met de vaste menging van `menging.md`. Dat komt in de plaats van het
  besluit van 21 december, dat alleen over de beslisbomen ging. De regels voor de staafjes blijven die van 21 december.
- **Eerst alleen zichtbaar voor Ima** (`?eigen=1` in de app). Voor iedereen vanaf 7 januari 2027, als de dagelijkse controle
  goed blijft; dan zijn er 14 dagen geteld. Het moment zelf is weer een besluit van Ima.
- **Valt de toets van april tegen, dan gaat de app terug naar de KNMI-nowcast.** Alleen als het enkel misgaat op de
  hoeveelheid regen (eis 3), blijft het model en worden de drempels daarna opnieuw bepaald. Dat waren de punten 3 en 4 van
  het voorstel van 21 december.

Nog open: punt 1 van dat voorstel (wat er gebeurt als een maandmeting onder de KNMI-nowcast uitkomt).

**Wat dit voor de toets betekent.** Niets: beide modellen, de drempels, de dagen en de eisen blijven zoals ze zijn. Ima ziet
nu wel wat de menging op nieuwe dagen zegt. Er wordt niets op grond daarvan veranderd.
