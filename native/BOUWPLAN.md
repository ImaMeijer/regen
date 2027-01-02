# Bouwplan: De Regenapp als native iOS-app

Gemaakt op 2 januari 2027, bij versie 73 van de web-app (commit `1749f5c`). Regelnummers in dit plan gelden voor die versie; zoek bij twijfel op de naam van de functie.

Dit plan is geschreven om op een Mac te worden uitgevoerd door een AI-assistent die in de map van de repo kan lezen, schrijven en commando's draaien, samen met Ima. Het staat op zichzelf: alles wat de assistent moet weten staat hier of in de repo. Er is geen toegang nodig tot eerdere gesprekken, tot de map `qa/` (die staat niet in git) of tot Ima's notities.

## 1. Hoe je dit plan gebruikt

### Voor Ima

1. Zorg dat dit bestand op de Mac staat: het zit in de repo onder `native/BOUWPLAN.md`.
2. Doe op de Mac de voorbereiding van fase 0 ("Wat Ima zelf doet").
3. Open de assistent in de map van de repo en plak de startopdracht hieronder.
4. De assistent werkt één fase tegelijk. Aan het eind van elke fase staat een kijklijst: jij bekijkt de proefapp op je iPhone naast de app uit de App Store en zegt wat goed is en wat niet.
5. Begin je een nieuw gesprek, plak dan dezelfde startopdracht. De assistent leest in `native/STAND.md` waar jullie waren.

Gebruik een assistent die zelf in de map kan werken (bij ChatGPT is dat Codex). Een gewoon chatvenster waarin je code heen en weer kopieert werkt ook, maar is voor dit werk veel te traag.

### Startopdracht (plakken in een nieuw gesprek)

```text
Je gaat de iOS-app van De Regenapp native herbouwen in Swift, in de map native/ van deze repo.

Lees eerst native/BOUWPLAN.md helemaal. Lees daarna native/STAND.md als dat bestaat: daar staat waar we zijn en wat Ima heeft besloten. Houd je aan de werkafspraken in hoofdstuk 3 van het plan.

Werk aan de eerstvolgende open stap van de lopende fase. Eén fase tegelijk. Stop aan het eind van een fase en geef mij de kijklijst van die fase, zodat ik op mijn iPhone kan vergelijken.

Schrijf aan mij in gewoon Nederlands, kort, zonder vaktaal. Ik ben geen Swift-programmeur. Zeg het erbij als ik zelf iets moet doen in Xcode of op mijn iPhone, stap voor stap.

Werk na elke afgeronde stap native/STAND.md bij en commit met een Nederlands bericht dat zegt wat er veranderde en waarom.

Verander niets buiten native/ en .github/workflows/native.yml, behalve waar het plan dat uitdrukkelijk noemt. De web-app (app.js, kaarten.js, app.css, index.html) is de maatstaf: lees hem, verander hem niet.
```

## 2. Doel en grenzen

**Doel.** Een iOS-app in Swift en SwiftUI die hetzelfde laat zien en hetzelfde doet als de web-app van nu, en die de huidige app in de App Store vervangt als update (versie 2.0, kenmerk `nl.regenapp.app`).

**Eerst gelijk, dan beter.** Tot en met fase 7 komt er niets bij en gaat er niets af. Dezelfde cijfers, dezelfde woorden, dezelfde icoontjes op hetzelfde moment en dezelfde plaats. Waar de web-app een onderdeel van iOS nabootst (het blad van onder, het zoekveld, een lijst, een melding onderin), gebruikt de native app het echte onderdeel van iOS.

**Parallel testen.** Tot fase 8 heet de app "Regen proef" en heeft hij het kenmerk `nl.regenapp.proef`. Daardoor staat hij naast de app uit de App Store op de iPhone. Er gaat niets naar de App Store of TestFlight vóór fase 8, en dan alleen na Ima's ja.

**Wat blijft zoals het is.**

- De web-app. Die blijft bestaan voor Android en de browser, en blijft de maatstaf voor de rekenregels.
- De server (`backend/`, `https://api.regenapp.nl`). De native app gebruikt dezelfde adressen en krijgt dezelfde antwoorden. Er is voor dit plan geen wijziging op de server nodig.
- De huidige iOS-app (de map `ios/`, een Capacitor-schil om de web-app). Die blijft te bouwen tot 2.0 is goedgekeurd, als terugvaloptie.

**Buiten dit plan.** Een widget, meldingen, een Apple Watch-app, iPad, Android. Widget en meldingen staan kort in hoofdstuk 9, voor na 2.0.

## 3. Werkafspraken voor de assistent

1. **De web-app is de maatstaf.** Neem elke regel, drempel en tekst letterlijk over. Lijkt iets in de web-app fout of onhandig, bouw het dan toch zo na en zet de vraag in `native/STAND.md` onder "Vragen voor Ima". Verzin geen eigen regels.
2. **Blijf in je eigen map.** Alleen `native/` en `.github/workflows/native.yml`. De enige uitzondering staat in fase 0 (één regel in `publiceren.yml`). Op een andere computer wordt tegelijk aan de web-app en de server gewerkt; wie daar iets verandert, krijgt botsingen.
3. **Werk op `main`.** Begin elke sessie met `git pull --rebase`. Push aan het eind van een sessie.
4. **Dezelfde namen als in `app.js`.** Een functie die `nextRain` heet, heet in Swift ook `nextRain`. Zo is elke regel terug te vinden. Teksten op het scherm zijn Nederlands en komen letterlijk uit de web-app.
5. **`now` en de tijdzone zijn altijd een parameter** in de rekenkern, nooit de klok van het toestel. Anders zijn de uitkomsten niet te toetsen.
6. **Geen pakketten van derden** zonder Ima's ja. Alles kan met wat Apple meelevert (SwiftUI, Foundation, CoreLocation, WebKit voor de overstap).
7. **Geen geheimen in de repo.** De repo is openbaar. Geen sleutels, geen wachtwoorden, geen Team ID (zie fase 0).
8. **Privacy blijft gelijk.** Verzoeken gaan alleen naar `api.regenapp.nl` en `api.pdok.nl`. Een positie gaat altijd afgerond op 3 decimalen de deur uit (ongeveer 100 meter). Geen meetdiensten, geen volgcode.
9. **Houd `native/STAND.md` bij** na elke stap (zie hieronder). Een nieuw gesprek weet niets van het vorige.
10. **Commitberichten in het Nederlands**, in gewone zinnen: wat er veranderde en waarom.
11. **Stop bij een keuze die van Ima is** (hoofdstuk 10). Staat er in `STAND.md` nog geen besluit, gebruik dan het voorstel uit het plan en noteer dat je dat deed.
12. **Niet doen:** iets insturen bij Apple, de server aanpassen, accounts aanmaken, betaalde diensten gebruiken.

### STAND.md

`native/STAND.md` heeft vaste kopjes:

- **Waar we zijn:** de fase, de stap, wat het laatst is gedaan.
- **Web-app gevolgd tot en met versie:** het nummer (`APP_VERSION` in `app.js`) waarmee de native app gelijk loopt.
- **Besluiten van Ima:** met datum.
- **Vragen voor Ima:** wat opviel en nog geen antwoord heeft.
- **Nog te doen in deze fase.**
- **Tests die zijn overgezet, later komen of vervallen** (zie fase 1).

### Bijhouden wat er in de web-app verandert

De web-app krijgt tijdens de herbouw nieuwe versies. Begin elke sessie zo:

1. `git pull --rebase`.
2. Vergelijk `APP_VERSION` in `app.js` met het nummer in `STAND.md`.
3. Is de web-app verder, lees dan `git log` voor `app.js`, `kaarten.js`, `app.css` en `index.html` sinds dat nummer, en de kopjes "Versie NN" in `README.md` (daar staat per versie wat er veranderde en waarom).
4. Maak de gouden bestanden opnieuw (hoofdstuk 7). Waar de Swift-tests dan falen, is een regel veranderd: neem hem over.
5. Zet het nieuwe nummer in `STAND.md`.

## 4. Wat er nu is

### Bestanden

| Bestand | Wat erin zit |
|---|---|
| `app.js` (±4.900 regels) | Alles behalve de kaarten. Hoofdstukken (regelnummer in versie 73): 0 constanten (10), 1 rekenregels (70), 2 grafiekmotor in SVG (366), 3 toestand en ophalen (1232), 4 schermen (1821), 4b de levende lucht (3681), 5 bediening (4042), 6 zelftests (4822), 7 opstarten (4864). |
| `kaarten.js` (±1.800 regels) | De windkaart (`Wind`, vanaf regel 29) en de regenkaart (`Regen`, vanaf 918), en het ophalen voor beide (vanaf 1684). Alles op canvas, zonder bibliotheek. |
| `kaart.js` | De ondergrond van de kaarten: kust, grenzen, provincies en plaatsen als getallenrijen (`KAART`). Gemaakt door `backend/tools/maak_kaart.py`. |
| `app.css`, `kaarten.css` | Kleuren, maten en beweging. De kleuren staan als tokens bovenaan `app.css`: licht (regel 2), donker (regel 93) en "glas over de lucht" (regel 705). |
| `index.html` | Het geraamte: kop, inhoud, het blad Plaatsen, de melding onderin. |
| `tests.js` | 132 zelftests. Draaien in de browser met `?test=1`. |
| `README.md` | Per versie wat er veranderde en waarom. Lees het kopje van een versie als een regel onduidelijk is. |
| `backend/README.md` | Wat de server levert, per adres, met de vorm van het antwoord. |
| `ios/` | De huidige iOS-app: een Capacitor-schil. Bruikbaar als voorbeeld voor `Info.plist`, het icoon en het opstartscherm. |
| `.github/workflows/ios.yml` | Bouwt de huidige iOS-app en stuurt hem naar TestFlight. Voorbeeld voor fase 8. |

### Schermen

Er is één beginscherm, Overzicht. Al het andere opent als blad van onder, zoals in Apple Weer. De namen in de code staan in `TABS` en `SUBPAGES`.

| Scherm (naam in code) | Getekend door | Wat erop staat |
|---|---|---|
| Overzicht (`overview`) | `renderWeek` | De plaats als titel, het weer van nu (`nowCard`, `weatherLine`) met een boompje in de wind van nu dat Wind opent, KNMI-waarschuwingen (`warnBlock`), de regenregel met mini-radar (`rainRow`), de uurstrook (`hourStrip`) en de dagen van de week (`weekDays`). |
| Regen (`rain`) | `renderRain` | Eerstvolgende neerslag (`nextRain`), Komende 2 uur (staven per 5 minuten), de uren daarna met de kanslijn. Knop naar de regenkaart. |
| Per uur (`hours`) | `renderOverview` | Temperatuurlijn met weericoontjes, wind, regen; de tegel bovenaan leest de grafiek uit. |
| Een dag (`day`) | `renderDayPage` | Een dag die uit HARMONIE komt (`d.src === 'harmonie'`, meestal vandaag en morgen) krijgt de pagina van Per uur voor die dag; een latere dag komt uit het ECMWF-ensemble (`renderEnsDay`). Welke dagen een eigen pagina hebben staat in `hasDayPage`. Vegen naar links en rechts gaat naar de dag ernaast. |
| Wind (`wind`) | `renderWind` | De boom in de wind (`makeTree`, `windTree`, `setTree`), het windveld, de windstrook (`windStrip`). Knop naar de windkaart. |
| Windkaart, Regenkaart (`windmap`, `rainmap`) | `renderMap` en `kaarten.js` | Kaart met tijdbalk, afspeelknop, legenda en een stip op de gekozen plek. |
| Info (`info`) | `renderInfo` | Uitleg, bronnen, de schaal van Beaufort, wat er niet lukte, links naar privacy en hulp. |
| Plaatsen (blad) | `openSheet`, `showPlaces` | Zoeken (PDOK), "Mijn locatie", favorieten met het weer van nu per plaats. |

Daarnaast: het scherm zonder gegevens (`errorState`), buiten Nederland (`outsideState`), de regel bij verouderde gegevens (`staleNote`, `staleText`) en de korte melding onderin (`toast`).

### Waar de gegevens vandaan komen

Alles komt van de eigen server, behalve plaatsnamen.

| Adres | Gebruik |
|---|---|
| `GET /v1/point?lat=..&lon=..` | Radar voor 2 uur (`nowcast`), metingen van stations, waarschuwingen, de gemeten uren van vandaag (`past`). Met `&nowcast=eigen` de staven van het eigen model. |
| `GET /v1/forecast?lat=..&lon=..` | HARMONIE per uur. |
| `GET /v1/ensemble?lat=..&lon=..` | Het HARMONIE-ensemble: kans op regen en de band. |
| `GET /v1/ecmwf?lat=..&lon=..` | Het ECMWF-ensemble: dag 3 tot 7. |
| `GET /v1/windfield` | Wind voor de windkaart (binair, begint met `RGW1`). |
| `GET /v1/field?layer=pressure&run=..` | Luchtdruk voor de isobaren (binair, `RGF1`). |
| `GET /v1/field?layer=precipitation` | Neerslag van HARMONIE voor de regenkaart (binair, `RGF1`). |
| `GET /v1/rainmap` | Radarbeelden voor de regenkaart (binair, `RGR1`). |
| `api.pdok.nl/.../suggest` | Plaatsen zoeken (`geoUrl`, `placesFromPdok`). |
| `api.pdok.nl/.../reverse` | De plaatsnaam bij een positie (`placeUrlNl`, `placeFromPdok`). |

De precieze vorm van elk antwoord staat in `backend/README.md` onder "Modellen" en "API". De server antwoordt `404` buiten Nederland en `503` zolang er nog geen gegevens zijn. Cloudflare laat per internetadres hoogstens 60 verzoeken per 10 seconden door; daarom zijn er hoogstens 12 favorieten.

