# Regen · prototype

Smartphone-prototype van een buienapp op basis van fijnmazige weermodellen. Geen build-stap:

- `index.html` – schermopbouw, locatiepaneel
- `app.css` – ontwerp (licht en donker, telefoonkader op desktop)
- `app.js` – datalaag, grafiekmotor, pagina's
- `kaarten.js`, `kaart.js`, `kaarten.css` – de windkaart en de regenkaart, met de ondergrond; pas opgehaald als iemand een kaart opent
- `tests.js` – zelftests, alleen geladen met `?test=1`
- `sw.js`, `manifest.json`, `icon.svg` – app-schil voor het beginscherm
- `.github/` – zelftests en publiceren via GitHub Actions
- `backend/` – eigen server: radar, metingen en waarschuwingen van het KNMI, en de modellen (HARMONIE, het HARMONIE-ensemble en het ECMWF-ensemble); zie `backend/README.md`

## Starten

Open `index.html` via een lokale webserver (bijvoorbeeld `..\buienalarm\serve.ps1 -Root .. -Port 8765` en dan `http://localhost:8765/regenapp/`). Rechtstreeks openen als bestand werkt in Chrome ook, omdat beide API's externe aanroepen toestaan.

Zelftests: `index.html?test=1` laadt `tests.js` en toont een paneel met alle zelftests (92 bij versie 40). GitHub Actions draait ze bij elke push in headless Chrome, zonder netwerk naar buiten (`.github/scripts/zelftest.sh`). Donker thema forceren: `?theme=dark`.

## Publiceren

Push naar `main`. GitHub Actions (`.github/workflows/publiceren.yml`) draait eerst de zelftests; pas als die allemaal slagen, gaat de site naar GitHub Pages. De cachenaam in `sw.js` krijgt daarbij de commitcode erbij (`regen-v40-abc1234`), zodat telefoons de nieuwe versie altijd ophalen. Het versienummer in `CACHE` ophogen blijft de manier om een versie een nummer te geven: de eerste keer dat een nieuw nummer live gaat, krijgt die commit de tag `vNN`. Op andere branches draaien alleen de tests.

## Databronnen

| Laag | Bron | Resolutie | Horizon |
|---|---|---|---|
| Nowcast neerslag | KNMI `radar_forecast` via de eigen server (sinds v42; daarvoor Buienradar raintext) | 1 km, 5 min | 2 uur |
| Vandaag tot nu (v43) | KNMI-stations en gemeten radar (`nl_rdr_data_rtcor_5m`), bewaard op de eigen server | 1 km, per uur | 26 uur terug |
| Verwachting en temperatuur | KNMI UWC-West HARMONIE-AROME Cy43, NL-domein (`harmonie_arome_cy43_p1`) | 2 km, per uur | ±58 uur |
| Kans en band | KNMI HARMONIE-ensemble (`harmonie_arome_cy43_p2a`), de 6 nieuwste uurbestanden: 30 leden | 2 km, per uur | ±55 uur (alle 30), ±58 uur (minstens 15) |
| Dag 3 tot 7 | ECMWF-ensemble (open data, runs van 00 en 12 UTC), 50 leden | 0,25° (±25 km), per uur | 7,5 dag |

Alles komt sinds versie 53 van de eigen server (`api.regenapp.nl`), die de bestanden zelf bij het KNMI en ECMWF ophaalt en per plek omrekent; bron KNMI en ECMWF, beide CC BY 4.0. Tot en met versie 52 kwamen de modellen via Open-Meteo, met de temperatuur uit DWD ICON-D2 en de kans uit ICON-D2-EPS.

## Wetenschappelijke keuzes

- **Neerslag per uur is een som over het voorafgaande uur.** Open-Meteo labelt de waarde op het eind van het uur; de app verschuift de staaf naar het begin, zodat "14:00" betekent 14:00–15:00. De eerste staaf is het lopende uur.
- **Radarwaarden zijn intensiteiten** (mm/u op dat moment). De som over 2 uur is Σ intensiteit / 12.
- **Raintext-formule:** mm/u = 10^((waarde − 109) / 32); 0 betekent droog.
- **Geen kansen.** Alle drie de modellen zijn deterministisch. Een kans vereist een ensemble.
- **Toepasbaarheid per locatie:** een model telt mee als het vanaf nu minstens 12 uur met waarden levert. Buiten zijn domein geeft Open-Meteo `null`.
- **Totale bewolking ontbreekt soms.** Dan wordt ze afgeleid uit laag/midden/hoog met random overlap: 1 − (1−L)(1−M)(1−H), en zo gemarkeerd.
- **Windrichting** is meteorologisch (waar de wind vandaan komt); de pijlen in de grafiek wijzen waar de wind heen waait. Beaufort volgt uit de uursnelheid in km/u.
- **Tijdzone:** Buienradar levert Nederlandse tijd zonder zone-aanduiding; de browser wordt in Nederlandse tijd verondersteld.

## Ontwerp

Apple-achtige opbouw: grote titel, kaarten, segmented control, onderste tabbar met blur, locatie als bottom sheet. Grafieken volgen vaste regels: één y-as, dunne staven met 2 px tussenruimte en ronde top, legenda zodra er twee reeksen zijn, één direct label op de piek, tekst nooit in de reekskleur. Modelkleuren zijn vast: HARMONIE blauw, ICON-D2 oranje, AROME groen (kleurenblind-veilig gevalideerde set).

## Zon en schemer

De achtergrond van elke grafiek volgt de zonshoogte, lokaal berekend met het NOAA-algoritme (Meeus) voor de gekozen locatie; er is geen extra API nodig. Kleurverloop per zonshoogte: dag boven +8°, gouden uur rond de horizon, dan burgerlijke (tot −6°), nautische (tot −12°) en astronomische schemer (tot −18°), daarna nacht. Zonsopkomst en -ondergang (−0,833°, met refractie) staan als zonnetjes boven de grafiek; de regel onder de titel geeft op, onder en de burgerlijke schemer van vandaag. De tooltip noemt de fase en de zonshoogte.

Controle: de berekende tijden voor Amsterdam, Groningen en Maastricht liggen binnen 3 minuten van de Open-Meteo-waarden voor 31 oktober 2026 (zelftest). De tests bewaken ook dat de burgerlijke schemer in juni langer is dan in oktober (op 52° NB is de schemer het langst rond midzomer en het kortst rond de equinoxen) en dat de daglengte juni > oktober > december is.

## Verificatie (map `verificatie/`)

`fetch.sh` haalt uitgegeven verwachtingen uit het Open-Meteo-archief (HARMONIE NL, ICON-D2, AROME HD) en KNMI-uurwaarnemingen (RH, DR, T, FH) voor negen stations; `index.html` + `verify.js` berekenen de scores in de browser. Opzet: vier seizoensperiodes van 30 dagen (nov 2025, jan, apr, jul 2026) op kortste aanlooptijd, plus de laatste 92 dagen op 0–24 u én 24–48 u vooruit. Scores: MAE/bias per uur en per dagsom, correlatie, trefkans/loos alarm/ETS strikt en met ±1 uur tolerantie, temperatuur- en wind-MAE. Significantie via blok-bootstrap per station-dag (1000 herhalingen, 95%-BI) op het verschil met HARMONIE.

Conclusies (31 oktober 2026):
- **Kortste aanlooptijd is oneerlijk voor HARMONIE-neerslag:** het archief bevat van het uurlijks draaiende HARMONIE vrijwel alleen de eerste uren van elke run, met spin-up-neerslag (verwacht ÷ gemeten 1,2–2,1 in deel A, maar 1,05 op 24–48 u).
- **24–48 u vooruit (de horizon van de app):** HARMONIE heeft de kleinste dagsomfout (6,0 mm tegen 9,0–9,1 mm) en de beste regen-ja/nee-score; het verschil met AROME is significant, met ICON-D2 niet. ICON-D2 verslechtert het snelst met aanlooptijd.
- **Temperatuur:** HARMONIE heeft een warme bias (+0,3 tot +0,6 °C) en een significant grotere fout dan ICON-D2 en AROME bij elke aanlooptijd. Voor de temperatuurtab is ICON-D2 het beste model.
- **Wind:** verschillen klein (0,85–1,0 m/s); ICON-D2 iets te zwak, AROME iets te sterk.
- **Zomerbuien (jul 2026):** alle modellen zwak (ETS ±1 u ≈ 0,15 strikt); ICON-D2 gaf maar 38% van de gemeten hoeveelheid, AROME 127%.

## Zoomen op de tijdschaal

De 2,5-daagse grafieken delen één horizon-instelling: "nu t/m x uur vooruit". Het begin staat altijd op het huidige uur; zoomen verandert alleen het einde. Instellen kan met twee vingers op een grafiek (knijpen = uitzoomen, uit elkaar = inzoomen) of met ctrl+scroll of trackpad-pinch op desktop. Er zijn geen knoppen meer (sinds versie 18); de kaarttitel ("Komende 24 uur") laat zien hoeveel uur je ziet. Bereik 6 uur tot de modelhorizon. De keuze wordt in `localStorage` bewaard (`regen.horizon`) en is de volgende keer de standaard.

## Installeren op je telefoon

De app is statisch: zet de map `regenapp/` op een HTTPS-host (GitHub Pages, Cloudflare Pages, Netlify) en open de link in Safari of Chrome. Kies "Zet op beginscherm". `manifest.json` zorgt voor naam, icoon (`icon.svg`) en schermvullende weergave; `sw.js` cachet de app-schil en het laatste API-antwoord, zodat de app zonder netwerk opent met de laatst opgehaalde data. De service worker registreert alleen op HTTPS. iOS gebruikt geen SVG als beginschermicoon en valt terug op een schermafbeelding; voor een strak icoon op iPhone is een 180×180 PNG als `apple-touch-icon` nodig. Een nieuwe versie gaat live via GitHub Actions; zie Publiceren.

De weerdata komt van de eigen server (`api.regenapp.nl`, zie `backend/README.md`); tot versie 52 kwamen de modellen van Open-Meteo.

## Zonnetjes met weer

De zonnetjes bij zonsopkomst en -ondergang tonen het HARMONIE-weer van dat moment: bewolking van het dichtstbijzijnde uur en neerslag van het lopende uur. Vier varianten: helder (alleen zon), half bewolkt (30–70% bedekking, kleine wolk), bewolkt (≥ 70%, wolk voor de zon) en regen (≥ 0,1 mm in dat uur, wolk met vallende druppels). De zon komt eenmalig op van achter een horizonlijntje of zakt er deels achter; bij "verminder beweging" staat alles stil. De titel van het glyph (lang indrukken) noemt tijd en weerwoord.

## Ensemble (kans en spreiding)

Sinds versie 4 toont de app geen vergelijking met ICON-D2 en AROME meer. In plaats daarvan komt de onzekerheid uit het ICON-D2-ensemble (DWD, 20 leden, 2,2 km, ±48 uur) via de Open-Meteo ensemble-API:

- **Regen:** een aparte grafiek "Kans op regen" onder de HARMONIE-staven: per uur het aandeel leden met ≥ 0,1 mm in dat uur. De tooltip van de HARMONIE-staaf noemt diezelfde kans; de hero-tegel ook.
- **Temperatuur, wind, bewolking:** een 10–90%-band van de leden achter de HARMONIE-lijn, met de bandbreedte in de tooltip.
- HARMONIE blijft de verwachting; het ensemble zegt alleen hoe zeker die is. Beide bronnen staan in de legenda en voettekst. Zodra er een backend is, kan hier het KNMI HARMONIE-ensemble onder (zelfde interface).

Technisch: `parseEnsemble` leest `precipitation`, `precipitation_member01…` enzovoort, kapt af waar minder dan 5 leden data hebben, en koppelt de neerslag aan het begin van het uur, net als HARMONIE. Bij één model in de aanvraag laat Open-Meteo de modelnaam uit de veldnamen weg; `parseForecast` valt daarop terug.

## Zoom en tijdas

Knijpen tekent de grafieken in place opnieuw (de bezig-aanraking blijft op hetzelfde element via pointer capture), zodat je kunt blijven knijpen; pas bij loslaten wordt het hele scherm ververst en de keuze opgeslagen. De tijdas kiest de labelstap (1, 2, 3, 6 of 12 uur) zo dat labels minstens 44 px uit elkaar staan, met verticale stippellijnen op elk label; middernacht houdt zijn eigen daglijn.

## Versie 5: metingen, kanslijn, nu-label, grijze bewolking

- **Actuele meting in de hero-tegels.** Temperatuur en wind komen van het dichtstbijzijnde KNMI-station met temperatuurmeting, via de Buienradar-feed (`data.buienradar.nl/2.0/feed/json`, 10-minutenwaarden, CORS open). De tegel noemt meettijd, station en afstand, en daarnaast de HARMONIE-waarde van dit uur. Kuststations zonder temperatuur (IJmuiden, Texelhors, Houtribdijk, Wijdenes, Rotterdam Geulhaven) worden overgeslagen. De KNMI EDR-API is niet bruikbaar vanuit de browser (anonieme sleutel geweigerd).
- **Kans op regen** staat nu in dezelfde kaart als de HARMONIE-staven, als lage sub-grafiek (92 px) met dezelfde tijdas en zoom: een vloeiende lijn via monotone kubieke interpolatie (Fritsch–Carlson, geen overshoot), elk uurpunt in het midden van zijn uur.
- **Nu-label.** Onder de gestippelde nu-lijn staat de huidige tijd vet; reguliere tijdlabels binnen 30 px ervan vervallen (op de 2-uurs grafiek ≈ 12 minuten, op 48 uur ≈ 2 uur). Het "nu"-label bovenin is weg.
- **Bewolking in grijs.** De bedekkingslijn kleurt langs zijn lengte van lichtgrijs (0%) naar donkergrijs (100%) (in donker thema omgekeerd), met grijs vlak en grijze ensembleband. Bovendien trekt bewolking in álle grafieken de dagtint 70 % naar grijs, zodat een bewolkte dag grijs is en een heldere dag warm; de nacht blijft onveranderd.

## Versie 7: overzicht, boom, info, scrub, 48 uur

- **Overzicht-tab** (tweede tab): temperatuur per uur als staven, gekleurd van blauw (koud) via amber naar rood (warm), met boven elk uur een weericoontje (zon of maan, half bewolkt, bewolkt, regen) uit dezelfde regels als de zonnetjes; 's nachts een maan. Daaronder een lage neerslaggrafiek met dezelfde tijdas. Icoontjes worden uitgedund als er minder dan 18 px per uur is.
- **Boom op de windpagina**, onder de pijlen: zwaai-amplitude, scheefstand en zwaaiperiode per Beaufort (KNMI-tabel "uitwerking op land"), leunend in de richting waarheen de wind waait; vanaf 5 Bft vliegen bladeren weg. Standaard de gemeten wind van nu; sleep over de grafiek en de boom toont het uur onder je vinger.
- **Info-pagina** als verborgen tab (knop onderaan elke pagina), met alles over werking, bronnen, leesinstructie, de Beaufort-tabel en licenties. Modelnamen zijn uit de gewone schermen verdwenen: daar staat "verwacht", "gemeten", "kans op regen" en "onzekerheid".
- **Schuiven met de vinger**: de stippellijn volgt je vinger, met de tijd eronder; botsende tijdlabels verdwijnen; gekoppelde grafieken in dezelfde kaart bewegen mee; na loslaten springt de lijn na 1,8 s terug naar nu. Oorzaak van de oude bug: de knijp-handler nam elke aanraking in beslag (pointer capture), ook met één vinger; nu pas bij de tweede vinger.
- **Maximaal 48 uur** vooruit; presets 6 / 12 / 24 / 48 u; de tegel "Tot horizon" is weg.

## Versie 8: temperatuurlijn, boompjesrij, nieuwe boom met rook

- **Overzicht:** temperatuur als vloeiende lijn met vlak, gekleurd langs de lijn (blauw → amber → rood). Tussen de temperatuurgrafiek en de neerslag een rij boompjes die de wind van dat uur tonen: één per weericoontje als er minstens 26 px tussen zit, anders één per twee icoontjes.
- **Boommodel** (één SVG-model, groot op de windpagina en klein in de rij): gebogen stam, vijf takken, lancetvormige blaadjes in twee groentinten aan de toppen en halverwege de takken. Stam en takken zwaaien met amplitude en tempo per Beaufort, de boom leunt naar de kant waarheen de wind waait, en vanaf 5 Bft vliegen blaadjes weg.
- **Rook** op de windpagina: een schoorsteentje met pluim die bij windstilte recht omhoog gaat en met meer wind steeds platter wegwaait in de windrichting, naar de KNMI-omschrijving voor 0 en 1 Bft.

## Versie 9: zachtere lijnen, cartoonboom met windveld, boompjes per wolkje

- **Lijnen:** temperatuur, gevoelstemperatuur, wind en windstoten gebruiken nu een Catmull-Rom-spline (spanning 0,5): zachter dan de monotone interpolatie, met een klein beetje overshoot dat als natuurlijke curve leest. De kanslijn houdt de monotone variant, zodat die nooit buiten 0–100% komt.
- **Boom:** bruine stam en takken met donkere rand; blaadjes als druppelvorm met nerf in twee groentinten, aan de toppen en halverwege de takken. Plaatsing en animatie zitten in gescheiden groepen (de CSS-animatie overschreef anders de SVG-transform). Ook bij windstilte een minimale beweging van 0,5°, zodat de boom nooit bevriest. Bij regen in dat uur vallen druppels schuin met de wind mee.
- **Windveld** op de windpagina in plaats van rook: zestien streken die in de windrichting stromen, met snelheid, lengte en dekking die oplopen met Beaufort; wind naar het noorden (van de kijker af) laat ze licht stijgen, naar het zuiden licht dalen.
- **Boompjesrij** in het overzicht: onder elk weericoontje een boompje op dezelfde uren, geschaald naar de ruimte (0,2–0,3), met regen waar het regent.

## Versie 10: windveld in 3D, scènes in het overzicht, minder tekst

- **Windveld** rekent nu met de volledige windvector. Oost/west is links/rechts; het noord/zuid-deel wordt diepte: wind naar de kijker toe (uit het noorden) komt van boven, beweegt omlaag en wordt groter; wind van de kijker af (uit het zuiden) begint laag, beweegt omhoog en krimpt. Elke streek is langs zijn eigen bewegingsrichting gedraaid en begint een halve reis stroomopwaarts van zijn strooipunt.
- **Overzicht:** onder de wolkjes staan nu dezelfde scènes als op de windpagina (boom + windveld + regen) als geneste SVG's van 40–56 px, op de uren van de wolkjes, zo veel als er met minstens 44 px tussenruimte passen (meestal één per twee wolkjes).
- **Tekst:** alle uitleg onder titels en onder de zoomknoppen is weg, en de legenda van het overzicht ook; de info-pagina legt alles uit. Zoompresets: 12, 24, 48 uur. De tegel van het overzicht gebruikt hetzelfde wolkje als Regen en Bewolking.

## Versie 11: boom van schuin boven

De boom wordt nu van iets boven bekeken: een ronde kruin van zes uitwaaierende takken met blaadjes, een korte stam naar de stamvoet en een schaduw op de grond. Daarmee valt het kompas samen met het scherm: noord is omhoog, oost is rechts (noord-zuid iets verkort, factor 0,6). Wind schuift de kruin van de voet af in de richting waarheen hij waait; de stam volgt de kruin. De streken van het windveld stromen in dezelfde schermrichting zonder diepte-truc; regen is te zien als spattende druppels op de grond. Een kompasje rechtsboven markeert het noorden. Dezelfde scène staat verkleind onder de wolkjes in het overzicht.

## Versie 12: icoontjes

Het tab-icoontje van Overzicht gebruikt onderin hetzelfde wolkje als Bewolking, verkleind, zonder de uitstulping linksonder. De tegel bovenin het overzicht toont het weerbeeld van nu met dezelfde icoontjes als de uurrij (zon of maan, half bewolkt, bewolkt, regen).

## Versie 13: eerlijkere kop, temperatuur uit ICON-D2, verouderde data zichtbaar

Eerste ronde verbeteringen na de audit van 1 november 2026.

- **Eerstvolgende neerslag:** eerst de radar, ook het slot waar je nu in zit ("Nu"). Na het radarvenster telt een modeluur alleen als nat bij minstens 0,2 mm (0,1 mm is spoortjes) én een ensemblekans van minstens 30 %; een uur dat de radar half dekt telt vanaf het einde van de radar. Anders "Droog" t/m 48 uur vooruit, met de hoogste kans in die periode. Voorheen pakte de kop het eerste uur met 0,1 mm, ook binnen het droge radarvenster en ook bij een kans van 0 %.
- **Kansen** staan overal op dezelfde manier: in stappen van 5 % (twintig leden), met "< 5%" en "> 95%" in plaats van 0 % en 100 %.
- **Temperatuur uit ICON-D2** (DWD, via Open-Meteo), op Temperatuur en Overzicht. In de eigen verificatie was HARMONIE +0,3 tot +0,6 °C te warm en significant slechter. De band komt uit het ICON-D2-ensemble en hoort nu bij hetzelfde model als de lijn; valt ICON-D2 weg, dan toont de app HARMONIE zonder band. Neerslag, wind en bewolking blijven HARMONIE.
- **Verouderde data:** de service worker cachet alleen nog de app-schil. Elke databron wordt na een geslaagde aanroep met ophaaltijd in `localStorage` bewaard (`regen.data.*`); zonder verbinding toont de app die kopie met een melding "Geen verbinding. Je ziet de gegevens van …" en in de kop "offline · gegevens van …". Radarslots die voorbij zijn en stationsmetingen van meer dan een uur oud worden weggelaten. Bij terugkeer van de verbinding ververst de app meteen.
- **Middernacht:** raintext-regels krijgen de dag die het dichtst bij het ophaalmoment ligt. Een reeks die om 23:55 begint terwijl het al 00:02 is, belandde eerst een dag later.
- **Wisselen van plaats** tijdens het laden: een trager antwoord van de vorige plaats overschrijft de nieuwe niet meer.
- **Radar in de uurgrafiek:** de uren die de radar dekt halen hun neerslag uit de radar (intensiteit × 5 min over het overlappende deel), het uur waarin de radar stopt vult de rest pro rata aan met het model, en van het lopende uur telt alleen wat nog komt. Dat geldt overal: staven, tabel, tegels 24 u / 48 u, weericoontjes, boompjes en de kop. Voor uren die de radar helemaal dekt staat er geen kans en begint de kanslijn pas na de radar. Zo kan de uurgrafiek nooit regen tonen waar de radar droog is.
- **Wind bij de boom per Beaufort:** vaste tabellen in plaats van lineaire formules. Windveld: 0 Bft geen streken, vanaf 1 Bft 8 vage, trage streken (genoeg om de richting te lezen), vanaf 5 Bft alle 16, en daarna steeds langer, dikker (tot 3) en sneller. Blaadjes hebben een eigen uitslag en tempo, naar de KNMI-omschrijvingen: bijna stil bij 0–1 Bft (±1–2°), ritselen bij 2 Bft (±5°, snel), en daarna steeds wijder en sneller (±20° bij 5 Bft, ±32° bij 7 Bft, ±42° bij 9 Bft). Dezelfde tabellen sturen de kleine scènes in Overzicht.
- **Verouderd-melding:** een bewaarde kopie van minder dan 10 minuten oud telt als actueel, zodat één haperende bron geen alarm geeft. Faalt alles, dan staat er "Geen verbinding"; faalt een deel, dan "Niet alles kon worden bijgewerkt".
- **Dagstrook gelijkgetrokken:** op alle tabbladen staan de dagnamen op dezelfde hoogte (14 px) met direct daaronder één rij: de weericoontjes in Overzicht, de zonnetjes bij op- en ondergang op de andere tabbladen (32 px), en de grafiek begint op 46 px. In Overzicht scheelt dat 20 px lege ruimte; daar is de temperatuurgrafiek bovendien 240 px hoog in plaats van 210, waardoor het plotvlak groeit van 58 naar 108 px.
- Zelftests: 56.

## Versie 14: kop alleen op HARMONIE, geen oude radar meer

- **Eerstvolgende neerslag** beslist alleen nog op HARMONIE: na het radarvenster is het eerste uur met minstens 0,5 mm de eerstvolgende neerslag (gemeten aan de staaf zoals je die in de uurgrafiek ziet). De ensemblekans staat er nog bij, maar beslist niet meer. Voorheen kon een lage ICON-kans een duidelijk nat HARMONIE-uur wegfilteren, waardoor er "Droog" stond boven een grafiek met regen. Onder de drempel staat er "geen regen van betekenis … · hooguit x mm" met het natste uur.
- **Geen oude radar meer:** een bewaarde radarkopie wordt nog maar tot 30 minuten oud gebruikt (was 2 uur). Bij het heropenen van de app op de telefoon faalde soms de eerste aanroep; dan bleef van een oude kopie na het weglaten van wat voorbij was een stompje van een kwartier over, en kwam het uur daarna in de uurgrafiek grotendeels uit HARMONIE terwijl "Komende 2 uur" droog leek.
- **Snel opnieuw proberen:** faalt een bron, dan probeert de app het na 30 seconden opnieuw in plaats van na 5 minuten.
- **Tekst bij een korte radarreeks:** "Droog tot 20:15" in plaats van "Droog in de komende 2 uur" als de radar minder dan ongeveer 2 uur dekt.
- **Lopend uur vóór de radar:** begint de radar precies op het hele uur, dan hield het lopende uur eerst de volle HARMONIE-waarde. Nu telt dat uur als voorbij (0, bron radar).
- **As van de uurgrafiek** heet nu "mm" in plaats van "mm/u": de staven zijn hoeveelheden per uur, de radar toont intensiteit. Een bui van een kwartier van 0,4 mm/u is in de uurgrafiek 0,1 mm.
- **Radarregen nooit weg:** de drempel van 0,05 mm geldt alleen nog voor het modeldeel na de radar; regen die de radar toont blijft in de uurstaaf staan, hoe weinig ook. Elke staaf groter dan 0 is minstens 2 px hoog, en hoeveelheden onder 0,05 mm heten "< 0,1" in plaats van "0,0".
- Zelftests: 56 (twee kop-tests herschreven voor de nieuwe regel).

## Versie 15: weerbeeld overdag uit de zon, gladdere bewolking

- **Weerbeeld overdag uit de zon:** HARMONIE geeft bewolking als momentopname van één vakje van 2 km op het hele uur. Bij losse stapelwolken springt die per uur tussen 0 en 100%, en één wolkje op het hele uur maakte zo een zonnig uur "bewolkt" (2 nov: 100% bewolking om 09:00 terwijl het model zelf volop zon rekende, en de satelliet de hele ochtend 80–95% van een heldere hemel gaf). Nu haalt de app ook `shortwave_radiation` op, een uurgemiddelde, en deelt die door de straling bij een heldere hemel (Haurwitz, gemiddeld over het uur, met de zonsstand uit de app). 0,9 daarvan of meer telt als 0% bedekking, 0,3 of minder als 100% (satelliet haalt bij heldere hemel ≈ 0,9). Dit bepaalt overdag de weericoontjes, de tegel, de zonnetjes en de grijstint van de lucht. Onder ongeveer 6° zonshoogte en 's nachts beslist de bewolking.
- **Bewolking gladgemaakt:** elk uur van totaal, laag, midden en hoog is een gewogen gemiddelde 1-2-1 met het uur ervoor en erna. 0/100/0 wordt zo 50% (half bewolkt) in plaats van een zaagtand. Een verkeerd model (zoals 1 nov, toen HARMONIE de lage bewolking vasthield en ICON-D2 wel klopte) lost dit niet op; daarvoor is verificatie tegen de satelliet nodig.
- **Tegel volgt de metingen:** de tegel zei "Gemeten 15:00 · Schiphol · bewolkt", maar alleen de temperatuur was gemeten; het woord kwam uit HARMONIE, dat het wolkenveld van de avond te vroeg liet komen terwijl Schiphol "vrijwel onbewolkt" meldde. Nu komt het weerbeeld van nu uit de stations: per station `sunpower` (10-minutengemiddelde) gedeeld door de straling bij een heldere hemel in die 10 minuten, met dezelfde schaal als hierboven, gewogen met 1/afstand over de stations binnen 40 km. Dat middelt over de ruimte wat de feed niet over de tijd geeft (er zit geen historie in). Op 2 nov 14:55 lag dat bij heldere stations op 1,0 en bij bewolkte op 0,2–0,4, in lijn met hun omschrijving; om 13:30 meldde Schiphol "zwaar bewolkt" bij 1,2× een heldere hemel (zon tussen stapelwolken), wat de straling terecht zonnig noemt. Regen komt uit de omschrijving of het lopende uur (met radar). Bij lage zon en 's nachts telt de omschrijving van het dichtstbijzijnde station; zonder meting het model.
- Zelftests: 62 (nieuw: gladmaken, zon %, overzicht volgt de zon, stationsbedekking, omschrijving, tegel).

## Versie 16: verouderd-melding noemt de bron

- **Melding zegt wat verouderd is:** bij een haperende bron stond er "Niet alles kon worden bijgewerkt. Een deel van wat je ziet is van 15:11." (2 nov: de verwachtings-API van Open-Meteo gaf `503 The service is overloaded`, de rest was vers). Nu noemt de melding de bron: "De verwachting kon niet worden bijgewerkt en is van 15:11.", bij meer bronnen "De verwachting en de radar konden …", met per bron een tijd als die verschillen. De ondertitel zegt bij één bron "verwachting van 15:11" in plaats van "deels verouderd". Bronnen: verwachting, kans en onzekerheidsband, radar, metingen. Zonder verbinding blijft "Geen verbinding".
- Zelftests: 63.

## Versie 17: ontbrekende waarden breken geen tabel meer

- **Temperatuur-tab:** ICON-D2 levert voor de laatste uren van zijn run geen gevoelstemperatuur. De tabel liep daarop vast (`fmtNum(null)`), waardoor de tabel ontbrak en er een fout in de console kwam. `fmtNum` toont een ontbrekende waarde nu als "–"; dat geldt voor alle tabellen en tooltips.
- Zelftests: 63.

## Versie 18: elke tab past op één iPhone-scherm

- **Geen zoomknoppen meer:** de balk "Vooruit · 48 u · t/m za 17:00" met 12 u · 24 u · 48 u is weg; zoomen gaat met twee vingers op een grafiek. De kaarttitel ("Komende 24 uur") loopt mee tijdens het knijpen.
- **Info-knop in de kop:** "Info en bronnen" stond onderaan elke tab en kostte de ruimte die een tab nodig had. Het is nu een i-icoontje rechts naast de plaatsnaam.
- **Ruimte onder de inhoud** is precies de tabbalk plus 8 px, zodat een tab die past niet meer een stukje scrolt.
- **Wind:** de legenda staat op één regel ("Wind", "Stoten", onzekerheid; de pijlen staan uitgelegd onder Info), de kop noemt geen graden meer (die staan in tabel en tooltip), de boom is 120 px en de grafiek 200 px.
- **Temperatuur en Bewolking** gebruiken de vrijgekomen ruimte: grafiek 260 px.
- **Tab wisselen begint bovenaan.** Het scherm scrolt soepel (`scroll-behavior: smooth`); bij een tabwissel begon die animatie naar boven, waarna het opnieuw opbouwen de halve scrollpositie terugzette. Nu springt het scherm direct naar boven.
- Gemeten op 393 × 852 (iPhone 15/16) met de veilige marges van de iPhone nagebootst: Overzicht, Temperatuur, Wind en Bewolking passen zonder scrollen. Regen scrolt nog, zoals bedoeld.
- Zelftests: 64.

## Versie 19: Overzicht wordt de week, als in Apple Weer; de uurpagina heet Per uur