### Wanneer de app ophaalt

| Regel | Waarde | In de code |
|---|---|---|
| Verversen terwijl de app open is | elke 5 minuten | `REFRESH_EVERY` |
| Opnieuw proberen na een fout | 30 s, daarna steeds dubbel, tot 5 minuten | `retryDelay` |
| Terug uit de achtergrond | meteen, als de gegevens ouder zijn dan 2 minuten | einde van hoofdstuk 5 in `app.js` |
| Verbinding terug | meteen, als er iets mislukt of uit bewaring kwam | idem |
| Een verzoek afbreken | na 15 seconden | `FETCH_TIMEOUT` |
| Melding "verouderd" | een bron ouder dan 10 minuten | `STALE_AFTER`, `staleSince` |
| Bewaarde kopie nog bruikbaar | radar 30 minuten, metingen 2 uur, modellen 24 uur | `MAX_AGE` |
| Mijn locatie opnieuw vragen | bij openen en bij terugkomen na 2 minuten | `HERE_EVERY`, `locate` |
| Mijn locatie: opnieuw ophalen | na 300 meter, of verder als de positie onnauwkeurig is (tot 2 km) | `hereStep` |
| Weer per favoriet bewaren | 5 minuten | `placeWeather` |

De volgorde na het ophalen staat in `load()`: inlezen, de radar in de uren mengen (`blendRain`), de gemeten uren van vandaag erin zetten (`applyMeasured`), de temperatuur laten aansluiten op de meting van nu (`collapseTemp`).

### Wat de app op het toestel bewaart

De web-app bewaart dit in `localStorage`. De native app bewaart hetzelfde, op zijn eigen manier.

| Sleutel | Inhoud |
|---|---|
| `regen.loc` | De gekozen plaats: `name`, `admin`, `lat`, `lon`, en bij Mijn locatie `here` en `named`. |
| `regen.follow` | `1` als de plaats je locatie volgt. |
| `regen.favs` | De favorieten, hoogstens 12. |
| `regen.lastNl` | De laatste plaats met een verwachting, voor wie de grens over gaat. |
| `regen.horizon` | Hoe ver de meerdaagse grafieken vooruit kijken (uren, minstens 6). |
| `regen.kaart.druk` | `1` als de isobaren op de windkaart aan staan. |
| `regen.eigen` | `1` op een toestel dat meedoet aan de proef met het eigen regenmodel. |
| `regen.data.<bron>` | Het laatste goede antwoord per bron, met plaats en tijdstip. |

### Testschakelaars in de web-app

Alleen op `localhost`: `?test=1` (zelftests), `?testregen=1` (verzonnen buien), `?weer=regen` en andere (een weertype voor de levende lucht, zie `SKY_DEMO`), `?theme=dark`, `?api=<adres>` (een andere server). Overal: `?eigen=1` en `?eigen=0` (proef met het eigen model).

## 5. Opzet van de native app

### Mappen

```
native/
  BOUWPLAN.md        dit plan
  STAND.md           waar we zijn
  Regen.xcodeproj    het Xcode-project
  Regen/             de app: schermen, tekenwerk, iconen, Info.plist
  RegenKern/         Swift-pakket met alle rekenregels, zonder schermen
    Sources/RegenKern/
    Tests/RegenKernTests/
      Gouden/        bewaarde antwoorden van de server en de uitkomsten van de web-app
  gouden-maken/      het gereedschap dat de gouden bestanden maakt
  beelden/           schermafbeeldingen per fase, web-app en native naast elkaar
```

### Keuzes in de techniek

- **SwiftUI**, laagste iOS-versie 17.0 (voorstel, zie keuze K1). Alleen iPhone, alleen staand, alleen Nederlands, net als nu.
- **Twee lagen.** `RegenKern` bevat alles wat rekent: inlezen, regels, woorden, schalen. Het pakket gebruikt alleen Foundation, zodat `swift test` op de Mac in een paar seconden draait, zonder simulator. De app-map bevat alles wat tekent en reageert.
- **Geen globale toestand.** De web-app heeft één object `state` waar elke functie in leest. In Swift wordt dat een waarde (`Weer`: de plaats, de bronnen, de tijden van ophalen, de fouten) die aan de functies wordt meegegeven.
- **Eigen tekenwerk voor grafieken, lucht, boom en kaarten**, met `Canvas` van SwiftUI. Niet Swift Charts: de grafieken hebben een eigen uiterlijk (de lucht als achtergrond, zonnetjes, icoontjes, een band) dat daar niet in past.
- **Echte onderdelen van iOS voor de rest:** `.sheet` voor bladen, `.searchable` of een gewoon tekstveld voor zoeken, `.refreshable` voor trekken om te verversen, `List` waar het een lijst is.
- **Kleuren uit de tokens van `app.css`**, als vaste kleuren in de app met een lichte, een donkere en een "glas over de lucht"-waarde. Zelfde namen (`label`, `label2`, `s1`, `warnBg`, …).
- **Bestanden toevoegen zonder Xcode.** Een project uit Xcode 16 of nieuwer neemt elke Swift-file in de map `Regen/` vanzelf mee. De assistent hoeft het projectbestand daarvoor niet te bewerken.

### Proefapp en winkelapp

| | Proef (fase 0 tot 7) | Winkel (vanaf fase 8) |
|---|---|---|
| Naam op het beginscherm | Regen proef | Regen |
| Kenmerk | `nl.regenapp.proef` | `nl.regenapp.app` |
| Versie | 0.x | 2.0 |
| Komt op de iPhone via | Xcode, met de kabel | TestFlight, daarna de App Store |
| Testmenu | ja | nee |

Het **testmenu** zit alleen in de proefapp en vervangt de schakelaars in het adres van de web-app: verzonnen buien, een weertype voor de lucht, licht of donker, het eigen regenmodel aan of uit, een ander serveradres. Het mag nooit in de winkelapp zitten.

### Zelf controleren

- De rekenkern: `swift test --package-path native/RegenKern`.
- De app bouwen: `xcodebuild -project native/Regen.xcodeproj -scheme Regen -destination 'generic/platform=iOS Simulator' CODE_SIGNING_ALLOWED=NO build`.
- Kijken in de simulator: `xcrun simctl list devices available`, de app bouwen voor een simulator met naam, installeren met `xcrun simctl install booted <pad naar Regen.app>`, starten met `xcrun simctl launch booted nl.regenapp.proef`, een beeld maken met `xcrun simctl io booted screenshot native/beelden/<naam>.png`. Een plaats instellen: `xcrun simctl location booted set 52.37,4.90`. Donker: `xcrun simctl ui booted appearance dark`.
- De web-app ernaast: `python3 -m http.server 8765` in de hoofdmap, dan `http://localhost:8765` in Chrome op telefoonformaat.

Maak na elk scherm een beeld van de web-app en van de native app, op dezelfde plaats en binnen dezelfde vijf minuten, en zet ze in `native/beelden/`. Beide apps halen dan dezelfde gegevens op.

## 6. Valkuilen bij het overzetten van JavaScript naar Swift

Deze verschillen geven stille fouten. Maak er één keer hulpfuncties voor en gebruik die overal.

1. **Afronden.** `Math.round(-2.5)` is −2 in JavaScript; `(-2.5).rounded()` is −3 in Swift. Maak `jsRound(x) = floor(x + 0.5)`. Dit raakt elke temperatuur onder nul.
2. **`toFixed` en `toLocaleString`.** JavaScript rondt een getal dat precies halverwege ligt naar boven af (0,25 wordt "0,3"); `String(format:)` en `NumberFormatter` ronden standaard naar het even cijfer (0,25 wordt "0,2"). Zet de afrondwijze uitdrukkelijk en toets het met de gouden bestanden (`fmtMm`, `fmtNum`, `fmtProb`, `fmtVis`).
3. **Tijd.** Een `Date` in JavaScript rekent in de tijdzone van het toestel; `setHours(0, 0, 0, 0)` is middernacht daar. Gebruik in Swift een `Calendar` met een tijdzone die je meegeeft. Let op de dagen van 23 en 25 uur. De tests draaien in `Europe/Amsterdam`.
4. **Tijden van de server** komen in meer dan één schrijfwijze (met en zonder `Z`, altijd UTC). Kijk per inleesfunctie hoe de web-app ze leest.
5. **Ontbrekende waarden.** In de antwoorden staat `null` midden in een rij getallen. Dat wordt `[Double?]`. De web-app test overal op `!= null` en `Number.isFinite`; neem elke test over.
6. **Sorteren.** `sort()` in JavaScript houdt gelijke waarden in hun volgorde. In Swift is dat niet beloofd. Waar de volgorde bij gelijke waarden telt (`sortHits`, de mediaan van icoontjes), sorteer dan ook op de oorspronkelijke plek.
7. **Hele getallen met overloop.** De toevalsgetallen van de lucht (`fxRand`) gebruiken `Math.imul`, `>>>` en `| 0`. Gebruik `UInt32` met `&+` en `&*`.
8. **Tekst vergelijken.** `fold` haalt accenten weg met `normalize('NFD')` en verwijdert U+0300 tot U+036F. Doe precies dat, niet een algemene "negeer accenten".
9. **Binaire kaartvelden** zijn little endian (`int8`, `int16`, de lengte van de kop als `uint32`). Lees ze byte voor byte in, niet via een struct.
10. **Kleuren tussen twee waarden** worden in de web-app op twee manieren gemengd: gewoon in RGB (`mix`, ook in `tempColor` tussen de vaste punten van `TEMP_STOPS`) en in OKLab (de windkleuren in `kaarten.js`, `rgbAtBft`). De kaarten rekenen hun kleuren vooraf uit in een tabel (`lutOf` voor regen). Neem per plek dezelfde manier. Let op: `BFT_COLORS` bestaat twee keer met andere kleuren, één in `app.js` (de windmarkeringen) en één in `kaarten.js` (de windkaart).

## 7. Gouden bestanden: dezelfde uitkomst als de web-app

Om te bewijzen dat de Swift-code hetzelfde uitrekent als `app.js`, leggen we de uitkomsten van de web-app vast en vergelijken de Swift-uitkomsten daarmee.

**Invoer.** Bewaarde antwoorden van de echte server: voor een paar plaatsen (bijvoorbeeld Amsterdam, Maastricht, Vlieland en een plaats net over de grens die `404` geeft) en een paar momenten (een droge dag, een natte dag, als het lukt een dag met mist of sneeuw). Per plaats en moment de vier JSON-antwoorden; de vier binaire kaartvelden één keer. Maak van een droge dag een natte met `testRain(json, now, ensemble, true)` uit de web-app. Houd de map onder de 10 MB.

**Uitkomsten maken.** De web-app geeft zijn interne functies alleen door aan `tests.js` (zie `runTests` in `app.js`). Daar maken we gebruik van, zonder de web-app te veranderen:

1. Kopieer `index.html`, `app.js`, `app.css`, `kaarten.js`, `kaart.js` en `kaarten.css` naar een tijdelijke map.
2. Zet daar een eigen bestand neer dat `tests.js` heet en `window.RegenTests = function (R) { … }` vult. Dat is de maker van de gouden bestanden. `R` bevat alle functies uit de lijst in `runTests`.
3. Start een webserver op `127.0.0.1` in die map en open `index.html?test=1` in Chrome zonder venster, zoals `.github/scripts/zelftest.sh` dat doet (op de Mac: `CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"`, `TZ=Europe/Amsterdam`).
4. De maker leest de bewaarde antwoorden, rekent, en levert de uitkomsten af als JSON (in de pagina, of met een `POST` naar het eigen webservertje dat ze wegschrijft).

Drie dingen om op te letten:

- De web-app haalt bij het opstarten zelf ook gegevens op en schrijft dan over `state` heen. Lees daarom eerst alle invoer in, en zet per geval de toestand en reken in één stap zonder `await` ertussen.
- Sommige functies vragen zelf de tijd op met `new Date()`. Vervang in de maker `Date` door een versie met een vaste tijd, vóór het rekenen.
- Volg voor de toestand dezelfde volgorde als `load()`: inlezen, `blendRain`, `applyMeasured`, `collapseTemp`.

**Wat vastleggen.** Per plaats en moment, met de vaste tijd erbij:

- wat de inleesfuncties opleveren (`parsePoint`, `parseForecast` via `withDays`, `parseEnsemble`, `parseEcmwf`), met tijden als ISO-tekst;
- de uren na het samenvoegen (soort weer per uur via `hourKind`, regen, temperatuur, band);
- de dagen (`weekDays`: icoon, minimum, maximum, kans, zekerheid);
- de zinnen (`nextRain`, `rainWords`, `weatherLine`, `nowKind`, `nowSummary`, `dryFor`, `whenWords`, `fogWhen`, `warnWhen`, `staleText`);
- zon en lucht (`solarEvents`, `sunAltitude`, `clearSky`, `skyColor`, `skyScene`);
- schalen en lijnen (`niceScale`, `snugScale`, `weekTempScale`, `tickStepHours`, `monotonePath`, `catmullRomPath`);
- opmaak (`fmtMm`, `fmtNum`, `fmtProb`, `fmtVis`, `fmtTime`, `fmtDayTime`) voor een rij getallen met lastige gevallen: negatief, precies halverwege, nul, ontbrekend;
- wind (`beaufort`, `beaufortAt`, `compass`, `tempColor`);
- voor de kaarten (`R.Kaarten`): wat `Wind.parseField`, `Regen.parseRadar` en `Regen.parseModel` van de binaire velden maken (afmetingen, tijden en een controlesom van de getallen), en kleuren en woorden voor een rij waarden.

Geeft een functie een stuk scherm terug in plaats van een waarde, leg dan de tekst ervan vast (`textContent`).