- **Overzicht toont nu de komende zeven dagen** (eerst als aparte tab Week gebouwd, daarna de plaats van Overzicht gegeven):  per dag een rij als in Apple Weer: dagnaam ("Vandaag", "Vr", …), weericoontje met daaronder een druppel en de kans op een natte dag (vanaf 10%), laagste temperatuur, een balk van laagste naar hoogste temperatuur op de schaal van alle getoonde dagen, en hoogste temperatuur. Op de rij van vandaag staat een stip op de temperatuur van nu (de meting, anders ICON-D2).
- **Uurstrook bovenaan Overzicht**, als in Apple Weer: per uur dagnaam of uur ("Nu", "18", … en om middernacht "Vr"), icoontje (de regels van de uurrij op Per uur: HARMONIE, zon % overdag, maan 's nachts) en temperatuur van ICON-D2, zo lang ICON-D2 reikt en hoogstens 48 uur. "Nu" gebruikt net als de tegel op Per uur de metingen (`nowKind`, stationstemperatuur). Horizontaal te vegen.
- **Per uur:** de vroegere Overzicht-pagina (tegel van nu, temperatuurgrafiek met weericoontjes, neerslag en boompjes) heet nu Per uur en opent met een tik op de hele uurstrook; vegen door de strook telt niet als tik. Bovenaan staat "‹ Overzicht" terug; de tab Overzicht blijft gemarkeerd (`TAB_OF`). Per uur heeft geen eigen tab en wordt niet onthouden: een herstart begint op de laatste echte tab. Een bewaarde tab "week" van tussendoor valt terug op Overzicht.
- **Regenbalk bovenin, Regen zonder tab:** bovenaan de kaart met de uren staat een smalle balk met een druppel, de tekst van de kop van Regen ("Nu regen", "Regen om 18:20", "Regen vanaf vr 14:00" of "Droog"; radar eerst, daarna HARMONIE vanaf 0,5 mm, `nextRain`) en een mini-radar: 24 staafjes van 5 minuten, hoogte met de wortel van de intensiteit zodat motregen zichtbaar blijft naast een bui. De balk schuift niet mee met de uren. Een tik opent Regen met "‹ Overzicht" terug; een tik op de uren eronder blijft Per uur openen. De Regen-tab is uit de tabbalk: vier tabs (Overzicht, Temperatuur, Wind, Bewolking), en de app opent voortaan op Overzicht (een bewaarde tab Regen valt daarop terug).
- **Dagpagina's voor vandaag en morgen:** een tik op de rij van een HARMONIE-dag opent Per uur voor alleen die dag (`renderOverview(c, day)`): de grafiek loopt van nu (vandaag) of middernacht tot de volgende middernacht, zonder zoomen (`noZoom` in `drawChart`), met icoontjes, boompjes, neerslag en tabel voor die uren. Vandaag houdt de tegel van nu; morgen krijgt een dagtegel ("Zaterdag 7 november", min tot max met icoontje, kans op regen overdag). De paginatitel is Vandaag, Morgen of de weekdag; "‹ Overzicht" gaat terug.
- **Dagpagina's voor dag 3 tot 7 (ECMWF), als de pluim:** ook de ECMWF-dagen zijn tikbaar (`renderEnsDay`). Per uur over de 51 leden (`ecmwfHours`): temperatuur als mediaan met een band waarin 90% van de leden valt (5–95%, `ENS_BAND`, de lichte band van de KNMI-pluim), neerslag per uur als middelste lijn met dezelfde 90%-band, zoals de pluim (geen staven en geen kans; de tooltip noemt alleen de band, "0,0 tot 0,4 mm", omdat de mediaan bij buien bijna altijd 0 is; `tipValue` in `drawChart`), het icoontje als mediaan van de icoontjes van de leden, de lucht grijzer met hun mediane bedekking. De boompjes krijgen de wind van de middelste run: per uur het lid waarvan de windsnelheid de mediaan is, zodat snelheid en richting bij elkaar horen. Daarvoor haalt de app nu ook `wind_speed_10m` en `wind_direction_10m` per lid op (de bewaarde kopie groeit van ongeveer 180 naar 260 kB). De kaart zegt "Lijn: de middelste van 51 ECMWF-berekeningen · band: 90% ervan"; de woorden "10–90%" staan nergens meer op deze pagina; de tabel geeft per uur de mm met de band.
- **Icoontje alleen uit de lichte uren, als mediaan:** elk uur waarvan het midden boven de horizon ligt, krijgt zijn icoontje met precies de regels van de uurrij op Per uur (zon % uit de straling van HARMONIE, anders de gladgemaakte bewolking; regen vanaf 0,1 mm). De dag krijgt de mediaan van die uren in de volgorde zonnig < half bewolkt < bewolkt < regen; bij een even aantal het gemiddelde van de twee middelste, halven naar boven. Een dag die van 8 tot 15 uur strak blauw is en in de laatste twee lichte uren dichttrekt, krijgt zo een zon, waar een gemiddelde over de dag half bewolkt zou geven.
- **Bronnen:** icoontje en neerslag uit HARMONIE, laagste en hoogste temperatuur over de hele dag uit ICON-D2 (anders HARMONIE). Vandaag telt vanaf 00:00: de verwachting wordt daarvoor een tweede keer vanaf middernacht ingelezen (`withDays`), omdat Open-Meteo de uren van vandaag die al voorbij zijn ook meestuurt.
- **Alleen hele dagen:** een dag komt uit HARMONIE als HARMONIE elk licht uur dekt en het temperatuurmodel en de neerslag alle uren. ICON-D2 rekent 48 uur vooruit, dus meestal zijn dat vandaag en morgen.
- **Daarna het ECMWF-ensemble, als de KNMI-pluim:** de pluim gebruikt het ECMWF-ensemble (51 leden, runs om 00 en 12 UTC) en toont de mediaan met een 50%- en 90%-band; temperatuur als dagmaxima en -minima. De app haalt hetzelfde ensemble op via Open-Meteo (`ecmwf_ifs025`, 0,25°, temperatuur, neerslag, bewolking en straling per lid, 8 dagen; één extra verzoek). Per lid wordt de dag met precies dezelfde regels bepaald als bij HARMONIE (per licht uur een icoontje uit zon % of de gladgemaakte bewolking en regen, de dag de mediaan; min en max over de dag). Over de 51 leden: icoontje = mediaan van hun dagicoontjes, temperatuur = mediaan van hun dagminima en -maxima, en hun 25 en 75% als vaag deel van de balk (de 50%-band van de pluim). Geen scheidingslijn tussen de modellen.
- **Kans onder het icoontje:** het deel van de leden met minstens 0,5 mm in de lichte uren van die dag (`DAY_RAIN_MM`, `isLightHour`; nachtregen telt niet mee, net als bij het icoontje), net als bij Apple vanaf 10%. Vandaag en morgen uit het ICON-D2-ensemble (20 leden, al opgehaald; de dagkans telt vanaf 00:00), daarna uit ECMWF. Zonder ensemble staat de neerslag van HARMONIE in de lichte uren in mm onder het icoontje.
- Zelftests: 74 (de Week-test controleert ook de uurstrook; nieuw: tikken op de strook opent Per uur en terug, regenbalk met mini-radar opent Regen, dagpagina voor een HARMONIE-dag en voor een ECMWF-dag; de ECMWF-test controleert ook de uurwaarden).

## Versie 20: icoontjes van de verwachting volgen de bewolking, met dunne bewolking

- **Aanleiding:** het weerbeeld per uur kwam overdag alleen uit de zon die doorkomt. Dat werkt voor de waarneming van nu, maar in de verwachting telde zo een vrijwel dichte lucht van dunne, hoge wolken als half bewolkt of zelfs zonnig (5 nov: ECMWF 95% bewolking met 67–77% van de zon van een heldere hemel), terwijl Apple en het KNMI zo'n dag bewolkt noemen.
- **Nieuwe regel (`forecastKind`), voor alle verwachte uren:** vanaf 0,1 mm regen; anders de (gladgemaakte) bewolking van het model: < 30% zonnig, 30–70% half bewolkt. Bij 70% of meer beslist de zon die doorkomt, als deel van een heldere hemel (`sunRatio`, Haurwitz): ≥ 0,85 half bewolkt (losse wolken; HARMONIE zet een vakje van 2 km bij een passerende stapelwolk op 100%), 0,60–0,85 **dunne bewolking**, < 0,60 bewolkt (`THIN_SUN`). Bij lage zon (< ~6°) en 's nachts beslissen de lagen: laag en midden < 30% en hoog ≥ 70% is dunne bewolking, anders bewolkt.
- **Nieuw icoontje dunne bewolking:** de zon (of 's nachts de maan) boven drie dunne strepen; bij zonsopkomst en -ondergang twee strepen over de zon. In de volgorde voor de mediaan: zonnig < half bewolkt < dunne bewolking < bewolkt < regen (`KIND_RANK`).
- **Overal behalve de waarneming:** uurstrook (niet "Nu"), Per uur, de dagpagina's, de dagicoontjes van HARMONIE en van elk ECMWF-lid, en de zonnetjes bij op- en ondergang. De tegel van nu en "Nu" in de strook blijven de zonmeting van de stations volgen. De grijstint van de lucht volgt nu de bewolking van het model, een sluier telt voor de helft (`tintCover`).
- **ECMWF:** haalt nu ook `cloud_cover_low`, `_mid` en `_high` per lid op (de bewaarde kopie groeit naar ongeveer 390 kB).
- **Grenzen 0,60 en 0,85 zijn een eerste schatting** op basis van 2–5 nov. Ze worden de week van 6 nov dagelijks getoetst tegen satellietstraling (Open-Meteo, EUMETSAT) en de uurwaarnemingen van Schiphol (KNMI: bewolking in achtsten, zonneschijnduur, straling); het logboek staat in `verificatie/iconen.md`.
- Zelftests: 75 (nieuw: de regel zelf en het nieuwe icoon; de HARMONIE-uurtest en de mediaantest herschreven voor vijf soorten).

## Versie 21: snelle winst uit de UX-audit (stap 1, "v20" in het stappenplan van de audit)

Uitgevoerd op de branch `ux/v20-snelle-winst`, om eerst lokaal te proberen. De audit (5 november, op v19) noemde deze stap v20; die versie was intussen al de icoontjes, dus dit is cache v21.

- **Contrast (B5):** `--label-3` licht #6e6e73 (5,1:1 op de kaart, was 3,3:1), donker #8e8e94 (5,2:1, was 3,4:1); `--label-2` donker #b0b0b8. De bedieningskleur `--tint` licht #226dc9 (5,1:1 op wit, was 4,4:1); de datakleur `--s1` blijft #2a78d6.
- **Tikdoelen en focus (B5):** locatieknop, info-knop, tabelknop, terugknop, "Gereed" en de segmenten krijgen een onzichtbaar tikvlak van minstens 44 × 44 px (`--hit`), zonder dat de opmaak verschuift. Eén focusring (`--focus-ring`) voor alles wat bedienbaar is, ook het zoekveld.
- **Regenbalk (B3):** droog is één rustige regel die zegt hoe lang ("Droog de komende 2 dagen", "… 2 uur" met alleen radar), zonder lege mini-radar. Komt er regen, dan verandert de balk van vorm: blauwe band, vette tekst en de mini-radar als de radar iets ziet. "De komende …" en niet "tot …": waar radar of model ophoudt te kijken, begint geen regen.
- **Regen-pagina (B7):** de boodschap groot ("Droog" met "de komende 2 dagen" eronder op 20 px), de hint kort ("hooguit 0,2 mm, zo 18:00–19:00"). Is de radar droog, dan toont Komende 2 uur één regel ("Droog volgens de radar · 22:18") in plaats van een leeg assenstelsel, en geen tabelknop; de grafiek komt terug zodra er een staaf te tekenen is.
- **Bewolking:** de hint noemt alleen lagen met wolken ("0% bedekt" in plaats van vier keer 0%).
- **Foutmelding in mensentaal:** zonder gegevens "De verwachting kon niet worden opgehaald. Controleer je verbinding en probeer het opnieuw." met een knop. Ook per kaart geen codes meer ("Radar is nu niet bereikbaar.", "Geen actuele radar."). De technische reden (HTTP 503 …) staat onder Info, in "Wat er niet lukte"; Info is daarvoor ook bereikbaar als er helemaal geen gegevens zijn.
- Zelftests: 77 (nieuw: hoe lang droog, regenbalk en Regen-pagina in droge staat, bewolkingshint, foutmelding en Info).

## Versie 22: het nu bovenaan, de plaats als titel (UX-audit stap 2, "v21" in het stappenplan, richting A)

Op dezelfde branch als versie 21 (`ux/v20-snelle-winst`). Keuzes van Ima: richting A; "bijgewerkt" onder de titel; de plaats als titel alleen op Overzicht; dagrijen van 44 px zodat alles op één scherm past.

- **Kop van Overzicht (B2):** de titel is de plaats ("Amsterdam ›"), en de titel zelf is de locatieknop; de blauwe plaatsknop erboven valt op Overzicht weg. Eronder "Noord-Holland · bijgewerkt 22:30" (of de verouderd-tekst). De andere pagina's houden hun eigen titel met de plaatsknop en de plaats in de regel eronder. Het tabblad van de browser heet op Overzicht "Weer · Amsterdam".
- **Zonregel:** op Overzicht vervangen door vakjes in de uurstrook; de volledige regel met schemer staat alleen nog op Per uur en de dagpagina's, niet meer op Temperatuur, Wind, Bewolking, Regen en Info.
- **Kaart van nu (B1):** temperatuur groot (48 px, licht gewicht), het icoontje en het weerbeeld van nu ernaast, daaronder op één regel "voelt als 3° · vandaag 2° tot 7° · gemeten 22:20" (het station staat in de tooltip en op Temperatuur en Wind). Vandaag is hetzelfde bereik als de rij "Vandaag" in de lijst. De regenregel is de onderste regel van deze kaart en opent Regen, zoals voorheen. Per uur houdt zijn eigen tegel.
- **Uurstrook:** "Nu" vetgedrukt; zon op en zon onder als eigen vakje na het uur waarin ze vallen (tijd, zon op de horizon met pijl, "op"/"onder"), zoals Apple Weer.
- **Eén scherm:** dagrijen 44 px (was 48), 12 px tussen de kaarten op Overzicht (was 14), de kop "Komende dagen" klein en in hoofdletters zoals in Apple Weer. Nagemeten op 393 × 852 met de marges van statusbalk (59 px) en thuisbalk (34 px): Overzicht scrollt niet.
- Zelftests: 78 (nieuw: kop, kaart van nu, zoncellen, zonregel per pagina). `hourStrip` krijgt het tijdstip van nu als parameter, zodat de test met vaste data de zoncellen kan controleren.

## Versie 22, aanvulling: Vandaag als hele dag

- Een tik op "Vandaag" in de weeklijst toont, net als bij Morgen, de hele dag van 00:00 tot 24:00, met de stippellijn op nu. Eerder begon die pagina bij het huidige uur, zodat er 's avonds nog maar een uur of twee overbleef.
- De uren vóór nu komen uit dezelfde HARMONIE- en ICON-D2-run, ingelezen vanaf middernacht (`withDays` bewaart ze als `forecast.past`, `withPast` zet ze voor het model). Het is dus wat het model voor die uren verwachtte, geen meting; de tooltip zegt dat ("verwacht, niet gemeten"). Een voetregel paste niet meer op één scherm. De luchttint gebruikt die uren ook.
- Kaarttitel "Per uur" (was "Rest van vandaag"). Zelftests: 79.

## Versie 22 (op main, parallel aan de branch): terug met een veeg vanaf de linkerrand

- **Terug-stapel (`openPage`, `goBack`, `nav.stack`):** Per uur, Regen, een dag en Info openen bovenop de pagina waar je vandaan kwam. "‹ Overzicht", de veeg en de terugknop van de browser brengen je terug naar die pagina, op de plek waar je was (Info vanaf een dag gaat dus terug naar die dag). Een tab is een beginpunt, zoals in een iPhone-app: de tabbalk begint de stapel opnieuw en op een tab is er geen terug.
- **Browsergeschiedenis:** elke geopende pagina krijgt een eigen geschiedenisregel met haar diepte. Daardoor werken ook de eigen veeg van Safari (als de app in de browser openstaat) en de terugknop van Android; `popstate` haalt alleen weg wat er boven die diepte nog op de stapel ligt, zodat onze terug en die van de browser niet dubbel tellen.
- **Vegen vanaf de linkerrand** (binnen 24 px, `SWIPE_EDGE`): de pagina gaat met je vinger mee, en eronder staat waar je naartoe gaat ("‹ Overzicht"). Voorbij 40% van de breedte of met een snelle veeg ga je terug, anders schuift de pagina terug op zijn plek. Eerst omhoog of omlaag bewegen = scrollen, geen veeg. Een grafiek waar je vinger op begint, scrubt niet mee. Alleen aan als de app op het beginscherm staat (`navigator.standalone`); in Safari doet de browser deze veeg zelf. Uitproberen in een browser kan met `?veeg=1`.
- Cache v22 (v21 is in gebruik op de branch `ux/v20-snelle-winst`).
- Zelftests: 77 (nieuw: openen en terug over twee lagen met de scrollplek en de tabbalk die opnieuw begint; de veeg: alleen vanaf de rand, scrollen is geen veeg, kort en langzaam blijft staan, snel of ver gaat terug).

## Versie 23: terug in de kop, overgangen, pijltjes, trekken om te verversen (UX-audit stap 3, "v22" in het stappenplan)

Op `ux/v20-snelle-winst`, na het mergen van main (de terug-stapel en het terugvegen van main versie 22). Keuzes van Ima: terugknop als in iOS met de grote titel eronder; een pijltje op elke dag met een eigen pagina; na verversen alleen de nieuwe tijd in de kop, geen melding.

- **Terug in de kop (B4):** op Per uur, Regen, een dag en Info staat "‹ Overzicht" (of "‹ Zondag" als je Info vanaf een dag opende) linksboven, op de plek van de plaatsknop, met de grote titel eronder. De losse regel "‹ Overzicht" tussen kop en inhoud is weg; dat scheelt ongeveer 30 px. De knop gebruikt de terug-stapel van main (`goBack`); het label is de pagina eronder, en Overzicht heet "Overzicht", niet de plaatsnaam.
- **Overgangen (B4, B10):** een pagina die opent schuift 36 px van rechts in en vervaagt in 220 ms; terug komt hij van links; een tab vervaagt in 150 ms. Kop en inhoud bewegen samen (Web Animations, geen blijvende stijl). Uit bij reduced motion, en niet na het terugvegen, dat de pagina al met de vinger heeft verplaatst.
- **Wat tikbaar is:** elke dag met een eigen pagina eindigt in een grijs pijltje (een extra kolom van 10 px; de temperatuurbalk wordt iets korter); de uurstrook vervaagt aan de rechterrand in een pijltje.
- **Trekken om te verversen (B10):** bovenaan een pagina omlaag trekken; een pijltje komt mee en slaat om bij 60 px (de helft van de vingerbeweging telt), loslaten ververst en het pijltje draait tot `load()` klaar is. Niet zijwaarts, niet omhoog, niet als de pagina gescrold is, niet tijdens de veeg of het knijpen; een grafiek waar je vinger op begint scrubt niet mee.
- **Eén scherm:** Overzicht, Per uur en Vandaag passen met de iPhone-marges. Regen (134 px) en een ECMWF-dag (34 px, door de omschrijving die over twee regels breekt) passen nog niet; dat was al zo en staat in de audit (B7, D).
- Cache v23. Zelftests: 83 (nieuw: terugknop in de kop met label, pijltjes en strookhint, trekken om te verversen; de bestaande tests zoeken de terugknop nu in de kop).

## Versie 23, aanvulling: geen pijltjes op de dagen, ECMWF-dag zonder uitlegregel

- Op verzoek van Ima: de pijltjes rechts van de dagrijen zijn weer weg (de temperatuurbalk heeft zijn breedte terug). De hint aan de rechterrand van de uurstrook blijft.
- De regel "Lijn: de middelste van 51 ECMWF-berekeningen · band: 90% ervan" boven de grafiek van een ECMWF-dag is weg; de uitleg staat onder Info. Daarmee passen alle dagpagina's op één iPhone-scherm (nagemeten met de marges van statusbalk en thuisbalk, ook als het weerbeeld over twee regels breekt).
- Regen past niet op één scherm zodra er regen in de komende 2 uur is (dan staat de radargrafiek erbij); dat blijft zo, op aanwijzing van Ima.

## Versie 24: ontwerptokens en Info als vragen (UX-audit stap 4, "v23" in het stappenplan)

Op `ux/v20-snelle-winst`. Keuzes van Ima: Info als inklapbare vragen met de bestaande tekst; 12 px tussen alle kaarten; het grote getal van een tegel 28 px vet.

- **Letterschaal (B6, E):** acht maten als tokens, naar de iOS-tekststijlen: `--t-caption` 11, `--t-foot` 13, `--t-sub` 15, `--t-body` 17, `--t-title3` 20, `--t-title1` 28, `--t-large` 34 en `--t-now` 48 (de temperatuur van nu). Weg zijn 14, 12, 11,5, 10,5 en 30: 14 werd 15 (meldingen, tooltip), 12 werd 13 (voetregels, daglabels, tooltipkop, zon op/onder), 11,5 en 10,5 werden 11 (tablabels, grafiekwaarden), 30 werd 28 (het grote getal op Temperatuur, Wind, Bewolking, Regen en de dagpagina's). Alleen het kompas in de boom houdt 7 (SVG-eenheden).
- **Hoekstralen:** `--r-chip` 8 (tooltip, segmenten), `--r-inner` 12 (velden, meldingen, rijen), `--r-card` 18 (kaarten, tegels, het blad), `--r-pill` 999. Datatekens (staven, legenda, de grijper) houden hun 2–3 px; het telefoonraam op desktop houdt 44.
- **Afstanden:** 4-pt-raster `--sp-1` t/m `--sp-6`; `--gap-card` 12 tussen alle kaarten (was 14, op Overzicht al 12); kaarten en tegels hebben 12 px binnenrand (was 14, onder 10 → 8), ook de kaart van nu en de regenregel.
- **Beweging:** `--dur-fast` 150 ms, `--dur-page` 220 ms, `--ease`; het blad, de veeg en trekken-om-te-verversen gebruiken ze, `MOTION` in app.js houdt dezelfde waarden.
- **Info (B8):** veertien korte vragen (`<details>`, dicht bij openen, werkt met toetsenbord en schermlezer zonder script), met de bestaande tekst als antwoord; daaronder een brontabel (wat · bron · hoe vaak nieuw) met de licenties in één regel, de Beaufort-tabel en de privacyzin. Een eventuele foutkaart ("Wat er niet lukte") blijft bovenaan. Info is ongeveer 3250 px korter.
- **Controle:** alle pagina's nagemeten op 393 × 852 met de marges van statusbalk en thuisbalk, voor en na: Overzicht, Per uur, alle zeven dagen, Temperatuur, Wind en Bewolking passen op één scherm; Regen loopt 20 px minder over (114 in plaats van 134, met regen in de komende 2 uur). Alle zichtbare tekst gebruikt een maat uit de schaal.
- Cache v24. Zelftests: 85 (nieuw: Info als vragen met alle tekst, brontabel en Beaufort; tokens voor tablabel, kaartafstand, kaarthoek en het grote getal, en geen lettergrootte buiten de schaal).

## Versie 25: proefversie met lucht, zin, boom en neutrale knoppen (UX-audit stap 5, verkenning)

Op `ux/v20-snelle-winst`. Keuzes van Ima: alle vier de onderdelen; de zin in plaats van de voelt-als-regel; alles achter een schakelaar om te vergelijken; de tabs Vandaag · Week · Regen (C5) nog niet.

- **Schakelaar:** onder Info, bovenaan: "Proefversie: nieuwe weergave", standaard aan, onthouden op de telefoon (`regen.proef`, `setProef`). Uit = precies de weergave van versie 24. De app zet `proef` op `<html>`; alle CSS van de proef hangt daaraan.
- **Lucht achter de kop (C2):** op Overzicht krijgt de bovenkant de tint van de lucht van nu (`skyNow`: de zonshoogte en de bewolking rond je, zoals de grafieken hun achtergrond kleuren), die overloopt in de achtergrond. Bij wisselen tussen licht en donker tekent de app opnieuw, zodat de tint bij het thema past.
- **Het weer in één zin (C1, `weatherLine`):** hooguit twee zinnen: eerst nu ("Bewolkt en droog.", "Bewolkt, vanavond regen.", "Het regent nu."), dan morgen met de hoogste temperatuur en de eerste dag erna met minstens 50% kans of een regenicoon ("Morgen zonnig tot 9°, woensdag kans op regen."), of "daarna droog" als alle latere dagen onder 20% blijven. Momenten in woorden met `whenWords` (vanmiddag, morgenochtend, zaterdagavond, in de nacht naar dinsdag). De zin vervangt de voelt-als-regel; voelt als en min/max staan op Temperatuur en in de rij Vandaag, en waar de temperatuur vandaan komt staat in de tooltip.
- **Boom in de kaart van nu (C3):** rechtsboven een kleine boom met de wind van nu (gemeten, anders het model); tikken opent Wind.
- **Bediening neutraal (B9):** plaatsknop, terugknop, info-knop, de actieve tab, links en de schakelaar in de labelkleur (zwart, in donker wit); blauw alleen nog voor neerslag en data. Het icoon in de tegels blijft blauw (data).
- **Eén scherm:** de zin is een regel langer; Overzicht wint dat in de proef terug met minder ruimte boven de titel en in de kaart van nu. Nagemeten met de iPhone-marges: Overzicht, Per uur, alle dagen, Temperatuur, Wind en Bewolking passen, met de proef aan én uit. Een heel lange zin (drie regels, bijvoorbeeld "Dunne bewolking, in de nacht naar woensdag regen. …") zou Overzicht ongeveer 20 px laten scrollen.
- Cache v25. Zelftests: 88 (nieuw: momenten in woorden, de zin, de schakelaar met zin, boom, lucht en neutrale knoppen aan en uit).

## Versie 26: proefversie definitief, windveld bij het boompje, zekerheid als één taal (UX-audit C4)

Op `ux/v20-snelle-winst`. Keuzes van Ima: de proefversie van versie 25 vast in de app; C4 met overal de band van 10–90%, de naam "8 van de 10 berekeningen", drie woorden per dag (zeker, vrij zeker, onzeker) en in de uurstrook gewoon één getal.

- **Proefversie definitief:** de schakelaar onder Info is weg, en daarmee `state.proef`, `setProef` en `:root.proef`. De lucht, de zin, het boompje en de neutrale knoppen zijn de gewone weergave; `--tint` is nu in de thema's zelf de labelkleur (zwart, in donker wit). De oude voelt-als-regel op Overzicht is weg (die staat op Temperatuur en in de rij Vandaag).
- **Windveld bij het boompje:** het boompje in de kaart van nu staat, net als op Wind, in zijn windveld (`makeWindField`, `setWindField`), binnen een afgerond vak. Op een derde van de maat krijgen de streepjes twee keer zoveel dekking en dikte, anders zie je ze bij weinig wind niet.
- **Eén band (C4):** overal waar ensembleberekeningen het oneens zijn, toont de app waar 8 van de 10 zitten (`ENS_BAND` = 10/90%): de grafieken van 48 uur (ICON-D2-ensemble, zoals al), de ECMWF-dagpagina's (was 5–95%) en het vage deel van de balk in de weeklijst (was 25–75%, dus nu breder). De legenda's heten overal "8 van de 10 berekeningen" (`BAND_NAME`), de tooltips "8 van de 10: 6° tot 9°".
- **Een woord per dag (`certainty`):** in de dagtegel achter de regen: "overdag droog · vrij zeker". Uit de breedte van de band van de hoogste temperatuur: smaller dan 2° zeker, 2 tot 4° vrij zeker, 4° of meer onzeker. ECMWF-dagen uit de dagmaxima van de leden (`mxLo`, `mxHi`); vandaag en morgen uit het ICON-D2-ensemble op het warmste uur van de dag; is dat uur voorbij (vanavond), dan geen woord. De getallen staan met één decimaal in de tooltip. 7 november 23:30: maandag en morgen zeker, dinsdag, donderdag en vrijdag vrij zeker, woensdag onzeker.
- **Info:** de vragen over de band en de zeven dagen zeggen nu "8 van de 10 berekeningen" en leggen het woord uit.
- Alle pagina's nagemeten met de iPhone-marges: alles past behalve Regen met regen in de komende 2 uur (afgesproken).
- Cache v26. Zelftests: 89 (nieuw: band, naam en woord; aangepast: de ECMWF-test op 10/90%, de test van de zin en het boompje zonder schakelaar).

## Versie 27: geen tabbalk meer; alles begint op Overzicht

Op `ux/v20-snelle-winst`. Op verzoek van Ima, in plaats van C5 (Vandaag · Week · Regen):

- **Geen tabbalk:** de balk onderaan is weg. Overzicht is het enige beginpunt; van daaruit open je Per uur (de uurstrook), Regen (de regenregel), een dag (de weeklijst), Wind (het boompje in de kaart van nu) en Info (ⓘ). Elke pagina heeft "‹ Overzicht" (of de pagina eronder) in de kop, en terugvegen werkt zoals op main. De laatst gekozen tab (`regen.tab`) wordt niet meer gebruikt: de app opent altijd op Overzicht.
- **Wind** is een gewone pagina (`SUBPAGES`), te openen via het boompje.
- **Temperatuur en Bewolking zijn weg** (`renderTemp`, `renderCloud`, `cloudHint`). Voelt als en de temperatuur van nu staan in de tegel van Per uur; bewolking zit in de icoontjes en in de grijze tint van de grafieken. In Info heet de vraag over bewolking nu "Hoe telt de app bewolking?", zonder de zin over de grijze lijn.
- **Geen pijltjes meer** bij de regenregel en aan de rand van de uurstrook.
- **Ruimte:** de pagina loopt nu door tot de thuisbalk (16 px plus de veilige marge, was 72 px voor de tabbalk); meldingen staan 24 px boven de thuisbalk. Nagemeten met de iPhone-marges: Overzicht heeft 57 px over, Per uur en de dagen 80 tot 110 px, Wind 104 px; Regen loopt met regen in de komende 2 uur nog 58 px over (was 114).
- Cache v27. Zelftests: 89 (aangepast: geen tabbalk, het boompje opent Wind, geen pijltjes, Wind in plaats van Temperatuur in de kop- en luchttests).

## Versie 28: gestapelde pagina's, zoals in een iPhone-app

Na een vergelijking van twee schermopnames (de app naast Apple Weer): openen was een harde wissel, en bij terugvegen lag er niets onder de pagina (een zwart vlak met een pilletje).

- **Pagina's liggen op elkaar (`snapPage`, `mountSnap`, `slide`):** de pagina die je verlaat blijft staan als een kopie van het scherm (`.screen.snap`, met eigen id's op `-snap`, de scrollplekken erbij, niet aan te raken). `render()` tekent nog steeds in het ene echte scherm. Openen: de nieuwe pagina schuift over de volle breedte van rechts over de vorige, die 30% naar links gaat en tot 60% dimt. Terug met de knop: de kopie van de bovenste pagina schuift naar rechts weg over de echte vorige pagina. 420 ms, `--dur-push` en `--ease-push`. Onder "verminder beweging" niets.
- **Terugvegen:** onder de pagina die je vinger volgt ligt de kopie van de vorige pagina en schuift mee; het pilletje "‹ Overzicht" is weg. Na het loslaten neemt de echte pagina de plaats van de kopie in. De kopie is van het moment van openen: is er intussen ververst, dan zie je dat pas na het loslaten.
- **Geen dubbel terugveeggebaar:** als app op het beginscherm van een iPhone houdt de app geen browsergeschiedenis meer bij (`useHistory`). iOS veegde daar zelf ook terug door de geschiedenis en liet zijn eigen plaatje van de vorige pagina zien, tegelijk met onze veeg. In een browsertab en op Android blijft de geschiedenis, voor de terugknop en de veeg van de browser; begon de veeg van Safari aan de rand, dan schuiven wij niet nog een keer.
- **Verversen dimt de pagina niet meer** (`.loading` had 60% dekking); het pijltje van trekken-om-te-verversen draait en "bijgewerkt" krijgt de nieuwe tijd.
- Cache v28. Zelftests: 89 (aangepast: bij de veeg ligt het Overzicht eronder en blijft er na afloop geen laag over).

## Versie 29: de levende lucht achter Overzicht

Op verzoek van Ima, naar het voorbeeld van Apple Weer: het weer van nu als bewegende achtergrond.

- **Eén canvas onder de pagina's (`#skyfx`, deel 4b in app.js):** de kleur van de lucht uit de zonshoogte (nacht, schemer, gouden uur, dag), grijzer naarmate het bewolkter is en donkerder bij regen en onweer. Daarop: sterren die twinkelen en af en toe een vallende ster (heldere nacht), de zon met gloed, trage stralen en lensvlekken, wolken die met de wind meedrijven (richting en snelheid van nu), regen in drie dieptes die schuin valt met de wind en opspat op de bovenrand van de kaarten, druppels op het glas die blijven hangen en met horten naar beneden lopen, sneeuw die op de kaarten blijft liggen, bliksem met een lichtflits, en mistbanken.
- **Waar het weer vandaan komt (`skyScene`):** bewolking en wind uit de meting (anders HARMONIE), regen uit de radar (anders het lopende uur), sneeuw, onweer en mist uit de omschrijving van het station of de weercode van het model.
- **Overzicht is glas (`.screen.sky`):** geen eigen achtergrond, witte tekst, kaarten die de lucht doorlaten (`backdrop-filter`). In het lichte en het donkere thema hetzelfde: de lucht bepaalt hier de kleuren. De andere pagina's zijn ongewijzigd; bij openen, terug en vegen blijft de lucht onder het Overzicht staan.
- **Zuinig:** de animatie loopt alleen zolang Overzicht in beeld is en de app zichtbaar; hooguit 2 beeldpunten per punt. Onder "verminder beweging" één stilstaand beeld. Bij hetzelfde weer verschuiven alleen de kleuren, zodat er bij verversen niets verspringt.
- **Uitproberen:** `?weer=` met `helder`, `nacht`, `avond`, `schemer`, `halfbewolkt`, `bewolkt`, `regen`, `bui`, `nachtregen`, `sneeuw`, `onweer`, `mist` of `storm` toont dat weer, wat het ook echt doet.
- Niet gemeten: de beeldsnelheid op een iPhone (het glas over een bewegende achtergrond is het zwaarste deel).
- Cache v29. Zelftests: 89 (uitgebreid: het canvas ligt onder de pagina, witte tekst op Overzicht in elk thema, luchtkleuren voor dag, regen en nacht).

## Versie 30: de lucht blijft achter elke pagina

Op verzoek van Ima: de achtergrond verdween zodra je iets opende.

- **Elke pagina is glas:** Regen, Per uur, de dagen, Wind en Info hebben geen eigen achtergrond meer; `render()` geeft het scherm op elke pagina `.sky`. Witte tekst, doorzichtige kaarten (ook `.hero` en `.stat`), het vlak van een grafiek half doorzichtig met eigen dag- en nachttinten. Het lichte thema bestaat daardoor alleen nog voor het locatieblad, de tooltip en de melding.
- **De lucht stapt terug achter een pagina met grafieken (`FX.dim`, `SKY_DIM`):** 40% donkerder (Info 50%), in een kwart seconde, zodat lijnen en cijfers leesbaar blijven; de druppels op het glas blijven ervoor. Regen spat en sneeuw ligt nu op de kaarten van elke pagina.
- **Overgangen:** de lucht blijft staan en alleen de inhoud beweegt. De nieuwe pagina schuift van rechts in, de vorige schuift 30% naar links en vervaagt helemaal (was: dimmen tot 60%); geen schaduwrand meer. Terug en terugvegen omgekeerd.
- `skyPalette` en `cloudGrey` lezen de kleuren nu van het scherm (`tokenStyle`), niet van de pagina als geheel.
- De animatie loopt nu op elke pagina zolang de app zichtbaar is.
- Cache v30. Zelftests: 89 (aangepast: de lucht blijft achter Wind, met witte tekst).

## Branch `ux/blad-van-onder`: een pagina als glazen blad van onder

Proefversie om te vergelijken met versie 30 op main (pagina's die van rechts inschuiven). Op verzoek van Ima, naar Apple Weer.

- **Blad:** elke pagina behalve Overzicht (`.screen.sheetpage`) is een blad van glas met ronde bovenhoeken en een greepje, dat van de onderrand omhoog komt (500 ms). Het blad vervaagt wat erachter ligt; de kaarten erop hebben daarom geen eigen vervaging meer.
- **Overzicht blijft erachter staan (`behindSync`, `.snap.behind`):** de kopie van het Overzicht blijft in beeld zolang er een blad open is, iets kleiner (93%) en gedimd, met de bovenkant zichtbaar boven het blad. Een blad op een blad (Info vanaf een dag) komt er op dezelfde manier overheen.
- **Sluiten:** "‹ Overzicht", of het blad omlaag slepen (vanaf elke plek, zolang het blad bovenaan staat): het volgt de vinger en het Overzicht komt mee naar voren; voorbij 28% van de hoogte of met een snelle veeg sluit het, anders veert het terug. Dit vervangt de veeg vanaf de linkerrand, en op een blad ook trekken-om-te-verversen (dat blijft op Overzicht).
- **Regen spat op de bovenrand van het blad** in plaats van op de kaarten.
- Cache v31 (op de branch `regen-v31-blad`). Zelftests: 89 (de veegtest is nu een test van het omlaag slepen).
- **QA-ronde (na feedback van Ima):**
  - Bij het omlaag slepen waren de sterren scherp door de kaarten van het Overzicht heen te zien, tot het blad beneden was. Oorzaak: het Overzicht werd gedimd met `opacity`, en een pagina die niet volledig dekkend is verliest de vervaging (`backdrop-filter`) van haar kaarten. Nu dimt een eigen laag tussen Overzicht en blad (`#scrim`); een pagina krijgt nooit meer `opacity` of `will-change: opacity`.
  - Het Overzicht verkleinde als kopie vanaf de bovenrand en als echte pagina vanuit het midden: een sprongetje bij het wisselen. Nu overal vanaf de bovenrand; de ronde hoeken van de kopie zijn weg (die verdwenen bij het wisselen ineens).
  - De plaatsnaam van het Overzicht werd door de bovenrand van het blad doormidden gesneden. De kop vervaagt nu bij het openen en komt met de vinger terug bij het slepen.
  - De lucht zelf wordt achter een blad niet meer apart gedimd (dat deed de dimlaag dubbel).
  - Regen blijft op de rand van het blad spatten terwijl het beweegt; Esc sluit een blad.

## Versie 31: het blad van onder is de keuze

Ima heeft de twee varianten naast elkaar gelegd en voor het blad gekozen: `ux/blad-van-onder` staat nu op main. De variant waarin pagina's van rechts inschuiven is bewaard op de branch `ux/van-rechts` (niet uitgerold). Cache v31.

## Versie 32: geen "‹ Overzicht" meer op een blad

Op verzoek van Ima: omlaag vegen is duidelijk genoeg, en de rij van de knop kost ruimte.

- **De rij "‹ Overzicht" is weg** op elk blad; de titel staat nu direct onder het greepje (ruim 30 px gewonnen).
- **De terugknop bestaat nog, als het greepje:** het streepje bovenaan het blad is de knop (`#backBtn`, 96 × 24 px met een raakvlak van 44 px). Een tik erop sluit het blad ook, zodat het met een muis, het toetsenbord en een schermlezer kan ("Terug naar Overzicht" als aria-label); Esc werkt ook. Icoon en woord worden niet getoond.
- Cache v32. Zelftests: 89 (ongewijzigd: de knop zit nog in de kop en zegt waarheen).

## Versie 33: volg mijn locatie, en altijd een plaatsnaam

Op verzoek van Ima: de plaats moest telkens met de hand worden aangepast.

- **Volg mijn locatie (`locate`, `hereStep`, `regen.follow`):** bovenaan het locatieblad. Staat het aan, dan vraagt de app je positie bij het openen en telkens als je naar de app terugkomt (hooguit eens per 2 minuten); een website kan je niet op de achtergrond volgen. Ben je 2 km of meer verplaatst, dan laadt het weer opnieuw; anders gebeurt er niets. Een plaats uit de zoeklijst zet het volgen uit. Achter de plaatsnaam op Overzicht staat dan een pijltje.
- **Coördinaten worden altijd een plaatsnaam (`placeName`):** in Nederland de woonplaats waar je in staat, van PDOK (de Locatieserver van het Kadaster, `type=woonplaats`); daarbuiten de stad of het dorp van BigDataCloud. Beide krijgen de positie afgerond op 3 decimalen (ongeveer 100 m). Lukt het niet, dan "Mijn locatie" en wordt de naam de volgende keer opnieuw gevraagd. Info zegt dit erbij.
- **Oude "Huidige locatie":** een plek die met de oude knop was opgeslagen (met coördinaten als naam) gaat vanaf nu volgen en krijgt een naam.
- De zelftests vragen je locatie niet.
- Cache v33. Zelftests: 90 (nieuw: plaatsnaam uit beide diensten, afronding, wanneer er opnieuw geladen wordt, pijltje en knop).

## Versie 34: het dagicoontje uit een bewolkingsscore, niet meer uit de mediaan

Op verzoek van Ima (16 november 2026): het dagicoontje in Overzicht moet zeggen hoe bewolkt de dag als geheel was. Alleen het dagicoontje verandert. De icoontjes per uur, het icoontje van nu en de kans onder het dagicoontje zijn ongewijzigd.

### De oude situatie (versie 19 tot en met 33)

- Alleen de lichte uren van de dag telden (`isLightHour`); elk uur kreeg zijn uuricoontje (`hourKind`, voor een ECMWF-lid `memberKind`).
- De dag kreeg de **mediaan** van die uren in de volgorde zonnig < half bewolkt < dunne bewolking < bewolkt < regen (`medianKind`). Bij een even aantal uren het gemiddelde van de twee middelste, halven naar boven.
- ECMWF-dagen: per lid dezelfde mediaan over de uren, daarna de mediaan over de dagicoontjes van de leden.

Wat daar mis mee was:

- **De mediaan kijkt alleen naar het middelste uur**, niet naar hoeveel bewolking er was. 5 uur zon en 4 uur bewolkt gaf een zon, terwijl bijna de halve dag dicht was.
- **Het gemiddelde van de twee middelste verzon een icoontje.** 5 uur zon en 5 uur bewolkt gaf dunne bewolking, net als 10 uur half bewolkt + 8 uur bewolkt + 2 uur regen. Dunne bewolking kwam die dag niet één keer voor.

### De nieuwe situatie (`dayKindOf`)

Stap 0 is ongewijzigd: alleen de lichte uren, elk met zijn uuricoontje. Daarna:

1. **Regen:** regent het in minstens de helft van de lichte uren, dan is de dag regen. Minder regenuren tellen verder mee als bewolkt.
2. **Bewolkingsscore:** elk uur krijgt een gewicht (`DAY_COVER`): zonnig 0%, half bewolkt 50%, dunne bewolking 75%, bewolkt 100%, regen 100%. De score is het gemiddelde over de lichte uren.
3. **Van score naar icoontje:** onder 25% zonnig (`DAY_SUNNY`), vanaf 65% bewolkt (`DAY_CLOUDY`), daartussen half bewolkt.
4. **Half bewolkt moet echt zijn voorgekomen:** alleen bij minstens 2 uur half bewolkt of dunne bewolking (`DAY_PARTLY_MIN`). Anders beslist de score tussen de twee uitersten: onder 50% zonnig, vanaf 50% bewolkt.
5. **Dunne bewolking:** is de uitkomst bewolkt en waren er meer uren dunne bewolking dan bewolkt en regen samen, dan wordt het dunne bewolking. Dunne bewolking kan niet meer als gemiddelde van twee andere icoontjes ontstaan.

**ECMWF-dagen:** per lid stap 0 tot en met 5 (`memberDay`). Over de leden wint nog steeds het middelste dagicoontje (`middleKind`); bij een even aantal leden het bewolktere van de twee middelste in plaats van hun gemiddelde. De score werkt dus alleen binnen een lid. Over de leden wordt niets opgeteld, omdat elk lid een dag is die echt zo kan verlopen; alle uren van alle leden op één hoop geeft een gemiddelde dag die in geen enkel lid voorkomt.

| Lichte uren | Score | Oud | Nieuw |
|---|---|---|---|
| 3 zon, 2 half, 2 bewolkt, 2 regen | 56% | half bewolkt | half bewolkt |
| 4 zon, 3 half, 3 bewolkt | 45% | half bewolkt | half bewolkt |
| 10 half, 8 bewolkt, 2 regen | 75% | dunne bewolking | **bewolkt** |
| 6 zon, 5 bewolkt | 45% | zonnig | zonnig (geen uur half bewolkt) |
| 5 zon, 4 bewolkt | 44% | zonnig | zonnig (geen uur half bewolkt) |
| 5 zon, 5 bewolkt | 50% | dunne bewolking | **bewolkt** |
| 3 zon, 1 half, 7 bewolkt | 68% | bewolkt | bewolkt |
| 7 zon, 1 half, 3 bewolkt | 32% | zonnig | zonnig (maar 1 uur half bewolkt) |
| 5 zon, 2 half, 4 bewolkt | 45% | half bewolkt | half bewolkt |
| 7 zon, 2 bewolkt (trekt laat dicht) | 22% | zonnig | zonnig |

### De keuzes, en waarom

- **Een score in plaats van de mediaan** (Ima): half bewolkt telt voor de helft, bewolkt en regen voor heel. Zo telt elk uur mee en niet alleen het middelste.
- **Vaste grenzen (25 en 65%).** 65% is zo gekozen dat een dag die voor twee derde dicht zit bewolkt heet; 25% zodat twee bewolkte uren op negen een zonnige dag niet half bewolkt maken (de regel uit versie 19 dat laat dichttrekken de dag zonnig houdt, blijft zo gelden).
- **Half bewolkt alleen als het is voorgekomen** (Ima: "6 zon en 5 bewolkt zou niet half bewolkt moeten geven"). Aanname van Claude, door Ima niet apart bevestigd: zo'n dag is zonnig, omdat de zon de meeste uren had.
- **Minstens 2 uur, niet 1.** Een eerdere versie van het voorstel koos het icoontje dat die dag voorkwam en het dichtst bij de score lag. Dan liet één uur half bewolkt de dag kantelen (3 zon, 1 half, 7 bewolkt gaf half bewolkt bij 68%), en de grenzen verschoven per dag. Verworpen.
- **Gelijke stand:** precies 50% zonder half bewolkte uren wordt bewolkt; bij een even aantal leden wint het bewolktere. De app belooft liever niet te snel zon.
- **Dunne bewolking als eigen stap, niet als punt op de schaal.** Het is een ander soort lucht (een sluier), geen tussenstand. Het gewicht van 75% (dicht, maar er komt zon door) telt alleen mee in de score.
- **Regen houdt zijn drempel** (minstens de helft van de lichte uren), vrijwel wat de mediaan deed.
- **Verstreken uren van vandaag blijven zoals ze waren:** Open-Meteo overschrijft ze bij elke modelrun met de run die op dat uur begon, dus het dagicoontje van vandaag schuift in de loop van de dag naar hoe de dag echt was (16 november: 's ochtends regen, 's avonds half bewolkt). Vastzetten op de laatste verwachting is overwogen en door Ima afgewezen: het icoontje van nu volgt ook de waarneming.

### Wat nog niet is opgelost of getoetst

- **De getallen zijn bedacht op voorbeelden**, niet getoetst op echte dagen: de grenzen 25 en 65%, het gewicht 75% voor dunne bewolking en het minimum van 2 uur.
- **Een paar uur zware regen op een verder zonnige dag** geeft nog steeds geen regenicoontje (4 uur regen en 5 uur zon: zonnig). De kans onder het icoontje moet dat blijven vertellen.
- **Het middelste lid is niet het vaakst voorkomende.** Op een verdeelde dag (zaterdag 21 november: 23 leden zon of half bewolkt, 18 regen, 9 bewolkt) wint bewolkt omdat het tussen de kampen in ligt.
- **Alle lichte uren tellen even zwaar**, ook het uur vlak na zonsopkomst.
- Het uuricoontje van een ECMWF-dagpagina is nog de mediaan over de leden, met het gemiddelde bij een even aantal (`medianKind`, `ecmwfHours`).

De week van 16 november 2026 voor Amsterdam, oud tegen nieuw: alleen zaterdag veranderde (half bewolkt werd bewolkt); vandaag, morgen en de vier andere ECMWF-dagen hielden hun icoontje.

- Info legt de nieuwe regel uit bij "weerbeeld van een dag".
- Cache v34. Zelftests: 91 (nieuw: de dagregel met alle voorbeelden hierboven, de grenzen, regen, dunne bewolking en het middelste lid; de mediaantest heet nu naar het ECMWF-uuricoon).

## Branch `ux/scrub-balkje-hoger` (versie 35): de tegel bovenaan is de uitlezing van de grafiek

Feedback uit de testweek (opname van 19 november 2026, backlog in de vault): het witte balkje met tijd en waarde dat verschijnt als je over een grafiek veegt, valt over de titel van de grafiek, en op een dagpagina over de weericoontjes.

### De oude situatie

Een zwevend balkje (`#tooltip`) stond 12 px boven het punt dat je aanwees (de top van de staaf of de stip op de lijn), en eronder als het daar niet paste. Bij een hoge lijn of staaf lag het over de icoontjes boven de grafiek en over de titel van de kaart.

### De nieuwe situatie

Er is geen zwevend balkje meer zolang de tegel bovenaan de pagina in beeld is. De tegel zelf (`.hero`: op een dagpagina "Vrijdag 20 november · 4° tot 7° · bewolkt") wordt de uitlezing van het moment onder je vinger, zoals de kop van een grafiek in Apple Weer.

- **Zelfde plek, zelfde drie regels:** label, grote waarde en hintregel, met het icoontje op dezelfde plaats. De tegel houdt zijn grootte; er verspringt niets.
- **Dagpagina's en Per uur (`readout` in `renderOverview`):** "Vrijdag 12:00", groot "6°" met het weer in een woord erachter ("dunne bewolking", iets kleiner zodat het op een telefoon past), en het icoontje van dat uur. Eronder de regen van dat uur ("droog" of "0,6 mm regen") en de zon ("zon 18° boven de horizon", in schemer of nacht alleen dat woord). Voor een uur van vandaag dat voorbij is staat er "verwacht, niet gemeten" in plaats van de zon. De temperatuur- en de neerslaggrafiek geven dezelfde uitlezing: het gaat om het uur, niet om welke grafiek je aanraakt.
- **ECMWF-dagen (`renderEnsDay`):** hetzelfde, met op de hintregel de band van 8 van de 10 berekeningen ("3 tot 6° · 0,0 tot 0,3 mm regen").
- **Wind:** "Vrijdag 03:00 · 13 km/u · 3 Bft uit OZO · stoten 27 km/u", in de woorden die de tegel ook voor nu gebruikt.
- **Regen (en elke grafiek zonder eigen `readout`):** wat het balkje zou zeggen (`readoutFromTip`): de tijd als label, de eerste waarde groot, de rest op de hintregel; het eigen icoon van de tegel blijft staan.
- **Overgang (app.css, `.hero .live`, `.hero.scrub`):** de uitlezing is een tweede laag over de tegel. Bij het aanraken tilt de inhoud van de tegel 5 px op en vervaagt, terwijl de uitlezing van net eronder op zijn plaats komt (150 ms); bij het loslaten andersom en iets trager (220 ms), 1,8 seconde nadat je loslaat, zoals de stippellijn. Tijdens het vegen verandert de tekst direct, zonder animatie, met cijfers van vaste breedte zodat ze niet trillen. Het icoontje wordt alleen opnieuw getekend als het weer verandert. Bij "minder beweging" op het toestel wisselt het zonder animatie.
- **Tegel niet in beeld** (weggescrold, of een grafiek zonder tegel): dan toch het balkje, nu 6 px boven de bovenrand van de kaart (`TIP_GAP`) in plaats van over titel en icoontjes; zonder ruimte daar de oude plek.

### De keuzes, en waarom

- **De tegel als uitlezing, niet een balkje op een betere plek** (Ima, na een eerste versie met het balkje boven de kaart): elk zwevend balkje dekt iets af; de tegel staat er al, is groot genoeg en staat niet onder je vinger.
- **Eén uitlezing per uur op een dagpagina**, niet per grafiek: icoon, temperatuur, weer en regen horen bij elkaar.
- **Regels worden nooit afgebroken naar een tweede regel**, anders zou de tegel onder je vinger van hoogte veranderen. Daarom is de regel over de zon ingekort ("dag · zon 17° boven de horizon" werd "zon 17° boven de horizon", 's nachts "nacht") en staat het minst belangrijke achteraan; op een heel smal scherm valt dat als eerste weg.
- **Op Wind is de band van het ensemble uit de uitlezing weggelaten** ("8 van de 10: 20 tot 30 km/u"); die staat als band in de grafiek. Op Regen is de regel over de zon weggelaten.
- **Geen "-0°":** de uitlezing rondt af op hele graden zonder min-nul (`wholeDeg`).

### Wat nog niet is nagekeken

- De overgang is op de computer niet bewegend bekeken (het voorbeeldvenster stond verborgen en tekent dan geen animaties); begin- en eindstand, de teksten op alle pagina's en de hoogte van de tegel zijn wel gecontroleerd. Op een echte telefoon is het nog niet geprobeerd.

- Info noemt de tegel bij "Sleep met één vinger over een grafiek".
- Cache v35. Zelftests: 93 (nieuw: de tegel als uitlezing met eigen en met algemene uitlezing, loslaten, terugval op het balkje; het balkje boven de kaart).

## Versie 36: het weer voor waar je staat, niet voor een plek tot 2 km terug

Op verzoek van Ima (21 november 2026): de regenverwachting, en eigenlijk elke verwachting, moet altijd voor de huidige coördinaten gelden en niet voor de dichtstbijzijnde stad.

### De oude situatie (versie 33)

- Met "Volg mijn locatie" aan rekende de app al met je echte coördinaten; de plaatsnaam (PDOK of BigDataCloud) is alleen een etiket. Er werd nooit naar het centrum van een plaats omgerekend.
- Maar het weer werd pas opnieuw geladen als je **2 km of meer** was verplaatst (`HERE_MOVE_KM`). Tot die tijd gold het voor de oude plek.
- Buienradar kreeg de positie op **2 decimalen** (ongeveer 1 km); Open-Meteo op 4 (ongeveer 10 m).
- De positie werd op de snelle, grove manier gevraagd (wifi en zendmasten), niet met gps.

### De nieuwe situatie

- **Opnieuw laden vanaf 300 m** (`HERE_MOVE_KM = 0.3`). Gecontroleerd bij het openen en telkens als je naar de app terugkomt, hooguit eens per 2 minuten (ongewijzigd).
- **Buienradar krijgt 3 decimalen** (ongeveer 100 m), zoals de diensten voor de plaatsnaam.
- **De positie wordt zo nauwkeurig mogelijk gevraagd** (`enableHighAccuracy`); lukt dat niet binnen 10 seconden (binnenshuis), dan nog één keer op de grove manier.
- **Een onnauwkeurige positie telt pas als je verder weg bent dan ze onzeker is** (`hereStep` met de nauwkeurigheid die de telefoon meldt), en vanaf 2 km altijd (`HERE_COARSE_KM`). Zo laadt de app niet opnieuw op het verspringen van een grove positie.
- De privacytekst onder Info noemt nu ook dat je positie naar Buienradar en Open-Meteo gaat, en met welke afronding.

### De keuzes, en waarom

- **300 m en niet kleiner:** de radar heeft vakjes van ongeveer 1 km en HARMONIE van 2 km. Fijner dan dit verandert de verwachting niet, en een kleinere stap laadt opnieuw op het verspringen van de positie binnenshuis.
- **Een gekozen plaats blijft het centrum van die plaats.** Wie een plaats uit de zoeklijst kiest (of de standaardplaats Amsterdam houdt), wil het weer daar; alleen "Volg mijn locatie" gebruikt je eigen coördinaten. Volgen staat niet vanzelf aan: de app vraagt je locatie pas als je erom vraagt.
- **Tegen audit F12 in:** die raadde aan coördinaten op 2 decimalen af te ronden voor de privacy. Ima kiest hier voor nauwkeurigheid; de privacytekst zegt eerlijk wat er verstuurd wordt.

### Wat nog niet is nagekeken

- Op een echte telefoon is niet geprobeerd hoe lang de nauwkeurige positie duurt en of het vaker opnieuw laden stoort tijdens het fietsen of lopen.
- De verstreken uren van vandaag komen nog steeds alleen uit het model, zonder radar (21 november: model 0,3 mm, gemeten op Schiphol 1,9 mm; de regen die de radar overdag liet zien, verdween uit de dag zodra het uur voorbij was). Dat wacht op de eigen backend met het radararchief van het KNMI.

- Cache v36. Zelftests: 93 (de locatietest uitgebreid: 300 m, onnauwkeurige posities, radar op 3 decimalen).

## Versie 37: sluierbewolking, per uur en per dag

Op verzoek van Ima (21 november 2026): het dagicoontje van versie 34 werkt goed, behalve op dagen met een sluier. De onderbouwing staat in `verificatie/iconen.md`, sectie "Sluierdagen": de check van 3 t/m 18 november 2026 tegen de waarnemingen op Schiphol en de satelliet.

### De oude situatie (versie 20 tot en met 36)

- **Per uur** (`forecastKind`): onder 30% bewolking zonnig, 30 tot 70% half bewolkt. Vanaf 70% besliste de zon die doorkwam (`THIN_SUN = [0.60, 0.85]`): 85% of meer half bewolkt, 60 tot 85% dunne bewolking, minder bewolkt. Alleen bij lage zon en 's nachts keek de app naar de lagen (alleen hoge bewolking van 70% of meer was dunne bewolking).
- **Per dag** (`dayKindOf`, versie 34): dunne bewolking telde voor 75% in de score, en een dag werd pas dunne bewolking bij een score van 65% of meer en meer dunne uren dan bewolkte en regenuren.

Wat daar mis mee was:

- **HARMONIE laat de zon vrijwel ongehinderd door een sluier schijnen.** Op 10 en 14 november gaf het model 75 tot 94% hoge bewolking met 94 tot 102% van de zon van een heldere hemel. De app maakte daar half bewolkt van, of zonnig als de sluier onder de 30% bleef.
- **Een sluier van 30 tot 70% heette altijd half bewolkt.** Op 4 november zag de waarnemer zes uur lang een gesloten dunne lucht; het model had 46 tot 78% hoge bewolking en de app gaf twee van die zes uren dunne bewolking.
- **Een dag met zes uur sluier en drie uur zon of half bewolkt haalde de 65% niet** (61%) en werd half bewolkt.

### De nieuwe situatie

Per uur, in deze volgorde:

1. 0,1 mm of meer: regen (ongewijzigd).
2. Minder dan 30% bewolking: zonnig (ongewijzigd).
3. **Sluier (nieuw):** lage en middelbare bewolking elk onder 30%, hoge bewolking 40% of meer (`VEIL_HIGH`) en minstens 60% van de zon van een heldere hemel (`VEIL_SUN`), of een zon die te laag staat om dat te zeggen: dunne bewolking.
4. 30 tot 70% bewolking: half bewolkt (ongewijzigd).
5. 70% of meer: de zon die doorkomt, met **`THIN_SUN = [0.70, 0.90]`**: 90% of meer half bewolkt, 70 tot 90% dunne bewolking, minder bewolkt.
6. 70% of meer bij een lage zon of 's nachts: bewolkt. De oude uitzondering voor alleen hoge bewolking valt nu onder stap 3.

Per dag (`dayKindOf`):

- **Dunne bewolking telt voor 50%** in de score (`DAY_COVER.thin`, was 75%).
- **Bij een score van 25 tot 65%: dunne bewolking in minstens de helft van de lichte uren maakt de dag dunne bewolking.** Anders als in versie 34.
- **Bij een score van 65% of meer: dunne bewolking alleen bij minstens twee keer zoveel dunne uren als bewolkte en regenuren samen** (`DAY_THIN_OVER`, was: meer dunne uren).

De regels gelden ook voor elk lid van het ECMWF-ensemble (`memberKind`, `memberDay`).

### Wat het oplevert op de 16 dagen van de check

Nagerekend met de HARMONIE-uren van 2 t/m 19 november en de formules van de app. Een dag telt als goed als het dagicoontje gelijk is aan wat de waargenomen uren met dezelfde dagregel geven; 4 en 14 november waren zo dunne bewolking.

| | Uren goed (van 133) | Dagen goed (van 16) | Sluierdagen 4, 6, 7, 10 en 14 nov |
|---|---|---|---|
| Versie 36 | 60 | 9 | 3 van 5 |
| Versie 37 | 77 | 11 | 5 van 5 |

- De sluierregel verandert op de elf andere dagen geen enkel uur.
- De vijf dagen die fout blijven: op 3, 8, 12 en 16 november miste HARMONIE een dicht wolkendek, en 17 november was een regendag die de maat als bewolkt telt.

### De keuzes, en waarom

- **De lagen beslissen, niet de zon** (stap 3). De straling van het model is onder een dunne sluier niet van een heldere hemel te onderscheiden; alleen dat het model uitsluitend hoge bewolking ziet, verraadt de sluier.
- **Ondergrens 0,70 voor al het andere.** De twee sluieruren tussen 0,60 en 0,70 hadden alleen hoge bewolking en vallen nu onder de sluierregel; de vijf bewolkte uren in die band hadden lage of middelbare bewolking.
- **50% voor een sluieruur.** Onder een sluier schijnt vaak de volle zon; zo'n uur is even open als een half bewolkt uur. Met 75% werd een heldere dag met een sluier in de middag (6 november) half bewolkt.
- **Twee keer zoveel dunne als bewolkte uren.** Op 7 november gaf het model 5 uur sluier en 4 uur bewolkt, terwijl de dag bewolkt was. Dit draait een keuze van versie 34 om (5 dun + 4 bewolkt was dunne bewolking).

### Wat nog niet is opgelost of getoetst

- **De getallen zijn afgesteld op vijf sluierdagen, en de marges zijn smal.** De grens voor hoge bewolking werkt van 36 tot 46%, de zon-eis alleen tussen 0,594 en 0,637, en elk onderdeel van de dagregel is voor precies één van de vijf dagen nodig. Nieuwe sluierdagen kunnen anders uitvallen; de dagelijkse taak `regen-iconen-check` blijft het volgen.
- **Voor het ECMWF-ensemble is niets getoetst:** de ensemble-API bewaart maar een paar dagen. In de week van 21 november veranderden drie van de acht dagicoontjes (zondag en woensdag van half bewolkt naar dunne bewolking, vrijdag van dunne bewolking naar bewolkt).
- **'s Nachts** wordt alleen hoge bewolking van 40 tot 70% nu ook dunne bewolking (was half bewolkt). Dat volgt uit dezelfde regel, maar is niet tegen waarnemingen gelegd.
- **Een dag springt van zonnig naar dunne bewolking** zonder half bewolkt ertussen: 5 uur zon en 4 uur sluier is zonnig (22%), 4 uur zon en 5 uur sluier dunne bewolking.

- Info legt de sluierregel uit bij "weerbeeld" en "weerbeeld van een dag".
- Cache v37. Zelftests: 93 (de icoontest en de dagtest uitgebreid met de uren en dagen van de check).

## Versie 38: het icoontje van nu regent alleen als de radar regent

Het icoontje van nu (tegel, eerste cel van de uurstrook, Per uur) gaf soms regen terwijl de radar droog was, bijvoorbeeld op 29 november om 16:42 na een bui rond 16:00. De regen van eerder in het uur telde al niet meer mee (de radar telt voor het lopende uur alleen vanaf nu). De oorzaak was de omschrijving van het dichtstbijzijnde meetstation: stond daar "regen" of "bui" in, dan won die van de radar. Zo'n meting mag tot een uur oud zijn, het station kan kilometers verderop staan, en de omschrijving gaat soms over de afgelopen periode.

- **De radar beslist over regen** zodra die een blokje van 5 minuten voor dit moment heeft (`radarNow`): regen bij 0,1 mm/u of meer, anders droog. Dat is dezelfde regel als "Nu regen" in de regenbalk, dus icoontje en balk zeggen altijd hetzelfde. Het icoontje verandert binnen het uur mee, want de app haalt elke 5 minuten nieuwe radar op.
- **Regen later in het uur maakt het nu niet meer nat.** Voorheen gaf regen die de radar om 16:55 verwachtte om 16:42 al een regenicoontje.
- **Droog volgens de radar** houdt de bewolking uit de stations (zon rondom of omschrijving zonder regen); valt er niets anders te zeggen, dan bewolkt.
- **Zonder radar** (ophalen mislukt, verouderd) blijft het zoals het was: de omschrijving van het station of het lopende uur.
- Het tafereel achter Overzicht en de zin bovenaan volgen dezelfde `nowKind`. Info zegt bij "weerbeeld van nu" dat de radar over regen beslist.
- Cache v38. Zelftests: één test erbij (zes gevallen, waaronder 29 november 16:42).

## Versie 39 (branch `mist`): mist

Op verzoek van Ima (30 november 2026): de nacht van 29 op 30 november en de ochtend erna waren mistig, en de app liet dat nergens zien. Mist viel onder bewolkt, ook als het station "mist" meldde; alleen de levende lucht achter Overzicht kon mist tonen.

### Wat de data liet zien (Amsterdam)

| Bron | Mist (zicht onder 1 km) | Zicht |
|---|---|---|
| Schiphol, gemeten (METAR) | 29 nov 18:00 tot 30 nov 09:25, daarna nevel tot 12:00 | 250 tot 600 m |
| HARMONIE, een dag vooraf | 17:00 tot 13:00 | 80 tot 160 m |
| HARMONIE, laatste run | 20:00 tot 11:00 (05:00 één uur 2,3 km) | 80 tot 220 m |
| ICON-D2, laatste run | 19:00 tot 12:00 | 100 tot 960 m |

HARMONIE zag de mist een dag vooraf al, met het begin een uur te vroeg en het optrekken drie uur te laat. Het zicht in het model is te laag om "dichte mist" op te baseren.

### De nieuwe situatie

- **Zicht erbij:** `visibility` zit in de bestaande Open-Meteo-aanroep (`VARS`). Per uur het middelste zicht van het uur en de uren ervoor en erna (`medianAt`): dat haalt het uur van 2,3 km om 05:00 weg en houdt het begin en einde van de mist op hun plek.
- **Per uur** (`forecastKind`): na regen, vóór al het andere: zicht onder 1 km (`FOG_VIS`) is **mist** (`fog`). Icoontje: vier mistbanen zonder zon of maan; bij zonsopkomst en -ondergang een bleke zon achter drie banen.
- **Per dag** (`dayKindOf`): een mistuur telt als bewolkt (`DAY_COVER.fog = 1`, ook in de sluierregel). Het dagicoontje blijft dus de lucht; de mist wordt apart genoemd (`fogParts`, `fogWords`): per dagdeel (nacht, ochtend, middag, avond) met minstens twee misturen (`FOG_PART_MIN`), over alle 24 uur, want mist ontstaat 's nachts. Dat staat in de tegel van een dag ("overdag droog · mist in de nacht en ochtend") en in het aria-label van de weekrij. Alleen voor de dagen van HARMONIE; het ECMWF-ensemble heeft geen zicht.
- **De zin bovenaan Overzicht:** in mist het gemeten zicht ("Mist, zicht 400 m."); anders mist die het model binnen 12 uur ziet (`fogAhead`, "Bewolkt en droog, vanavond mist.") en mist van morgen voor het weer van morgen ("Vannacht en morgenochtend mist, morgen bewolkt tot 7°.").
- **Nu** (`nowKind`): na de radar beslist het **gemeten zicht** van het dichtstbijzijnde station binnen 30 km dat zicht meet (`obsVis`, `OBS_VIS_KM`; IJmuiden en Wijk aan Zee meten het niet). Onder 1 km mist, onder 200 m **dichte mist** (`DENSE_FOG`, de grens van de KNMI-waarschuwing; `kindWord`). Een gemeten zicht van 1 km of meer is geen mist, ook als de omschrijving of het model dat zegt. Zonder zichtmeting in de buurt: de omschrijving ("mist"; "nevel" blijft bewolkt), dan het model. Per uur en de tooltip van de zin noemen het zicht en het station.
- **Grafieken:** de mist staat in de icoontjes boven de grafiek en in de uitlezing bij het scrubben ("mist"), niet in de achtergrond. Een melkwitte lucht bij mist (ook met een zachte overgang over twee uur) en een voorstel met een gouden zonlicht-waas die grijs werd onder bewolking en wit in mist zijn geprobeerd; Ima vond de grafiek daarmee te onduidelijk.
- **Achtergrond van de grafiek: alleen de zon.** Dag, schemer en nacht zoals voorheen, de nacht ongewijzigd, met overdag een **rustige, warm grijze daglucht** (`--sky-day-chart: #8a836d` in het glasthema, via `chartSkyPalette`; de kop van Overzicht houdt `--sky-day`). Geprobeerd en te druk bevonden: felgoud (`#e2bd62`), zacht goud (`#b8a272`, de band van 8 van de 10 om de temperatuurlijn viel er overdag tegen weg) en een gele gloed als aparte laag (die de dag lichtgrijs maakte). Deze laat de dag net zien en houdt de band en de lijn goed leesbaar. **Bewolking maakt de daglucht niet meer grijs** (dat deed ze sinds versie 5, ook op de ECMWF-dagen met de mediane bedekking); het weer staat in de icoontjes. De kop van Overzicht (`skyNow`) kleurt nog wel mee met de bewolking.
- **Levende lucht:** mist volgt nu `nowKind`, niet meer de omschrijving of de weercode van het model los.
- Info legt mist uit bij "weerbeeld", "weerbeeld van een dag" en "weerbeeld van nu", en zegt bij de achtergrond van de grafiek dat die alleen de zon volgt.
- Cache v39. Zelftests: vijf erbij (per uur met de HARMONIE-uren van 29–30 november, woorden en icoontje, dag en zin, tegel uit het gemeten zicht, grafieklucht met gloed en zonder mist).

### De keuzes, en waarom

- **1 km** is de meteorologische grens van mist; daarboven is het nevel.
- **Het model zegt alleen óf het mist**, de meting hoe dicht. In deze nacht zat HARMONIE op 100 m waar Schiphol 250 tot 600 m mat.
- **Mist telt als bewolkt in het dagicoontje**, zodat een ochtend mist met een zonnige middag een zonnige dag blijft (met "mist in de ochtend" erbij) en een bewolkte dag niet verdwijnt achter vier uur mist.

### Wat nog niet is opgelost of getoetst

- **Eén mistnacht.** De grens van 1 km in het model, het middelste zicht over drie uur en de twee uur per dagdeel zijn op 29–30 november gezet. Het model trok de mist toen drie uur te laat op; of dat vaker zo is, moet een check per dag naast Schiphol uitwijzen (voorstel: `verificatie/mist.md`, zoals de iconen-check).
- **Mist boven een heldere hemel** (stralingsmist) is nog niet voorgekomen; die geeft overdag in de stations veel zon en in het model misschien weinig bewolking.
- **Een station binnen 30 km** kan in de mist staan terwijl het hier helder is, of andersom.

## Versie 40: het huis op orde (stap 1 van het stappenplan naar de backend)

Op verzoek van Ima (30 november 2026), als eerste stap richting backend en app-winkel (audit F15, F16, F17).

- **Vaste map.** De code staat in `C:\Users\ImaMeijer\Code\regen` in plaats van in `AppData\Local\Temp\regen-site`, die Windows mocht opruimen. De drie geplande taken (iconen, aanlooptijd, mist) schrijven hun logboek nu daar.
- **Tags.** Elke versie heeft een tag: `v1` tot en met `v39` achteraf (de laatste commit met "cache vNN" op `main`; versie 28 heeft nooit op `main` gestaan), daarna automatisch.
- **LICENSE:** alle rechten voorbehouden. De code is openbaar in te zien, niet om te hergebruiken; de web-app mag iedereen gebruiken.
- **Zelftests in een eigen bestand.** `tests.js` (ruim 1100 regels) wordt alleen geladen met `?test=1`; `app.js` krijgt een kleine lader die de interne functies meegeeft. `app.js` gaat van 330 naar 233 kB.
- **Tests als poort.** GitHub Actions draait de zelftests bij elke push in headless Chrome, zonder netwerk naar buiten en in Nederlandse tijd; `main` gaat pas live als ze allemaal slagen. GitHub Pages publiceert sindsdien via Actions in plaats van rechtstreeks vanaf de branch. De cachenaam krijgt bij het publiceren de commitcode erbij.
- **Dode code weg:** `compareRain` met `COMPARE_HOURS` en zijn zeven tests, `ensembleCard`, `horizonFoot`, `ensFoot`, `state.rainModel` en AROME in `MODELS` (werd sinds versie 13 niet meer opgevraagd). ICON-D2 blijft: de temperatuur komt daarvandaan. De test van afgeleide bewolking gebruikt nu ICON-D2 zonder `cloud_cover`.
- Cache v40. Zelftests: 92 (min de zeven van `compareRain`; drie AROME-tests herschreven naar ICON-D2).

## Versie 41: de backend, fase 1 (radar, metingen en waarschuwingen van het KNMI)

Op verzoek van Ima (30 november 2026), stap 2 fase 1 van het stappenplan. Besluiten: gratis app, Capacitor, een kleine VPS in de EU; eerst radar, metingen en waarschuwingen via het KNMI, de modellen later.

- **Backend** in `backend/` (Python): leest de KNMI-radarverwachting (`radar_forecast`), de 10-minutenmetingen en de waarschuwingen, en geeft per plek één JSON (`/v1/point`). Alles in UTC (F14). Nieuwe bestanden komen via de MQTT-meldingen van het KNMI; de sleutel blijft op de server. Details en het JSON-formaat in `backend/README.md`.
- **De app** gebruikt de backend alleen met `?api=<adres>`, en alleen voor adressen op deze computer of het thuisnetwerk (zodat een link je locatie niet naar een vreemde server kan sturen). Eén verzoek geeft radar, meting en waarschuwingen (`parsePoint`); de app splitst het, zodat de rest van de app zijn gewone bronnen ziet. Zonder de parameter blijft alles bij Buienradar, tot de server live staat.
- **Waarschuwingen** (F24): met de backend staan ze bovenaan Overzicht als kaart per waarschuwing (`warnBlock`): kleur, wat en wanneer; open met de tekst en het advies van het KNMI. Info heeft er een vraag over; zonder backend verwijst die naar knmi.nl.
- **Metingen tot 25 km** (F9, `OBS_MAX_KM`): verder weg telt een station niet meer als meting en zegt de tegel "verwacht". Dat geldt ook met Buienradar. Stations op zee laat de backend weg.
- Vergeleken met Buienradar op 30 november 17:40: temperatuur, vocht, luchtdruk, wind, zicht en zonnekracht zijn dezelfde KNMI-metingen; de gevoelstemperatuur van de backend wijkt hooguit 0,1 °C af. De omschrijving verschilt soms (KNMI "Nevel", Buienradar "Zwaar bewolkt") maar geeft hetzelfde icoontje. Of de radar bij een bui op dezelfde minuut valt is nog niet getoetst (het was droog): `backend/tools/vergelijk_buienradar.py`.
- Cache v41. Zelftests: 96 (vier erbij: de schakelaar, het antwoord van de server, de grens van 25 km, de waarschuwingskaart; Info telt nu vijftien vragen). Backend: 37 tests, ook in GitHub Actions.

## Versie 42: de app gebruikt de eigen server

Op verzoek van Ima (1 december 2026), nu de backend live staat op `https://api.regenapp.nl` (Netcup VPS met Cloudflare Tunnel, zie `backend/README.md`).

- **Radar, metingen en waarschuwingen komen standaard van de eigen server** (`API_PROD`), dus van het KNMI. Buienradar wordt niet meer opgevraagd. `?api=<adres>` wijst naar een testserver (alleen op deze computer of het thuisnetwerk); `?api=uit` gaat terug naar Buienradar, om te vergelijken.
- **Privacy:** Info zegt nu dat je positie, afgerond op ongeveer 100 meter, naar de eigen server gaat (via Cloudflare), en dat die hem niet bewaart. De server houdt daarom geen toegangslog bij (`access_log=False`): een opvraag bevat de positie.
- **Info** noemt de KNMI-bronnen, met een regel Waarschuwingen in de brontabel en de vraag over waarschuwingen. Zonder server (alleen met `?api=uit`) blijft de oude tekst.
- **Eerste vergelijking met Buienradar tijdens regen** (1 december, 21:50, Amsterdam, lichte regen): het eerste uur dezelfde natte vakjes en ongeveer dezelfde hoeveelheid (KNMI 0,12–0,48, Buienradar 0,29–0,49 mm/u). Daarna laat de KNMI-verwachting (pySTEPS) de lichte regen uitdoven vanaf ongeveer 45 minuten vooruit, terwijl Buienradar hem tot het eind van de 2 uur vasthoudt. De KNMI-waarden gaan in stappen van 0,12 mm/u (0,01 mm per 5 minuten), dus heel lichte motregen valt weg. Wie gelijk had, moet een toets tegen de gemeten radar uitwijzen.
- Cache v42. Zelftests: 96 (de schakelaar test ook de standaard; de brontabel telt zeven regels met de eigen server).

## Versie 43: het verstreken deel van vandaag is gemeten (fase 2, stap 1)

Fase 2, stap 1 van het backend-stappenplan (3 december 2026). De server bewaart nu de metingen (zie "Metingen bewaren" in `backend/README.md`) en stuurt in `/v1/point` een blok `past` mee: per heel uur (UTC) de gemeten KNMI-radar op de plek en per station binnen 40 km zijn uurwaarden. Keuzes van Ima: vóór nu alles gemeten; vandaag telt de metingen plus de verwachting; de stationsmetingen blijven voor altijd bewaard.

- **`parsePast`** kiest per uur met de regels van nu: temperatuur en wind van één station voor de hele dag (het dichtstbijzijnde binnen 25 km dat een temperatuur mat, zodat de lijn niet tussen stations springt), het zicht van het dichtstbijzijnde station binnen 30 km, het weerbeeld overdag uit de zon van de stations binnen 40 km (dichterbij zwaarder, als de tegel van nu) en 's nachts uit de bewolking die het dichtstbijzijnde station meet (okta), de regen uit de radar op de plek.
- **`applyMeasured`** zet die metingen per uur en per waarde in de plaats van de modeluren van vandaag (`forecast.past`). Wat niet gemeten is, blijft het model. Een gemeten temperatuur krijgt `r.obs` (station en afstand), een gemeten regenstaaf `iv.measured`. Het weerbeeld van een gemeten uur volgt uit dezelfde `forecastKind`: overdag met de gemeten zon en zonder modelbewolking, 's nachts met de gemeten bewolking; mist uit het gemeten zicht. Daarna wordt vandaag in de weeklijst opnieuw geteld uit de gemeten uren plus de verwachting.
- **Vandaag x° tot y°** telt voor de gemeten uren ook de laagste en hoogste temperatuur van de 10-minutenmetingen (`tn`, `tx`), dus de echte uitersten en niet alleen de hele uren (`buildDays`).
- **Dagpagina van vandaag:** de uitlezing zegt "gemeten · Schiphol" voor een gemeten uur en "verwacht, niet gemeten" voor een uur zonder meting (met "regen verwacht" of "temperatuur verwacht" als maar één van de twee gemeten is). De tooltip van de temperatuur zegt hetzelfde, die van de regenstaaf "gemeten (radar)".
- **Info:** de vraag "Is wat voorbij is gemeten?" en de regel "Vandaag tot nu" in de brontabel; de uitleg van de dagpagina zegt dat de uren vóór nu gemeten zijn. Met `?api=uit` blijft alles zoals het was (geen `past`, dus het model).
- Getest tegen een lokale server met echte KNMI-data (3 december, motregen in Amsterdam): de staven van 9 tot 13 uur komen uit de radar (0,54, 0,32, 0,28 en 0,0 mm), de lijn uit Schiphol (7,7 tot 7,9°). Let op: de radar geeft motregen onder 0,12 mm/u als droog, terwijl het station "lichte regen" meldt.
- Cache v43. Zelftests: 98 (twee nieuwe: `parsePast` en `applyMeasured`; Info telt zestien vragen en acht bronnen met de eigen server).

## Versie 44: zoeken via PDOK (fase 2, stap 5)

Fase 2, punt 5 van het backend-stappenplan (3 december 2026).

- **Zoeken** gaat via de PDOK Locatieserver (Kadaster, gratis en zonder sleutel), net als de plaatsnaam bij je positie al deed, in plaats van via Open-Meteo. Alleen woonplaatsen in Nederland: "Bergen" geeft nu Bergen L, Bergen (NH), Bergen aan Zee en Bergen op Zoom bovenaan (audit F27). Woonplaatsen die meekomen omdat hun gemeente zo heet, krijgen de gemeente erbij ("Schoorl · gemeente Bergen (NH) · Noord-Holland"). België valt weg.
- **BigDataCloud is weg:** buiten Nederland krijgt je positie geen plaatsnaam meer ("Mijn locatie"). De privacytekst zegt dat ook wat je intypt naar PDOK gaat.
- Cache v44. Zelftests: 99 (een nieuwe voor `placesFromPdok`; de test van BigDataCloud is weg).

## Versie 45: eigen modellen als testmodus (fase 2, stap 2 en 3)

Fase 2, punten 2 en 3 van het backend-stappenplan (3 december 2026). De server verwerkt HARMONIE en het HARMONIE-ensemble nu zelf (zie "Modellen" in `backend/README.md`). Afspraak met Ima: de app gebruikt ze alleen met `?modellen=server`, zodat zij ze naast de gewone stand kan leggen; pas na haar akkoord worden ze de standaard en gaat Open-Meteo eruit.

- **`?modellen=server`** haalt de verwachting per uur en de kans en band van `api.regenapp.nl/v1/forecast` en `/v1/ensemble`, in de vorm van Open-Meteo, dus `parseForecast` en `parseEnsemble` lezen het zoals het is. De tijden zijn UTC (F14). `?modellen=openmeteo` zet het terug; de keuze wordt in de browser onthouden (`regen.modellen`). Zonder eigen server (`?api=uit`) altijd Open-Meteo.
- **De temperatuur komt dan uit HARMONIE** (ICON-D2 doet niet mee), en **de kans en de band uit het HARMONIE-ensemble**: de laatste 6 uurbestanden samen, 30 leden plus de controle, ±57 uur vooruit. Lijn, band en kans komen zo uit één model (F2). Het zekerheidswoord van een dag hoort nu bij de HARMONIE-lijn.
- **De voorbije uren** van vandaag komen uit de runs van die uren (de verwachting zoals die toen was), en worden daarna door de metingen vervangen (versie 43). In het ensemble is de regen van de voorbije uren de gemeten radar, voor alle leden gelijk: de kans op regen voor vandaag telt wat er al viel.
- **Zichtbaar:** onder de plaatsnaam staat "eigen modellen", bovenaan Info een kaart "Testmodus: eigen modellen", en de brontabel noemt HARMONIE en het HARMONIE-ensemble. De rest van Info beschrijft nog de gewone stand; die teksten gaan om bij het omzetten.
- Dag 3 tot en met 7 komen in deze versie nog van Open-Meteo (ECMWF-ensemble).
- Een zelftest van de tegel van nu hing af van de echte radar als de pagina die al had geladen; die zet de radar nu zelf op leeg.
- Cache v45. Zelftests: 100.

## Versie 46: ook dag 3 tot en met 7 van de eigen server, in de testmodus (fase 2, stap 4)

Fase 2, punt 4 (3 december 2026). De server haalt het ECMWF-ensemble nu rechtstreeks bij ECMWF (open data, CC BY 4.0; zie "Modellen" in `backend/README.md`).

- **Met `?modellen=server`** komt het ECMWF-ensemble van `api.regenapp.nl/v1/ecmwf`: 50 leden, per uur van dag 2 tot en met dag 7, in de vorm van Open-Meteo. Daarmee vraagt de app in de testmodus **niets meer bij Open-Meteo op**: de verwachting en de kans komen van het KNMI via de eigen server, de dagen daarna van ECMWF via de eigen server, en zoeken gaat via PDOK (versie 44). In de gewone stand verandert er niets.
- **`ensDays`** slaat een dag over die vóór het begin van de reeks ligt, in plaats van daar te stoppen. De ECMWF-reeks van de server begint op dag 2 (de eerste dagen komen uit HARMONIE); bij Open-Meteo begon hij om middernacht, dus daar verandert niets.
- **Info** (testmodus) noemt ECMWF als bron ("Bron: ECMWF", CC BY 4.0) en de brontabel "50 berekeningen, rechtstreeks van ECMWF, elke 12 uur" (de server gebruikt de runs van 00 en 12 UTC).
- Cache v46. Zelftests: 100 (de test van de testmodus kijkt ook naar `ensDays`).

## Versie 47: dag 3 uit HARMONIE heel laten zien (testmodus)

Ima zag het op 3 december in de testmodus: zaterdag (dag 3) zag er raar uit. Met de eigen HARMONIE (60 uur vooruit, ICON-D2 stopte bij 48 uur) is dag 3 vaak een hele HARMONIE-dag in de weeklijst, maar:

- **De dagpagina stopte om 48 uur na nu** (bijvoorbeeld zaterdag om 18:00), omdat `renderOverview` de grens van `spanFor` overnam, die voor Per uur bedoeld is. Een dagpagina loopt nu tot middernacht, of tot het eind van het model als dat eerder komt.
- **De kans op regen voor dag 3 ontbrak**, omdat `ensDayChance` een dag pas telde als het ensemble tot middernacht reikte; het HARMONIE-ensemble stopt in de avond van dag 3. Voor de dagkans tellen alleen de lichte uren, dus een dag telt nu zodra die gedekt zijn.
- In de gewone stand verandert er niets zichtbaars (daar is dag 3 een ECMWF-dag).
- Cache v47. Zelftests: 101 (een nieuwe voor de dagpagina voorbij 48 uur; de dagkans-test telt nu ook de derde dag).

## Versie 48: regen in tienden van een mm, en dag 3 alleen uit HARMONIE als ook het ensemble hem dekt (testmodus)

Naar aanleiding van Ima's vragen over zaterdag (3 december), met een analyse van wanneer welke data voor dag 3 er is.

- **Regen in tienden van een mm** voor de HARMONIE-run (server: `harmonie.py`), zoals de verwachtings-API van Open-Meteo. (Versie 49: de ensembles weer in honderdsten.) HARMONIE geeft 's nachts bij mist sporen van 0,01–0,02 mm motregen; Open-Meteo rondde die af op 0,0, onze server gaf twee decimalen, zodat er kleine staafjes stonden die er vroeger nooit waren. De drempels van de app (0,1 mm voor een regenuur en een nat lid) zijn ingesteld op afgeronde waarden. De gemeten radar blijft in honderdsten.
- **Dag 3 is alleen een HARMONIE-dag als ook het ensemble zijn lichte uren dekt** (`weekDays`): er moet een kans op regen voor die dag zijn, anders komen die dag en de rest uit ECMWF. Zonder ensemble (als dat helemaal mislukt) blijven de HARMONIE-dagen staan.
- **Wanneer welke data er is voor dag 3** (in de winter; gemeten aan de publicatietijden van het KNMI op 3 december, HARMONIE en het ensemble 2 u 18 tot 2 u 44 na de runtijd, mediaan ±2 u 34, en een minuut verwerking op de server):
  - HARMONIE (lijn, regen, icoontjes, wind, de dag in de lijst) dekt dag 3 tot middernacht vanaf de run van 11 UTC (60 uur vooruit): **vanaf ±14:35**. In de zomer (UTC+2) vanaf de run van 10 UTC, ±13:35.
  - Het ensemble (de lagged set van 6 bestanden, tot 55 uur na de nieuwste run) dekt de lichte uren van dag 3 (in december tot 16:00) vanaf de run van 08 UTC: **vanaf ±11:35**; de warmste uren (voor "zeker / vrij zeker") nog eerder; de hele dag tot middernacht pas vanaf de run van 16 UTC, ±19:35. Dat laatste gebruikt de app niet voor dag 3.
  - Dus: tot ±14:35 komt dag 3 uit ECMWF, daarna uit HARMONIE, en dan zijn kans en zekerheid er altijd al. De nieuwe voorwaarde grijpt alleen in als het ensemble achterloopt.
- Cache v48. Zelftests: 102.

## Versie 49: de regen op een ECMWF-dag alleen als de band regen geeft, van 00:00 tot 24:00

Wensen van Ima (3 december), na het vergelijken met de testmodus.

- **Op de dagpagina van een ECMWF-dag** staan de blauwe regenlijn en de band alleen als de band van 8 van de 10 berekeningen ergens op de dag regen geeft: een uur waarin de bovenkant minstens 0,1 mm is (`BAND_RAIN_MM`, de grens van een regenuur in de hele app). Anders blijft de grafiek leeg, zoals op een droge HARMONIE-dag. De uitlezing zegt "droog" met dezelfde grens (was 0,05 mm). Zondag 6 december (band hooguit 0,07 mm) heeft dus geen lijn meer; dinsdag (20%) en woensdag (60%) wel.
- **De regenlijn en de band lopen van 00:00 tot 24:00.** Elke uurwaarde staat in het midden van zijn uur, dus de lijn begon om 00:30 en stopte om 23:30; nu lopen de eerste en de laatste waarde door tot de rand.
- **Regen in de ensembles weer in honderdsten** (server: het HARMONIE-ensemble en ECMWF), zoals de ensemble-API van Open-Meteo ze gaf (bijvoorbeeld 0,33 mm per uur voor 1 mm in 3 uur). De afronding op tienden van versie 48 geldt alleen voor de HARMONIE-run; voor de ensembles veranderde die de kans (0,05–0,09 mm werd 0,1 en telde als nat).
- **Waarom woensdag in de twee standen verschilt:** vooral in de nacht en vroege ochtend (tot 08:00 UTC). Open-Meteo gebruikt daar de nieuwere ECMWF-run van 06 UTC, die maar 144 uur vooruit rekent en woensdag om 06 UTC stopt; daarna vult Open-Meteo aan met de run van 00 UTC, dezelfde die de eigen server gebruikt (vanaf 08:00 UTC zijn de waarden vrijwel gelijk). De eigen server slaat de runs van 06 en 18 UTC over, omdat die dag 7 niet halen; de run van 12 UTC staat ±19:30–20:00 UTC bij ECMWF en is er dan binnen ±30 minuten plus ±25 minuten verwerking.
- Cache v49. Zelftests: 103.

## Versie 50: de onzekerheidsband ook op de dagen uit HARMONIE (vandaag tot en met dag 3)

Op verzoek van Ima (3 december): de band van 8 van de 10 berekeningen voor temperatuur en regen ook op de dagpagina's van vandaag, morgen en dag 3, niet alleen op de ECMWF-dagen.

- **Op de dagpagina van een HARMONIE-dag** staat de band van het ensemble achter de temperatuurlijn (de lijn zelf blijft de HARMONIE-run, zonder de vlakvulling eronder) en achter de regenstaven. De regenband alleen als hij ergens 0,1 mm haalt, zoals op een ECMWF-dag (`BAND_RAIN_MM`), van het begin van zijn eerste uur tot het eind van zijn laatste. Voor vandaag alleen vanaf nu: wat voorbij is, is gemeten. `parseEnsemble` rekent daarvoor ook de regen per uur als band uit (`bands.precipitation`, 10/50/90 %).
- **Het HARMONIE-ensemble loopt door zolang er minstens 15 berekeningen zijn** (server, `ENS_MIN_MEMBERS`): de 3 nieuwste uurbestanden, tot 58 uur na de nieuwste run in plaats van 55 (waar alle 30 ophouden). Het oudere deel van de leden is daarna leeg.
- **Dag 3 is een HARMONIE-dag** als HARMONIE de hele dag dekt én het ensemble (minstens 15 berekeningen) ook, tot middernacht; anders komt dag 3 uit ECMWF. In de winter is dag 3 daarmee een HARMONIE-dag vanaf ±16:35 (de run van 13 UTC); daarvoor uit ECMWF.
- In de gewone stand geldt hetzelfde voor vandaag en morgen, met de band van het ICON-D2-ensemble rond de ICON-D2-lijn.
- Cache v50. Zelftests: 104. Backendtests: 56.

## Versie 51: testregen

Op verzoek van Ima (3 december), om de regenband op droge dagen te kunnen zien en testen.

- **`?testregen=1`** zet verzonnen buien in de modellen van de komende dagen: morgen 13–18 uur (tot 2,4 mm per uur), dag 3 6–11 uur en 19–23 uur, dag 5 9–15 uur en dag 7 12–20 uur (`TEST_SHOWERS`). De buien gaan in de JSON vóór die wordt verwerkt (`testRain`), dus staven, banden, kansen en icoontjes lopen door dezelfde code als echte regen. In een ensemble krijgt elk lid een eigen hoeveelheid en een uur eerder of later, en elk vierde lid blijft droog, zodat er een band is. Radar en metingen blijven echt; de verleden uren ook.
- Alleen met de vlag in het adres, niet onthouden. Onder de plaatsnaam staat dan "testregen". Werkt in beide standen, bijvoorbeeld `?modellen=server&testregen=1`.
- Cache v51. Zelftests: 105.

## Versie 52: overal staven voor de regen

Wens van Ima (3 december): "overal gewoon bars".

- **Op de dagpagina van een ECMWF-dag** is de regen nu staven in plaats van een lijn: per uur de middelste van de 50 berekeningen, afgerond op tienden van een mm zoals de HARMONIE-staven, voor de band van 8 van de 10 (alleen als die band ergens 0,1 mm haalt, versie 49). De tooltip noemt de band ("0,0 tot 0,4 mm"), omdat de middelste vaak 0 is. Een droge dag heeft geen staven en geen band.
- Daarmee is de regen op elke pagina staven: de radar, Per uur, de HARMONIE-dagen en de ECMWF-dagen.
- Cache v52. Zelftests: 105.

## Versie 53: alleen nog de eigen modellen

Akkoord van Ima (3 december): de modellen van de eigen server worden de standaard, en Open-Meteo, ICON-D2 en Buienradar gaan eruit. Daarmee is fase 2 van het backend-stappenplan af.

- **Alles van de eigen server.** De verwachting per uur en de temperatuur komen uit HARMONIE, de kans en de band uit het HARMONIE-ensemble (30 berekeningen), de dagen daarna uit het ECMWF-ensemble (50 berekeningen, rechtstreeks van ECMWF). Dat was sinds versie 45 de testmodus `?modellen=server`; die parameter en de onthouden keuze (`regen.modellen`) zijn weg, net als de ondertitel "eigen modellen" en de Info-kaart over de testmodus. `?testregen=1` blijft.
- **De temperatuur komt nu ook uit HARMONIE**, niet meer uit ICON-D2. In de eigen verificatie zat HARMONIE gemiddeld 0,3 tot 0,6 °C te warm; Info zegt dat, en de app corrigeert er (nog) niet voor. Daarvoor zijn eerst genoeg bewaarde runs en metingen nodig (zie het stappenplan). De lijn, de band en de staven komen zo uit één model.
- **Buienradar is helemaal weg:** de radar (`raintext`), de stationsfeed en de stand `?api=uit` om ernaar terug te gaan. De zes zelftests van `raintext` zijn mee verdwenen.
- **Info herschreven:** de vraag "Waarom twee modellen voor de verwachting?" heet nu "Welke modellen gebruikt de app?", de kans gaat over het HARMONIE-ensemble (30 berekeningen, "< 5%" is geen of één van de dertig), de dagen over de 50 berekeningen van ECMWF, en de brontabel heeft zeven rijen ("Verwachting en temperatuur" in plaats van twee). Onder de tabel staan KNMI en ECMWF als bron (beide CC BY 4.0); de privacytekst noemt Open-Meteo niet meer.
- **Server:** `/health` telt de modellen mee voor `ok`, in dezelfde vorm als de KNMI-bronnen, zodat de bewaking ook een vastgelopen model meldt: HARMONIE en het ensemble mogen 6 uur oud zijn (normaal 2,5 tot 3,5), ECMWF 30 uur (normaal 8 tot 20).
- Cache v53. Zelftests: 99. Backendtests: 60.

## Versie 54: één temperatuuras voor de hele week, de band vanaf nu

Op verzoek van Ima (3 december). Op vandaag liep de as tot 16 graden terwijl het de hele dag rond de 8 was: de minimale spanwijdte van 8 graden kwam helemaal bovenop het minimum. Dat is voor de dagpagina's vervangen door één as voor de week.

- **Dezelfde temperatuuras op elke dagpagina** (vandaag tot en met de zevende dag), zodat de lijn niet verspringt als je van dag naar dag gaat. De as loopt van het laagste tot het hoogste punt dat de band van 8 van de 10 berekeningen ergens in de week haalt; de lijn telt mee, want een gemeten uur of de eigen run van HARMONIE kan buiten de band liggen. Afgerond naar buiten op stappen van 1, 2, 5 of 10 graden, de kleinste die met hooguit 6 stappen toekomt (`WEEK_TICKS`). Per uur (48 uur vanaf nu) houdt zijn eigen schaal.
- **De band begint pas bij de streep van nu**, niet ervoor. De temperatuurband begint op de lijn, met breedte nul, en gaat in 3 uur geleidelijk open naar waar de band echt zit (`BAND_EASE`, een smoothstep in stappen van 5 minuten). Loopt dat over middernacht heen, dan begint de band van morgen om 00:00 even breed als die van vandaag eindigt. De regenband op vandaag is ook bij nu afgeknipt, zonder overgang.
- Cache v54. Zelftests: 102.

## Versie 55: windrondjes in Beaufort, de band ook op Per uur en Wind

Op verzoek van Ima (3 december), als proef naast de windgrafiek.

- **Windrondjes in plaats van pijltjes** onder de windgrafiek: een rondje met de windkracht in Beaufort en een punt aan de rand die wijst waarheen de wind waait, zonder letters voor de richting. Zoveel als er passen zonder elkaar te raken (om de 4 uur op een telefoon, vaker bij inzoomen), geteld vanaf het eerste uur van de grafiek.
- **De band op Wind** (8 van de 10 berekeningen) begint op de windlijn bij de streep van nu en gaat in 3 uur open, net als de temperatuurband.
- **Per uur** was in versie 54 vergeten: die pagina heeft nu ook de temperatuurband (met dezelfde overgang vanaf nu), de regenband vanaf nu, en de temperatuuras van de week.
- Cache v55. Zelftests: 104.

## Versie 56: Wind zonder grafiek, windrondjes met een pijltje op elke pagina

Op verzoek van Ima (3 december): "in plaats van de grafiek de boompjes", de windrondjes overal, en de grote boom met de tekst van het KNMI eronder. Versie 55 (de windgrafiek met rondjes en band) blijft als versie bewaard.

- **Het windrondje heeft een pijltje**: een korte schacht met een pijlpunt uit de rand van het rondje, naar waar de wind waait; bij windstil (0 Bft) geen pijltje. De kleur van het rondje volgt de windkracht (`BFT_COLORS`): wit bij windstil, via crème en geel (6 Bft) en oranje (8 Bft) naar diep rood bij 12 Bft; 0 tot 3 Bft blijft licht, zodat het niet wegvalt tegen de donkere achtergrond.
- **Negen rondjes op een rij, op elke pagina evenveel** (`WIND_MARKS`): acht gelijke delen, dus om de 3 uur op een dagpagina (00:00 tot 24:00) en om de 6 uur over de 48 uur van Per uur en Wind, geteld vanaf het eerste uur. Met minder rondjes zijn ze groter, en een rondje groeit een beetje met de windkracht: van 8 px straal bij windstil tot 11 px vanaf 10 Bft, zodat ook 10, 11 en 12 er goed in passen.
- **De rondjes liggen op een eigen grafiekje**: een heel lichte lijn loopt door de rondjes, en de stippellijnen van de uren (06:00, 12:00 ..., en middernacht) lopen licht door achter de rondjes, van onder hun bijschrift tot aan de regengrafiek. Op Wind hetzelfde, van de band tot het bijschrift.
- **Windrondjes op Per uur en op elke dagpagina**, op de plaats van de rij boompjes onder de temperatuurgrafiek. Op de ECMWF-dagen de wind van de middelste berekening. De pijltjes en de boompjesrij zijn uit `drawChart` verdwenen.
- **Wind is een strook in plaats van een grafiek** (`windStrip`), 48 uur of zo ver als HARMONIE reikt, met dezelfde zoom als Per uur. Van boven naar beneden: de dagen; een band met de lucht van elk uur (nacht, schemer, dag, zoals achter elke grafiek) waarin vijf boompjes staan in de wind en de regen van hun uur, groter dan de boompjes van Per uur waren (74 px op een telefoon, dat was 56); daaronder de negen windrondjes, met een boompje boven het eerste (nu) en dan boven elk tweede; de strook houdt aan beide kanten een half boompje vrij, zodat boompjes en rondjes hem gelijk vullen; en daaronder de tijdschaal van Per uur: de klok om de 12 uur en het tijdstip van nu onder zijn stippellijn.
- **Eroverheen vegen of met de muis bewegen** kiest een uur: de stippellijn en het tijdstip gaan mee zoals op een grafiek, op de rij verschijnt een groter rondje, en de grote boom eronder laat dat uur zien met de woorden van de KNMI-tabel. De tegel bovenaan leest het uur voor. Met het toetsenbord: pijl links en rechts, Escape terug naar nu.
- **De grote boom** staat tegen de lucht van het gekozen uur. Onder de boom een schaaltje van 0 tot 12 Bft in de kleuren van de rondjes, met een stip voor de wind en een ring voor de windstoten, en één regel met wat de grafiek ook zei: de windstoten en tussen welke snelheden 8 van de 10 berekeningen uitkomen. De tabel heeft een kolom Bft erbij; de legenda is weg.
- Info is bijgewerkt (Windpijlen, Wind).
- Cache v56. Zelftests: 106.

## Versie 57: de temperatuur volgt de meting van nu door het ensemble

Op verzoek van Ima (6 december). De tegel van nu is gemeten, de uren erna waren de eigen berekening van HARMONIE. Week de meting af, dan sprong de temperatuur na nu terug: gemeten 8 graden, het uur erna 11, en dan 10, 10, 9, 8 de avond in. Ima: "de wave function laten collapsen": kijk welke berekening van het ensemble de gemeten temperatuur op dit moment gaf, maak die de lijn, en leg de band eromheen door lijnen te tellen.

- **De lijn volgt de plek van de meting in het ensemble** (`collapseTemp`). De app zoekt waar de gemeten temperatuur op het moment van de meting tussen de 31 berekeningen ligt (30 plus de controleberekening; elke berekening recht tussen zijn twee uren): 0 is de koudste, 1 de warmste, 0,5 het midden. Voor elk uur erna is de lijn de temperatuur op die plek tussen de berekeningen van dat uur. Dat geldt overal waar de temperatuur van HARMONIE stond: de uurstrook, Per uur, de dagpagina's, de laagste en hoogste van de dagen, en "voelt als" schuift evenveel mee.
- **De plek, niet één berekening.** De lijnen van een ensemble kruisen elkaar: "de tweede lijn van boven" is elk uur een andere berekening. De app houdt daarom de plek vast en niet de berekening. In de toets hieronder was één berekening volgen na vijf uur niet beter meer dan het midden van het ensemble.
- **De band ligt om de plek**: 0,4 naar beide kanten (`BAND_REACH`, de helft van 8 van de 10), afgeknipt bij de koudste en de warmste berekening. Ligt de meting bij de rand, dan houdt de band aan die kant op bij de uiterste berekening en bevat hij minder dan 8 van de 10. Dat is het voorbeeld van Ima met zeven lijnen: is de tweede van boven gekozen, dan loopt de band van de bovenste tot even ver onder de lijn als anders. Aan de kant van de meting reikt de band dus tot de uiterste berekening, ook als dat een uitschieter is. Het woord voor hoe zeker een dag is blijft de gewone band van 8 van de 10 lezen: een smallere band aan de rand maakt de dag niet zekerder.
- **Buiten alle berekeningen** (in de toets 4 van de 33 stations): de lijn neemt de uiterste plek en houdt het verschil met die berekening aan, zodat hij toch op de meting begint.
- **Terug naar het midden** met een halfwaardetijd van 18 uur (`COLLAPSE_HALF`), voor de plek en voor dat verschil. Een berekening die nu aan de rand zit, zit een dag later gemiddeld weer bijna in het midden: de rangcorrelatie van de berekeningen tussen nu en 1, 6, 12, 18 en 24 uur later was 0,97, 0,76, 0,65, 0,50 en 0,41. Zonder terugschuiven zou de meting van nu de temperatuur van overmorgen nog aan de rand van het ensemble leggen.
- **Zonder meting** (geen station binnen 25 km, of een meting van meer dan een uur oud), zonder ensemble of met minder dan 5 berekeningen op het moment van de meting verandert er niets: de eigen berekening van HARMONIE met de band van 8 van de 10. Voorbij het laatste uur van het ensemble houdt de lijn zijn afstand tot die berekening.
- **Getoetst** op 6 december 2026 op 33 KNMI-stations met `backend/tools/toets_ensemblekeuze.py`: kiezen op een uur dat al voorbij was en de 1 tot 5 uur erna vergelijken met de meting. Gemiddelde fout: het midden van het ensemble 0,53 tot 0,65 graad, één berekening volgen 0,20 tot 0,56, de plek volgen 0,14 tot 0,33. De meting lag bij 29 tot 31 van de 33 stations tussen de berekeningen. Het was één rustige, bewolkte ochtend: een eerste indruk, te herhalen op een dag met een front of een heldere nacht.
- Info is bijgewerkt (Temperatuur, de band, de uurstrook).
- Cache v57. Zelftests: 110.

## Versie 58: de weericoontjes boven de grafiek bij de windrondjes

Op verzoek van Ima (6 december). Boven de grafiek van Per uur stonden meer icoontjes dan op de pagina van een dag (15 of 16 tegen 12): de app zette er zoveel neer als er 18 px uit elkaar pasten, dus om de 3 uur op Per uur en om de 2 uur op een dag. Ima: "gelijk gezet met de windvaantjes", "als gemiddelde van die 6 uur" en "ietsjes groter". Ter vergelijking lag er een tweede variant naast, met vijftien icoontjes op elke pagina; die is niet gekozen.

- **Eén icoontje recht boven elk windrondje** (`iconSlots`): negen op de pagina van een dag (00:00 tot 24:00), acht of negen op Per uur, naar gelang HARMONIE nog 44 of 48 uur vooruit reikt. Ingezoomd volgen ze de rondjes.
- **Elk icoontje vat de uren rond zijn rondje samen**: de halve stap ervoor en de halve stap erna, afgeknipt bij de randen van de grafiek, zodat elk uur in precies één icoontje meetelt. Op de pagina van een dag het uur ervoor, het uur van het rondje en het uur erna (00:00 heeft twee uur, 24:00 het laatste uur); op Per uur de drie uur ervoor en de drie uur vanaf het rondje (nu heeft de eerste drie uur). In de eerste proef was het icoontje alleen het uur dat bij het rondje begint: op Per uur één uur van de zes.
- **De regels van het dagicoontje** (`blockKind`, op `dayKindOf`): regen in minstens de helft van de uren is regen, anders telt de gemiddelde bewolking. Eén regel erbij: mist in minstens de helft van de uren is mist; het dagicoontje laat mist aan de woorden van de dag, een icoontje boven de grafiek heeft geen woorden. Eén uur is zijn eigen icoontje. Zon of maan is die van het uur bij het rondje.
- **Een enkel uur regen** tussen droge uren geeft geen regenicoontje; de regenstaven tonen het. Een bui van 11 tot 18 uur geeft op de pagina van die dag regen bij 12:00 en 15:00 en bewolkt bij 18:00 (één regenuur van de drie).
- **Iets groter**: 1,3 keer (`ICON_BIG`), alleen in deze rij.
- **De eenheid (°C)** staat op de regel van de dagnamen: het eerste icoontje staat boven het eerste rondje, op de linkerrand van de grafiek, waar de eenheid stond.
- De tegel bovenaan toont bij het slepen het icoontje van het ene uur onder de vinger, en de tabel dat van elk uur: daar is niets aan veranderd.
- Info is bijgewerkt (de icoontjes boven de grafiek, bij "Hoe komt een uur aan zijn icoontje?"; Windpijlen; de uurstrook).
- Cache v58. Zelftests: 111.

## Versie 59: iteratie 1 van het QA-rapport (app)

Op verzoek van Ima (6 december): het QA-rapport van versie 56 (3 december, buiten de repo) noemde veertig punten; iteratie 1 is het deel dat zonder wachttijd kan. Stap 5 en 6 zijn met Ima doorgesproken; stap 7 (de kans per dag over 07 tot 23 uur in plaats van de lichte uren) houdt ze voor nu zoals het is.

- **Buiten Nederland (QA-1).** De server antwoordt 404 voor een plek buiten het gebied van de modellen; de app gooide die reden weg en zei "Controleer je verbinding", en wie zijn locatie volgde over de grens was ook zijn plaats kwijt. Nu staat er "Je bent buiten Nederland" (of "Deze plek ligt buiten Nederland") met uitleg, een knop naar de laatste plaats in Nederland waarvoor de app een verwachting had (`regen.lastNl`, alleen plaatsen met een naam) en een knop naar de lijst. Bij een 404 probeert de app het niet elke 30 seconden opnieuw en valt hij niet terug op een bewaarde kopie.
- **Time-outs (QA-20).** Elk verzoek breekt na 15 seconden af (`FETCH_TIMEOUT`, `AbortController`). Hing er één, dan bleef het hele laden staan: niets op het scherm, geen verversing, en "Opnieuw proberen" deed niets. Na een mislukte poging wacht de app 30 s, dan 1, 2 en 4 minuten, tot de gewone 5 minuten (`retryDelay`): bij een storing van de server vroegen alle open apps elke 30 s vier bronnen op. Zolang de app niet in beeld is laadt hij niet; terugkomen laadt meteen. Een lading wordt niet meer weggegooid als alleen de naam van de plaats binnenkwam (vergelijken op positie in plaats van op object).
- **"Kans op regen" (QA-7, keuze van Ima).** Tot nu besliste alleen de eigen berekening van HARMONIE (0,5 mm in een uur); de kans stond erbij maar telde niet. Nu telt een uur ook als minstens de helft van de berekeningen van het ensemble er regen geeft (`RAIN_CHANCE`): de regenregel zegt dan "Kans op regen vanaf vr 13:00", de zin "morgenmiddag kans op regen", en de tegel op Regen "Kans op regen · vr 13:00 · kans 60% · eigen berekening 0,3 mm". Andersom nooit: een staaf van 0,5 mm blijft regen, hoe laag de kans ook is (de les van versie 14). "Droog" betekent nu: droog in de eigen berekening én in meer dan de helft van het ensemble. "daarna droog" in de zin houdt zijn eigen regel.
- **Alleen "temperatuur onzeker" (QA-8, keuze van Ima).** "zeker" en "vrij zeker" zijn weg. Ze stonden achter de regenkans ("overdag droog · zeker", maandag 7 december boven twee regenstaven) en een smalle band van ruwe berekeningen bewijst niets: de eigen verificatie zet HARMONIE gemiddeld 1,1 tot 1,4 graad naast de meting. Een band van 4 graden of meer bij de hoogste temperatuur zegt wel iets (de berekeningen zijn het oneens): dan staat er "temperatuur onzeker", vooraan op de dagpagina van een andere dag en achter "vandaag x° tot y°" op die van vandaag. De getallen van de band blijven in de tooltip.
- **Sneeuw (QA-14).** Sneeuw is een eigen weerbeeld (`snow`): een wolk met drie vlokjes, het woord "sneeuw", ook in de zin ("Het sneeuwt nu.") en de regenregel ("Sneeuw vanaf …"). Een uur is sneeuw als HARMONIE zegt dat minstens de helft als sneeuw valt (`snowShare`: de sneeuw van het uur, 0,7 cm per mm water zoals de server rekent, gedeeld door de neerslag). Waar het model dat niet zegt (de ECMWF-dagen: de open data die de server haalt heeft geen sneeuw; een uur waarin alleen de radar regen ziet) is het sneeuw bij 1 graad of minder (`SNOW_T`), een vuistregel. Nu: het woord van het station eerst ("sneeuw", "regen"), dan het uur van het model, dan de gemeten temperatuur. Een dag is sneeuw als regen en sneeuw samen de helft van de lichte uren vullen en er meer sneeuw- dan regenuren zijn. Natte sneeuw onderscheidt de app niet.
- **Geen "-0°" meer (QA-26)**: `fmtNum` maakt van een waarde die op nul afrondt altijd "0".
- Info is bijgewerkt (de kans en de band, eerstvolgende neerslag, het icoontje van een uur, zonder verbinding en buiten Nederland).
- Cache v59. Zelftests: 117.

## Versie 60: een link naar elke dataset van het KNMI

Op 7 december de regels voor redelijk gebruik van het KNMI Data Platform gelezen (developer.dataplatform.knmi.nl/fair-use) en naast de app en de server gelegd. Het KNMI vraagt "Bron: KNMI" met een link naar de dataset zelf, en een vermelding dat de gegevens bewerkt zijn.

- **De bronvermelding onder de brontabel in Info** noemt nu de zes datasets die de server gebruikt (radarverwachting, gemeten radar, 10-minutenmetingen, waarschuwingen, HARMONIE-AROME en het HARMONIE-ensemble), elk met een link naar zijn pagina op het KNMI Data Platform (`KNMI_DATASETS`, de adressen op 7 december nagekeken). Daarna ECMWF, en de zin "De app bewerkt de gegevens: hij rekent ze om naar jouw plek."
- De wijzigingen aan de server die bij dezelfde toets horen staan in `backend/README.md` (aanvullen met wachten na een fout, de afschaffingsmelding van het KNMI, contact in de herkenning).
- Cache v60. Zelftests: 117.

## Versie 61: klaar voor de App Store (QA-2, QA-3, QA-4)

De app heet geen prototype meer, de testschakelaars werken alleen nog op de eigen computer, Info toont het versienummer en de privacyverklaring, en er is een iOS-schil.

- **Geen prototype, wel een voorbehoud.** "Regen · prototype" is "Regen". Onderaan Info staat niet meer dat de app een privéprototype is, maar dat hij geen officieel kanaal voor waarschuwingen is, en daaronder de versie met links naar de privacyverklaring en naar hulp en contact op regenapp.nl.
- **Testschakelaars alleen lokaal (QA-2).** `?api=`, `?testregen=1`, `?weer=`, `?test=1` en `?theme=` werken alleen als de pagina van deze computer of het thuisnetwerk komt (`DEV`: http of https op localhost, 127.0.0.1, 192.168.x.x of 10.x.x.x; uitgelezen met `devParam`). Niet op de live site en niet in de iOS-app.
- **Niet meer op de site:** `tests.js` en `README.md` gaan niet meer mee bij het publiceren; de zelftests draaien in de workflow uit de repo zelf.
- **Versienummer (QA-3).** `APP_VERSION` in `app.js` is hetzelfde getal als `CACHE` in `sw.js`; de workflow weigert te publiceren als ze verschillen.
- **In de iOS-app (`NATIVE`)** verwijst de melding over de locatie naar Instellingen op de iPhone in plaats van naar de browser.
- **De iOS-schil.** Een Capacitor-project in `ios/` (bundle-ID `nl.regenapp.app`), met `package.json`, `capacitor.config.json` en `scripts/kopieer-web.mjs`, dat de web-app klaarzet in `dist/` (zonder `sw.js`, `tests.js` en `README.md`). De workflow `iOS-app` bouwt bij elke push die de app raakt voor de simulator, als controle; met de hand kan hij ondertekenen en naar TestFlight sturen (de sleutels staan als secrets in de repo, zie de kop van `.github/workflows/ios.yml`).
- **De website.** De pagina's voor regenapp.nl staan in `website/`: de voorpagina, de privacyverklaring en hulp en contact.
- **Icoon.** De wolk in `icon.svg` is iets kleiner.
- `.gitignore`: `node_modules/`, `dist/` en `qa/`.
- Cache v61. Zelftests: 118.
## Versie 62: de windkaart en de regenkaart (verborgen achter `?kaarten=1`)

Twee kaarten van Nederland, elk op een eigen pagina: de **windkaart** opent vanaf Wind, de **regenkaart** vanaf Regen. Ze staan verborgen tot ze op een echte telefoon zijn geprobeerd: `?kaarten=1` in het adres toont de twee ingangen in die browser (onthouden in `localStorage`), `?kaarten=0` verbergt ze weer. Anders dan de testschakelaars van versie 61 werkt deze ook op de live site, met opzet: zo zijn de kaarten op een telefoon te proberen voordat iedereen ze krijgt. In de iOS-app is er geen schakelaar, en de drie kaartbestanden gaan nog niet mee in de app (`scripts/kopieer-web.mjs`); dat komt als de kaarten voor iedereen aan gaan, en dan vervalt de schakelaar.

- **Bestanden.** `kaarten.js` (de twee kaarten), `kaart.js` (de ondergrond: kust, grenzen, provincies en plaatsen als lijnen, gemaakt door `backend/tools/maak_kaart.py`) en `kaarten.css`. Ze worden pas opgehaald als iemand een kaart opent (`loadKaarten` in `app.js`); een bezoek zonder kaart betaalt er niet voor. In `app.js` staan alleen de schakelaar, de twee pagina's (`renderMap`), de rij die een kaart opent (`mapLink`) en de wind van de puntreeks voor de eigen plaats (`placeWindAt`).
- **Windkaart.** De wind van HARMONIE (`/v1/windfield`, 4 km, per uur) als kleurvlak met witte sporen die meestromen. De kleur loopt door in km/u, met de kleur van elke windkracht als anker in het midden van die kracht (gemengd in OKLab). Tussen twee uren wordt de snelheid lineair gemengd en komt de richting uit de gemengde vector: een draaiende wind lijkt halverwege niet zwakker dan hij is. De knop Luchtdruk haalt de druk op (`/v1/field?layer=pressure`, pas dan) en tekent isobaren om de 1, 2 of 5 hPa; de app onthoudt of de knop aan stond.
- **Regenkaart.** Drie bronnen op één tijdbalk: de gemeten radar van de laatste 2 uur en de radarverwachting van de komende 2 uur (`/v1/rainmap`, 1 km, per 5 minuten) en daarna de neerslag van HARMONIE per uur (`/v1/field?layer=precipitation`, 4 km). Eén kleurschaal in mm per uur, in de kleuren van de KNMI-radar. Een uur van HARMONIE is het gemiddelde over dat uur en staat bij het midden van het uur. Onder de balk een streep per bron: doorgetrokken is gemeten, streepjes zijn de radar vooruit, stippen het model. Afspelen vanaf "nu" begint 2 uur terug en stopt aan het einde van de radar; nog een keer gaat door in HARMONIE.
- **De plek.** Een kleine stip staat op de gekozen plaats; tikken verzet hem. Onder de kaart staat wat er op de stip gebeurt, en de tijdbalk toont het verloop daar. Op de eigen plaats neemt de windkaart het getal van de puntreeks, zodat de kaart en Wind hetzelfde zeggen; elders is de wind het gemiddelde over 4 km (±1 km/u verschil).
- **Bediening.** Slepen met uitloop, knijpen rond de plek tussen de vingers, dubbeltik, een rekband aan de rand en bij te ver knijpen, de pijltjestoetsen op de tijdbalk. Een vinger die op de kaart of de tijdbalk begint sluit het blad niet. Bij "minder beweging" staan de sporen stil. De levende lucht rust zolang een kaart open is.
- **Verversen.** Elke minuut schuift "nu" mee; elke 5 minuten vraagt de kaart of de server iets nieuwers heeft. Wat het laatst is opgehaald blijft in het geheugen, zodat een kaart de tweede keer meteen staat. Niet bewaard over een herstart van de app.
- **Nog niet.** De twee kaarten delen hun rekenwerk voor slepen en knijpen nog niet (het staat in elk van beide); de radar wordt telkens in zijn geheel opgehaald (±1 MB op een buiige dag) in plaats van alleen de nieuwe beelden; getest in de browser op de laptop, nog niet op een telefoon.
- Cache v62. Zelftests: 125.

## Versie 63: de regenkaart scherp en vloeiend, afspelen in een lus, de kaartknop rechtsboven

Na de eerste proef op een telefoon: de radar oogde "flitserig, pixelig en lage kwaliteit" naast de radar van het KNMI. Twee oorzaken, allebei in hoe de kaart tekende.

- **Flitsen.** Tussen twee radarbeelden mengde de kaart alleen. Op 10 december schoven de buien per beeld 5 km op (63 km/u), meer dan de kern van een bui breed is: een bui doofde dan op de ene plek uit en kwam op de volgende op. De server geeft nu per paar beelden mee hoe het patroon verschoof (`motion` in `/v1/rainmap`: een verschuiving per kwart van de kaart, uit de kruiscorrelatie tussen de twee beelden), en de kaart schuift het oudere beeld mee naar het moment dat in beeld is, het nieuwere ernaar terug, en mengt die twee. Tegen het echte beeld ertussen is de fout 2,96 treden in plaats van 6,87. Tussen de kwarten loopt de verschuiving door, zodat een stroming die over het land draait gevolgd wordt. Zonder `motion`, of als twee beelden niet op elkaar lijken, mengt de kaart alleen. Bij HARMONIE (per uur, het gemiddelde over het uur) blijft het mengen.
- **Vaag en korrelig.** De kleur liep door en was half doorzichtig, en het kleurvlak was een plaatje van twee punten per kilometer dat werd uitgerekt. Nu: **klassen met een scherpe rand**, zoals het KNMI zijn radar tekent (vanaf 0,1 · 0,5 · 1 · 2 · 5 · 10 · 20 · 50 · 100 mm/u: doorschijnend wit, drie tinten grijs, zalm, drie tinten rood en paars), en de regen wordt **getekend voor precies wat in beeld is**: elk punt van het scherm zoekt zijn eigen plek in de gegevens, dus de rand van een bui is zo scherp als het scherm, ook ingezoomd. Terwijl iets beweegt (afspelen, slepen) tekent de kaart minder punten en past dat aan de telefoon aan; in rust alle punten.
- **Losse natte cellen.** Elk beeld wordt voor het tekenen een beetje gladgestreken (elke cel met een deel van zijn acht buren): een enkele natte cel tussen droge verdwijnt en een klassegrens wordt een lijn in plaats van een trap van kilometerblokken. Wat onder de kaart en in de tijdbalk staat blijft de meting zelf.
- **Afspelen in een lus.** De kaart begint vanzelf te spelen als hij opent: de 2 uur gemeten en de 2 uur vooruit, 24 minuten per seconde, aan het einde ruim een seconde stil en dan opnieuw. HARMONIE doet daar niet aan mee; wie de balk naar HARMONIE sleept en afspeelt, ziet het model één keer tot het einde. Bij "minder beweging" speelt de kaart niet vanzelf.
- **De kaartknop rechtsboven.** Op Wind en op Regen staat de knop "Kaart" in de hoek, op de plek van de infoknop (Info is één pagina terug). De rij van versie 62 duwde de hele pagina omlaag en is weg.
- De legenda is een blok per klasse met eronder waar de klasse begint.
- Cache v63. Zelftests: 125. Backend: 93 tests.

## Versie 64: de kaarten voor iedereen

Op verzoek van Ima (10 december 2026), na haar oordeel over versie 63 op de telefoon: "Ziet er goed uit. Je mag dit nu de main maken".

- **De schakelaar is weg.** De windkaart en de regenkaart stonden in versie 62 en 63 verborgen achter `?kaarten=1` in het adres. Nu staat de knop "Kaart" bij iedereen rechtsboven op Wind en op Regen. `KAARTEN` en de sleutel `regen.kaarten` bestaan niet meer in de code; `?kaarten=1` in het adres doet niets meer.
- **Info** legt de kaarten nu bij iedereen uit (de sectie "Windkaart en regenkaart"), met erbij dat de regenkaart de radar vanzelf afspeelt.
- **De iOS-app** krijgt de kaarten ook: `scripts/kopieer-web.mjs` zet `kaart.js`, `kaarten.js` en `kaarten.css` mee in `dist/`, en de workflow `iOS-app` bouwt ook als een van die drie verandert. In de iOS-app zelf zijn de kaarten nog niet bekeken.
- Cache v64. Zelftests: 125 (de kaartentest kijkt nu of de knop zonder schakelaar op Wind en Regen staat en op de andere pagina's de infoknop).

## Versie 65: de luchtdruklijnen altijd uit de run van de wind

Ima vroeg (10 december 2026): "weet je trouwens zeker dat de luchtdruklijnen uit dezelfde run komen als de wind? en dus goed overeenkomen?" Nagekeken: bijna altijd wel, maar de app dwong het niet af.

- **Wat er kon gebeuren.** Wind en luchtdruk zijn twee bestanden, elk tot 5 minuten bewaard (onderweg bij Cloudflare, in de browser en in de app). Rond de komst van een nieuwe run, één keer per uur, kon het ene een paar minuten uit de nieuwe run komen en het andere nog uit de vorige. En kwam een run zonder luchtdruk binnen, dan gaf de server stil de druk van de run ervoor.
- **Hoe groot dat was.** Op de server vergeleken, twee runs een uur na elkaar voor hetzelfde uur: de druk verschilt gemiddeld 0,1 tot 0,4 hPa (hoogstens rond 1 hPa), de wind gemiddeld 3 km/u en 6 graden. De lijnen staan om de 1 hPa: een isobaar kon dus een stukje verschuiven ten opzichte van de wind.
- **Nu.** De kaart vraagt de luchtdruk op bij de naam van de run van de wind die ze toont (`/v1/field?layer=pressure&run=…`, de `run` uit de kop van het windveld) en tekent de lijnen alleen over de wind van dezelfde run (`blendPressure` in `kaarten.js`). Komt er een nieuwe run terwijl de lijnen aan staan, dan haalt de kaart eerst de druk van die run en wisselt dan wind en lijnen tegelijk. De server neemt elk uur van de druk uit de run die het windveld voor dat uur neemt, of laat het uur weg.
- **Geen druk bij deze run** (of niet op te halen): geen lijnen, en de knop zegt "Geen luchtdruk" in plaats van aan te staan boven een kaart zonder lijnen. De kaart probeert het na 5 minuten opnieuw.
- Info zegt erbij dat de lijnen uit dezelfde berekening komen als de wind, en dat de wind vlak boven de grond de lijnen niet precies volgt (wrijving).
- Cache v65. Zelftests: 125 (de kaartentest kijkt of de druk van een andere run niet getekend wordt). Backend: 95 tests.

## Versie 66: de lijn blijft staan, en "verder vooruit" op de regenkaart

Op verzoek van Ima (12 december 2026), na de eerste build in TestFlight, voor de winkel:

- **De lijn in de grafieken blijft staan.** Wie over een grafiek veegt en loslaat, ziet de stippellijn, de uitlezing in de tegel en de lijnen van de grafieken die meebewegen staan op het gekozen uur. Tot versie 65 sprong alles 1,8 seconde na het loslaten terug naar nu. Nu gebeurt dat pas als je de pagina verlaat (een nieuwe pagina tekent haar grafieken opnieuw), bij het verversen, of met Escape. Een aanraking die scrollen blijkt (`pointercancel`) zet de lijn terug waar hij voor die aanraking stond. Met een muis blijft het zweven: van de grafiek af is terug naar nu. Hetzelfde geldt voor de windstrook op Wind; daar gaat een uur dat met het toetsenbord gekozen is nog wel terug als de focus weggaat.
- **Regenkaart: "verder vooruit" in plaats van "HARMONIE".** Het derde stuk van de tijdbalk heet nu *verder vooruit*, naast *gemeten* en *radar vooruit*; een modelnaam zegt de gebruiker niets. Staat de balk daar, dan zegt de regel eronder "verwachting van het weermodel · gemiddeld over dit uur". Info noemt HARMONIE nog wel, als het model achter *verder vooruit*.
- Cache v66.

## Versie 67: een nieuw icoon, de boom in de regen bij nacht

Op verzoek van Ima (12 december 2026), vlak voor het insturen bij Apple: het wolkje was niet eigen genoeg. Het nieuwe icoon is de boom van Wind (`makeTree`, van iets boven gezien, dezelfde vorm en kleuren) in de regen bij nacht: een donkerblauwe lucht (#1d3354 naar #0a1426), lichtblauwe regenstrepen en spatkringen op de grond, zoals de boom op Wind er bij regen uitziet. Gekozen uit vier ontwerpen (blauw met witte regen, nacht, wolk boven de boom, lichtblauw).

- `icon.svg` en `website/icon.svg`: het nieuwe icoon met ronde hoeken (beginscherm, favicon, de kop van regenapp.nl).
- `ios/App/App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png`: hetzelfde, 1024 × 1024, vierkant en zonder transparantie (iOS rondt zelf af).
- Cache v67.

## Versie 68: van dag naar dag vegen

Op verzoek van Ima (26 december 2026): op de pagina van een dag naar links vegen opent de volgende dag, naar rechts de vorige, zonder eerst terug te gaan naar Overzicht.

- **De dag volgt de vinger** (`daySwipe` in `app.js`): kop en inhoud schuiven mee en de dag ernaast komt in beeld; het blad met zijn greepje blijft staan. Een snelle veeg, of meer dan 40% van de breedte, gaat naar de andere dag; anders veert de pagina terug. Voor vandaag en na de laatste dag geeft de pagina alleen een beetje mee.
- **Over een grafiek kies je nog steeds een uur.** Alleen een korte, snelle veeg (hooguit 0,3 seconde, minstens 50 px, `DAY_FLICK`) gaat ook daar naar de andere dag, zodra je loslaat.
- Omhoog vegen blijft scrollen en omlaag slepen sluit het blad. Terug vanaf elke dag is Overzicht: vegen legt geen bladen op elkaar. In een browsertab blijft de linkerrand (30 px) van de browser, voor terug.
- **De dag die je verlaat is een plaatje** (`.daypic`, `pictureOf`); de echte pagina is dan al de volgende dag. Het element waar de vinger op begon is daarmee weg: de aanraking wordt ook op dat element zelf gevolgd, anders blijft de pagina halverwege hangen.
- Hersteld: in een plaatje van een pagina verloor de temperatuurlijn haar kleurverloop zodra de echte pagina opnieuw getekend werd. Info zegt nu ook dat een gekozen uur blijft staan (sinds versie 66).
- Cache v68. Zelftests: 126.

## Versie 72: plaatsen kiezen en favorieten

Op verzoek van Ima (26 december 2026): "Je kan een locatie typen en dan op het vinkje drukken en dan gebeurt er niks". Gekozen uit drie klikbare voorstellen: de lijst met het weer erbij.

- **Wat er mis was.** Het vinkje boven een iPhone-toetsenbord sluit alleen het toetsenbord; zoeken begon pas met de blauwe toets. En PDOK (`free`) vindt niets bij een half getypte naam.
- **Zoeken terwijl je typt.** Vanaf twee letters, 0,2 seconde na de laatste, via `suggest` van PDOK. De treffers blijven staan als het toetsenbord weggaat. Namen die beginnen met wat je typte staan bovenaan (`sortHits`), zonder te letten op accenten, hoofdletters en de krul die een iPhone van een apostrof maakt. Plaatsen houden hun officiële naam ('s-Gravenhage), een keuze van Ima.
- **Favorieten** (`regen.favs`, alleen op het toestel, hoogstens `FAVS_MAX` = 12): de ster achter een plaats bewaart hem of haalt hem weg. Een ster die je weghaalt laat de rij staan tot je de lijst sluit, om een vergissing terug te draaien. De plaats op het scherm staat onder "Nu in beeld" zolang ze geen favoriet is.
- **Het weer per plaats** (`placeWeather`): temperatuur, weerbeeld en de regenzin van nu, met precies de regels van Overzicht. Daarvoor staat de andere plaats heel even in `state` (`withPlace`); de zin van de regenregel is losgemaakt (`rainWords`). Per favoriet drie verzoeken (samen ongeveer 25 KB) als de lijst opent, daarna 5 minuten bewaard. Met 12 favorieten blijft dat onder de grens van Cloudflare (60 verzoeken per 10 seconden). Met het eigen model aan komen ook de favorieten op de lijst van plekken die de server doorrekent (hoogstens 250, `eigen.py`).
- **"Mijn locatie"** is de bovenste rij, in plaats van "Volg mijn locatie"; volgen werkt zoals het was. Staat het uit, dan staat het weer waar je bent er toch bij als je de app eerder toestemming gaf (`hereLook`). Zonder toestemming vraagt het openen van de lijst nergens om.
- **Het blad** heeft één hoogte met het zoekveld bovenaan, en opent het toetsenbord niet meer vanzelf (met een muis staat de cursor wel in het veld). Achter het toetsenbord van een iPhone krijgt de lijst ruimte aan het eind (`--kb`). Escape sluit het.
- Info heeft een vraag "Hoe kies en bewaar ik plaatsen?". De privacyverklaring zegt erbij dat wat je typt al tijdens het typen naar PDOK gaat, en dat het openen van de lijst het weer van je favorieten en van je eigen plek ophaalt.
- Getest in de browser op telefoonformaat, met een nagemaakte positie; nog niet op een iPhone. Cache v72. Zelftests: 131.

## Versie 73: geen "localhost" meer in de locatievraag van de iPhone-app

Op verzoek van Ima (30 december 2026): mensen kregen op hun iPhone de melding dat "localhost" hun huidige locatie wil gebruiken.

- **Oorzaak.** De app vroeg de positie met `navigator.geolocation`. Na de vraag van iOS zelf stelt het webvenster dan nog een eigen vraag, uit naam van het adres van de pagina, en dat is in de app `capacitor://localhost`.
- **Oplossing.** In de app komt de positie nu van iOS zelf, via `@capacitor/geolocation` (`geoSource` in `app.js`). Er blijft één vraag over, met de naam van de app en de uitleg uit `Info.plist`; wie die al beantwoord heeft, krijgt geen nieuwe. Ontbreekt de plug-in, dan is de locatie niet beschikbaar; de app valt nooit terug op het webvenster. In een browser verandert er niets.
- De webbestanden zitten in de app, dus dit komt pas bij mensen aan met een nieuwe versie uit de App Store: versienummer 1.1.1.
- Cache v73. Zelftests: 132.