**Vergelijken.** De Swift-tests lezen dezelfde invoer, rekenen met dezelfde vaste tijd in `Europe/Amsterdam` en vergelijken: woorden en soorten precies, getallen tot op 0,000001.

## 8. De fasen

Grootte is een grove maat: klein is een paar sessies, groot is veel sessies. Ima's tijd zit vooral in het kijken aan het eind van elke fase.

### Fase 0 — De Mac en het project klaarzetten (klein)

**Wat Ima zelf doet**

1. macOS bijwerken en Xcode installeren uit de App Store (de nieuwste). Xcode één keer openen en de iOS-onderdelen laten installeren.
2. In Xcode, Settings → Accounts: inloggen met het Apple-account van het ontwikkelaarsprogramma.
3. De iPhone met de kabel aansluiten, "Vertrouw" kiezen, en op de iPhone de ontwikkelaarsmodus aanzetten (Instellingen → Privacy en beveiliging → Ontwikkelaarsmodus).
4. De repo ophalen: `git clone https://github.com/ImaMeijer/regen.git`, en inloggen bij GitHub zodat pushen werkt.
5. Chrome installeren (voor de gouden bestanden).
6. De assistent openen in de map van de repo.

**Wat de assistent doet**

1. Nagaan wat er staat: `xcodebuild -version`, `swift --version`, `python3 --version`, `git status`.
2. De web-app lokaal draaien en de zelftests laten slagen (`bash .github/scripts/zelftest.sh` met `CHROME` gezet). Dit bewijst dat de Mac de maatstaf kan draaien.
3. Ima het Xcode-project laten aanmaken, stap voor stap voorgezegd: File → New → Project → iOS → App; naam `Regen`; haar team; Organization Identifier `nl.regenapp`; SwiftUI; Swift; tests met Swift Testing; geen opslag; bewaren in `native/`, zonder nieuwe git-repo. Daarna instellen: kenmerk `nl.regenapp.proef`, naam op het beginscherm "Regen proef", alleen iPhone, alleen staand, iOS 17.0, taal Nederlands.
4. Uit de huidige app overnemen (`ios/App/App/`): de tekst bij de locatievraag (`NSLocationWhenInUseUsageDescription`, letterlijk), `ITSAppUsesNonExemptEncryption` op nee, het icoon (met een merkje "proef" erop, zodat de twee apps uit elkaar te houden zijn) en een effen blauw opstartscherm (`#1f5fb4`).
5. Het pakket `native/RegenKern` maken (`swift package init --type library`) en Ima het laten toevoegen aan het project (File → Add Package Dependencies → Add Local).
6. De Team ID buiten de repo houden: in `native/Lokaal.xcconfig`, dat in `.gitignore` staat, met in de repo een voorbeeldbestand zonder de waarde. Lukt dat niet zonder gedoe, leg het dan aan Ima voor; de Team ID is geen wachtwoord.
7. `native/.gitignore`: `xcuserdata/`, `.build/`, `DerivedData/`, `Lokaal.xcconfig`.
8. Een workflow `.github/workflows/native.yml`: bij een push die `native/**` raakt, op `macos-latest`, `swift test` voor het pakket en de app bouwen voor de simulator zonder ondertekenen.
9. De ene wijziging buiten de eigen map: in `.github/workflows/publiceren.yml` onder `push:` de regel `paths-ignore: ['native/**', '.github/workflows/native.yml']` toevoegen. Zonder die regel zet elke commit aan de native app de website opnieuw live en halen alle telefoons de web-app opnieuw op.
10. `native/STAND.md` aanmaken.

**Klaar als**

- "Regen proef" staat op Ima's iPhone naast de app uit de App Store en toont een leeg scherm met de tekst "Regen proef" en het versienummer.
- `swift test` slaagt (met één proeftest) op de Mac en in de workflow.
- Een push met alleen bestanden in `native/` start de workflow "Zelftests en publiceren" niet meer.

### Fase 1 — De rekenkern (groot)

**Doel.** Alles wat de app uitrekent, in Swift, bewezen gelijk aan de web-app. Nog geen schermen.

**Bouwen**

1. De maker van de gouden bestanden (hoofdstuk 7) en de eerste invoer.
2. Hulpfuncties uit hoofdstuk 6: afronden, opmaak van getallen en tijden in het Nederlands, rekenen met dagen in een tijdzone.
3. De rekenregels uit hoofdstuk 1 van `app.js`: bewolking (`deriveCloudTotal`, `smoothAt`, `medianAt`), wind (`beaufort`, `beaufortAt`, `compass`), zon (`sunAltitude`, `solarEvents`, `sunPhase`, `clearSky`, `skyFromSun`), het weerbeeld van een uur (`forecastKind`, `snowShare`, `isPrecip`, met `THIN_SUN`, `FOG_VIS`, `DENSE_FOG`), kleuren en lijnen (`skyColor`, `tempColor`, `monotonePath`, `catmullRomPath`, `niceScale`).
4. Ophalen en inlezen uit hoofdstuk 3: de adressen (`pointUrl`, `forecastUrl`, `ensembleUrl`, `ecmwfUrl`), `fetchOk` met de tijdgrens, `parsePoint`, `parseObs`, `parsePast`, `parseForecast`, `parseEnsemble`, `parseEcmwf`, de kans (`probAt`, `fmtProb`, `ensDayChance`).
5. Samenvoegen: `blendRain`, `applyMeasured`, `collapseTemp` (met `placeIn`, `ensTempsAt`, `collapsedAt`), `withDays`, `buildDays`, `freshOnly`.
6. Dagen en icoontjes uit hoofdstuk 4: `hourKind`, `dayKind`, `dayKindOf`, `blockKind`, `medianKind`, `middleKind`, `weekDays`, `certainty`, `weekTempScale`, `snugScale`, mist (`fogParts`, `fogWords`, `fogWhen`, `fogAhead`), sneeuw (`hourIsSnow`).
7. De zinnen: `nextRain`, `rainWords`, `dryFor`, `whenWords`, `weatherLine`, `nowKind`, `radarNow`, `nowSummary`, `kindWord`, `warnWhen`, `staleSince`, `staleText`.
8. Metingen: `haversineKm`, `obsVis`, `obsSky`, `descKind`, met `OBS_MAX_KM`, `OBS_VIS_KM`, `OBS_SKY_KM`, `OBS_MAX_AGE`.
9. Plaatsen: `placesFromPdok`, `placeFromPdok`, `searchText`, `fold`, `sortHits`, `samePlace`, `hereStep`.
10. Opslag en verversen: bewaren en teruglezen per bron met `MAX_AGE` (`storeSave`, `storeLoad`), de volgorde van `load()` als één functie die een `Weer` teruggeeft, `retryDelay`.
11. De zelftests overzetten. Loop `tests.js` van boven naar beneden door. Een test van een rekenfunctie krijgt een Swift-test met dezelfde Nederlandse naam. Een test van een scherm of een gebaar komt in `STAND.md` op de lijst "later, bij het scherm". Een test van iets dat alleen in een browser bestaat (geschiedenis, service worker, `?api=`) komt op de lijst "vervalt", met de reden.
12. Eén kaal scherm in de proefapp: voor de gekozen plaats als gewone tekst de temperatuur van nu, het woord voor het weer, de regenzin en de zeven dagen met icoonnaam, minimum, maximum en kans. Met een knop om te verversen en een veld voor een andere plaats.

**Klaar als**

- De gouden vergelijking slaagt voor alle invoer.
- Elke test uit `tests.js` staat op één van de drie lijsten.
- De workflow is groen.

**Ima kijkt**

- Open de proefapp en de app uit de App Store op dezelfde plaats. Kloppen temperatuur, weerwoord, regenzin en de dagen? Doe dit voor drie plaatsen, waarvan één waar het regent of gaat regenen.

### Fase 2 — Overzicht en Plaatsen (groot)

**Doel.** Het beginscherm zoals het is, met een stilstaande lucht erachter, en het blad Plaatsen.

**Bouwen**

1. De kleuren en maten uit `app.css` als vaste waarden: licht, donker en glas over de lucht; de lettergroottes (`--t-*`), de hoeken (`--r-*`), de tussenruimtes (`--sp-*`).
2. De lucht als kleur, zonder beweging: `skyScene`, `skyColors` en `skyNow`. De kaarten op het scherm zijn glas daarover.
3. De icoontjes: `weatherIcon` (zon, maan, wolk, dunne bewolking, regen, sneeuw via `snowFlakes`, mist), `sunGlyph` voor op en onder. Teken ze als vormen in Swift, vanuit dezelfde paden.
4. Overzicht, van boven naar beneden zoals `renderWeek`: de kop met de plaats als knop, de provincie en "bijgewerkt"; het weer van nu (`nowCard`); waarschuwingen (`warnBlock`); de regenregel met mini-radar (`rainRow`); de uurstrook met de cellen voor zon op en onder (`hourStrip`, `sunCell`); de dagen met de balk van minimum tot maximum op één schaal. In de kaart van nu staat een boompje in zijn windveld: dat is de ingang naar Wind. Teken het in deze fase stilstaand, met de juiste stand voor de wind van nu; de beweging komt in fase 4.
5. De toestanden: laden (grijze vlakken), geen gegevens (`errorState`), buiten Nederland met het aanbod van de laatste plaats (`outsideState`, `lastNl`), verouderd (`staleNote`).
6. Verversen volgens de tabel in hoofdstuk 4, met de levenscyclus van iOS: actief worden, naar de achtergrond gaan, verbinding terug (`NWPathMonitor`). Trekken om te verversen.
7. Het blad Plaatsen: zoeken terwijl je typt (`searchPlaces`, `showHits`), "Mijn locatie" bovenaan (`hereRow`), favorieten met ster (`favToggle`, hoogstens 12) en het weer van nu per rij (`placeWeather`, `nowSummary`).
8. Mijn locatie met CoreLocation: alleen toestemming "bij gebruik", de regels van `locate` en `hereStep`, de naam via PDOK, de meldingen bij geen toestemming (de tekst voor de app, niet die voor de browser). Houd rekening met "Exacte locatie" uit.
9. Tikken opent voorlopig een leeg blad met de juiste titel: Regen, Per uur, een dag, Wind, Info.
10. **Vroege proef van de twee zwaarste onderdelen.** Vóór het eind van deze fase: een wegwerpscherm met (a) regen en wolken uit de levende lucht en (b) de stromende sporen van de windkaart op een kleurvlak, allebei met `Canvas`. Meet op Ima's iPhone of het vloeiend loopt. Zo niet, dan beslissen we nu over een andere tekentechniek (Metal of SpriteKit) en niet pas in fase 5 en 6.

**Klaar als**

- Overzicht en Plaatsen tonen in licht en donker hetzelfde als de web-app, op dezelfde plaats en hetzelfde moment (beelden in `native/beelden/`).
- De tests van deze schermen uit de lijst "later" zijn overgezet of hebben een reden waarom niet.

**Ima kijkt**

- Overzicht naast de winkelapp: zelfde cijfers, zinnen en icoontjes?
- Een plaats zoeken, een ster zetten en weghalen, Mijn locatie aan en uit.
- De app een kwartier laten liggen en terugkomen: ververst hij?
- Vliegtuigmodus aan: zegt hij eerlijk dat de gegevens oud zijn?
- Voelt het scherm als een iPhone-app (rollen, tikken, het blad)?

### Fase 3 — Grafieken: Regen, Per uur en de dagen (groot)

**Doel.** De grafiekmotor en de drie soorten pagina's die hem gebruiken.

**Bouwen**

1. De grafiekmotor. De web-app heeft één functie, `drawChart(host, spec)`, die uit een beschrijving een grafiek tekent. Lees eerst wat een `spec` allemaal kan (staven, lijnen, een band, de lucht als achtergrond, zonnetjes, een rij icoontjes, de streep bij nu, labels op de as) en bouw in Swift één grafiekonderdeel met dezelfde beschrijving. Hulpfuncties: `tickStepHours`, `iconSlots`, `windMark`, `windMarkStep`, `chartSkyPalette`, `cloudGrey`, `fromNow`, `bandFromNow`, `interpAt`.
2. Uitlezen met de vinger: wie over een grafiek schuift, ziet de waarde van dat uur in de tegel bovenaan (`heroFor`, `heroLive`, `heroRest`, `readoutFromTip`, `tipRow`). Zonder vinger toont de tegel weer het nu.
3. Voor VoiceOver heeft elke grafiek in de web-app een tabel met dezelfde waarden (`dataTable`). Geef elke grafiek in Swift een beschrijving en de waarden per uur.
4. Regen (`renderRain`): Eerstvolgende neerslag, Komende 2 uur per 5 minuten (met de regel over het eigen model, `trialNote` en `barFrom`, als dat aan staat), de uren daarna met de kanslijn, en de legenda.
5. Per uur (`renderOverview`): de tegel met de meting van nu, de gekleurde temperatuurlijn met icoontjes, de band vanaf nu, wind en regen.
6. Een dag (`renderDayPage`): voor een dag uit HARMONIE de pagina van Per uur voor die dag; voor een dag uit het ECMWF-ensemble `renderEnsDay` (de mediaan met de band van 8 van de 10 berekeningen). De regel met zon op, zon onder en schemer (`renderSunline`). Eén temperatuuras voor alle dagen van de week (`weekTempScale`).
7. Van dag naar dag vegen (versie 68, zie `daySwipe` en `dayBeside`): naar links de volgende dag, naar rechts de vorige, aan de randen veert de pagina terug. Een grafiek houdt de vinger vast om een uur te kiezen; alleen een snelle veeg erover gaat naar een andere dag.
8. Knijpen op de meerdaagse grafieken verandert hoe ver ze vooruit kijken (`setHorizon`, `maxHorizonHours`, bewaard als `regen.horizon`).
9. De bladen zelf: openen van onder, dichttrekken naar beneden, Overzicht iets kleiner en donkerder erachter. Kijk in de web-app wat er gebeurt als je vanaf een blad een tweede pagina opent (de kaart, Info) en doe hetzelfde.

**Klaar als**

- De drie pagina's tonen hetzelfde als de web-app, in licht en donker, voor een droge en een natte plaats.
- Uitlezen, vegen tussen dagen en knijpen werken zoals in de web-app.

**Ima kijkt**

- Regen naast de winkelapp: zelfde staven, zelfde zin, zelfde kans?
- Met je vinger over de temperatuurlijn: klopt de tegel bovenaan?
- Van vandaag naar zaterdag vegen en terug.
- Knijpen op Per uur.
- Het blad dichttrekken: voelt dat goed?

### Fase 4 — Wind (middel)

**Bouwen**

1. De boom (`makeTree`, `windTree`, `setTree`, `treeView`) met zijn beweging per windkracht. In de web-app is de boom SVG met beweging uit `app.css` (`crown-sway`, `branch-sway`, `leaf-flutter`, `leaf-fly`, `wind-streak`, `drop-splash`); de maten per windkracht staan in `TREE` en `WIND_FIELD`.
2. Het windveld om de boom (`makeWindField`, `setWindField`) en de richting op het scherm (`windVector`, `windScreen`).
3. De windstrook met de boompjes en de windmarkeringen (`windStrip`, `treeScene`, `windMark`), in de kleuren van de schaal (`BFT_COLORS`).
4. De pagina Wind (`renderWind`) en de teksten van Beaufort (`BEAUFORT`).
5. Respecteer "Verminder beweging" van iOS: dan staat alles stil, zoals de web-app doet bij `prefers-reduced-motion`.

**Klaar als** de pagina bij windkracht 0, 3, 6 en 9 (via het testmenu) hetzelfde beeld geeft als de web-app.

**Ima kijkt:** beweegt de boom zoals je hem kent, en klopt de richting met de winkelapp?

### Fase 5 — De levende lucht (middel tot groot)

**Bouwen**

1. Wat de lucht moet tonen staat in `skyScene`. Het tekenen in `skyBuild`, `skyStep` en `skyDraw`: sterren, de zon met gloed, wolken die met de wind meedrijven (`cloudSprite`), regen in drie dieptes die op de bovenrand van de kaarten spat en als druppels op het glas blijft hangen (`fxDrop`, `skyRects`, `fxHit`), sneeuw die blijft liggen (`fxFlake`), bliksem (`fxBolt`), mist (`fogSprite`).
2. De toevalsgetallen (`fxRand`) precies overnemen, zodat een beeld na te maken is.
3. De lucht loopt alleen als hij te zien is en de app op de voorgrond staat; onder een kaart niet; bij "Verminder beweging" één stilstaand beeld. Hoe ver hij gedimd is achter een pagina staat in `SKY_DIM`.
4. In het testmenu de weertypes van `SKY_DEMO`.
5. Meet het stroomverbruik en de vloeiendheid op de iPhone (Xcode, Debug Navigator). De lucht mag de telefoon niet warm maken.

**Klaar als** elk weertype uit het testmenu hetzelfde beeld geeft als `?weer=…` in de web-app en het beeld vloeiend loopt op Ima's iPhone.

**Ima kijkt:** regen, sneeuw, nacht en onweer uit het testmenu. Spat de regen op de kaarten? Blijft de telefoon koel na vijf minuten?

### Fase 6 — De kaarten (groot)

**Bouwen**

1. De ondergrond. `kaart.js` bevat lijnen als eerste punt plus verschillen, in stappen van `q` graden, in zes groepen (`rand`, `landsgrens`, `buitenland`, `provincie`, `kust`, `grens`), en 25 plaatsen met naam en positie (`plaatsen`). Kijk per kaart welke groepen hij tekent en hoe. Zet het om naar een gegevensbestand in de app (of lees het JSON-deel in) en teken het met dezelfde vlakke projectie (kilometers vanaf de noordwesthoek, met de breedtecorrectie van het midden van de kaart).
2. Bewegen over de kaart, gelijk voor beide kaarten: slepen met uitloop, knijpen, dubbeltik, de rekband aan de rand, de knop "Heel Nederland tonen" en de knop terug naar de eigen plek, tikken zet de stip.
3. De windkaart (`Wind.create`): het kleurvlak per windkracht (`rgbAtBft`, `colorOf`, gemengd in OKLab), mengen tussen twee uren (`blend`: de snelheid recht, de richting uit de gemengde vector), de stromende sporen, de isobaren aan en uit (bewaard als `regen.kaart.druk`; de druk altijd van dezelfde run als de wind, zie `pressureOf`), de tijdbalk met afspelen, de legenda, en onder de kaart de wind op de gekozen plek (`placeWindAt`).
4. De regenkaart (`Regen.create`): de gemeten radar van de laatste 2 uur, de radarverwachting en daarna HARMONIE op één tijdbalk (`parseRadar`, `parseModel`, `softFrame`), één kleurschaal (`lutOf`), het verschuiven van buien tussen twee beelden met `motion` uit de kop, het rondspelen van de radar tot iemand de tijdbalk pakt, de woorden voor de sterkte (`rainWords`, `fmtRate`).
5. Ophalen en bewaren zoals in `windPage` en `rainPage`: hoogstens elke 5 minuten een nieuw veld (`FRESH`), met `ETag`.
6. De tijdbalk bedienbaar met VoiceOver (in de web-app een `slider`).

**Klaar als** beide kaarten op hetzelfde tijdstip hetzelfde beeld geven als de web-app en vloeiend bewegen op Ima's iPhone.

**Ima kijkt:** slepen en knijpen, afspelen, de stip verzetten, isobaren aan en uit. Voelt de kaart beter dan in de winkelapp?

### Fase 7 — Info, toegankelijkheid en afwerking (middel)

**Bouwen**

1. Info (`renderInfo`): alle teksten letterlijk, als vragen die openklappen; "Wat er niet lukte" met de technische reden; de brontabel; de uitleg over het eigen model als dat aan staat; het versienummer; de links naar de privacyverklaring en naar hulp (`SITE` plus `/privacy` en `/support`), die in Safari openen.
2. Teksten die in de web-app over de browser gaan, hebben al een variant voor de app (`NATIVE`). Gebruik die.
3. Toegankelijkheid, nu het met echte iOS-onderdelen kan: VoiceOver leest elk scherm zinnig voor (titels, knoppen met een naam, grafieken met waarden), tekst groeit mee met "Grotere tekst", tikdoelen zijn minstens 44 punten, het contrast van de lichtere tekst op het glas is minstens 4,5.
4. Het bestand `PrivacyInfo.xcprivacy` met wat de app gebruikt (onder meer de reden voor `UserDefaults`).
5. Alle overgebleven tests van de lijst "later".
6. Een ronde op een echt toestel: zonder verbinding, met oude gegevens, over de grens, locatie geweigerd, "Exacte locatie" uit, licht en donker, kleinste en grootste iPhone in de simulator.

**Klaar als** er geen scherm of functie van de web-app meer ontbreekt. Loop daarvoor de tabel "Schermen" en de twee tabellen in hoofdstuk 4 regel voor regel na en schrijf het resultaat in `STAND.md`.

**Ima kijkt:** een week lang de proefapp als eerste app gebruiken, met de winkelapp ernaast als controle. Alles wat opvalt gaat in `STAND.md`.

### Fase 8 — De overstap naar de App Store (middel)

Pas beginnen na Ima's ja op fase 7.

**Bouwen**

1. Een tweede bouwvariant "Winkel": kenmerk `nl.regenapp.app`, naam "Regen", versie 2.0, het gewone icoon, zonder testmenu. De proefvariant blijft bestaan voor latere proeven.
2. **Gegevens meenemen van de oude app.** De huidige app bewaart plaats en favorieten in de `localStorage` van zijn webvenster, onder het adres `capacitor://localhost`. Die opslag blijft op het toestel staan als de nieuwe app er als update overheen komt. Lees hem bij de eerste start één keer uit: een onzichtbaar `WKWebView` met een eigen afhandeling voor het schema `capacitor`, dat een lege pagina op `capacitor://localhost/` laadt en de sleutels `regen.loc`, `regen.follow`, `regen.favs`, `regen.lastNl`, `regen.horizon`, `regen.kaart.druk` en `regen.eigen` teruggeeft. Zet ze in de opslag van de nieuwe app en onthoud dat het gedaan is. Duurt het langer dan twee seconden of mislukt het, start dan als nieuwe gebruiker; de app mag hier nooit op blijven hangen. Wis de oude opslag niet: dan werkt teruggaan naar de oude app ook nog.
3. Dit uitproberen op Ima's iPhone: de app uit de App Store met een gekozen plaats, favorieten en Mijn locatie aan; dan de Winkel-variant er vanuit Xcode overheen zetten (zelfde kenmerk, zelfde team); plaats en favorieten moeten er nog zijn. Weigert Xcode over de winkelapp heen te installeren, dan is de eerste TestFlight-build de proef: die komt altijd als update over de winkelapp. Ook proberen: een iPhone of simulator zonder oude app.
4. Nalopen of de privacyverklaring (`website/privacy/`) en de hulppagina nog kloppen voor de nieuwe app. Verandert er iets, dan past Ima die aan in de web-repo (dat valt buiten `native/`; leg het voor).
5. TestFlight vanuit de workflow, naar het voorbeeld van `ios.yml`. De vier secrets bestaan al (`APPLE_TEAM_ID`, `APPSTORE_KEY_ID`, `APPSTORE_ISSUER_ID`, `APPSTORE_KEY_P8`). Neem als buildnummer het runnummer plus 1000, zodat het altijd hoger is dan de builds van de oude app. Alleen met de hand te starten.
6. Ima gebruikt de TestFlight-build een paar dagen als haar gewone app. Vanaf nu vervangt hij de winkelapp op haar iPhone.
7. Voor de App Store: nieuwe schermafbeeldingen als het beeld is veranderd, de tekst "Wat is er nieuw", gefaseerde uitrol aan (voorstel, keuze K5). **Ima stuurt zelf in.**

**Terugvaloptie.** Blijkt 2.0 na uitbrengen een ernstige fout te hebben, dan kan de oude Capacitor-app uit `ios/` als 2.0.1 worden ingestuurd. Omdat de oude opslag niet is gewist, hebben mensen dan hun plaats en favorieten nog. Haal `ios/` daarom pas weg als 2.0 een tijd goed draait, op Ima's besluit.

**Klaar als** 2.0 is goedgekeurd en de gefaseerde uitrol loopt zonder meldingen van verloren favorieten of crashes (Xcode → Organizer, en App Store Connect).

## 9. Na 2.0 (kort, geen onderdeel van dit plan)

- **Widget:** regen in de komende 2 uur, met het tijdstip van de gegevens erbij. De rekenkern is al een los pakket en kan in de widget worden gebruikt. De gekozen plaats moet dan in een gedeelde opslag staan (App Group).
- **Meldingen** ("over 20 minuten regen"): vraagt werk op de server en een aanpassing van de privacyverklaring. Niet verder vooruit melden dan ongeveer 45 minuten.

Beide vragen een eigen plan en Ima's keuze.

## 10. Keuzes die van Ima zijn

Staat er in `STAND.md` geen besluit, dan geldt het voorstel.

| | Keuze | Voorstel | Gevolg |
|---|---|---|---|
| K1 | Laagste iOS-versie | 17.0 (nu 16.0) | Scheelt werk en geeft betere onderdelen. iPhone 8, 8 Plus en X kunnen niet naar iOS 17: zij houden versie 1.1.x en krijgen geen updates meer. |
| K2 | Naam en kenmerk van de proefapp | "Regen proef", `nl.regenapp.proef` | Staat naast de winkelapp. |
| K3 | Widget vóór of na 2.0 | Na | 2.0 komt eerder; de widget krijgt een eigen plan. |
| K4 | Anderen laten meetesten vóór fase 8 | Nee | Anders is er een tweede, niet-openbare app in App Store Connect nodig voor TestFlight. |
| K5 | Gefaseerde uitrol van 2.0 | Ja | Apple verspreidt de update over 7 dagen; pauzeren kan. |
| K6 | Trillen bij het kiezen van een uur in een grafiek | Klein en terughoudend, Ima beslist op de iPhone in fase 3 | Bestaat niet in de web-app; de enige toevoeging in dit plan. |
| K7 | De Team ID in de repo | Nee | Zie fase 0, stap 6. |

## 11. Risico's

| Risico | Wat we eraan doen |
|---|---|
| De twee apps gaan verschillend rekenen. | De gouden bestanden (hoofdstuk 7), opnieuw gemaakt bij elke nieuwe versie van de web-app. |
| De assistent bedenkt een eigen regel of tekst. | Werkafspraak 1; vragen gaan naar `STAND.md`. |
| De lucht of de kaarten lopen niet vloeiend. | De vroege proef in fase 2, stap 10. |
| Favorieten gaan verloren bij de overstap. | Fase 8, stap 2 en 3, getest op Ima's iPhone vóór TestFlight. |
| Werk op twee computers botst. | Eigen map, `git pull --rebase` aan het begin, push aan het eind. |
| Een nieuw gesprek weet niet waar we waren. | `STAND.md`, bijgewerkt na elke stap. |
| De web-app verandert onder de herbouw. | "Bijhouden wat er in de web-app verandert" in hoofdstuk 3. |
| Apple keurt 2.0 af. | Het is een update van een goedgekeurde app met dezelfde functies; de terugvaloptie in fase 8. |
