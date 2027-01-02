# Stand van de iPhone-app

## Waar we zijn

2 januari 2027 · Fase 0. De proefapp en RegenKern zijn gekoppeld. De laatste stap is de proefapp op Ima’s iPhone bekijken. Wacht met fase 1 op Ima.

- De kopie met versie 72 had geen Git-geschiedenis. In de nieuwe map `regen-ios` staat de volledige repo op `main`. De eerste `git pull --rebase` bevestigde dat `098182c` de laatste wijziging was.
- De GitHub-aanmelding werkt. Gebruik op deze Mac zo nodig `git -c credential.helper=manager push origin main` met de Git-versie uit Codex.
- Stap 1. Xcode 26.5, Swift 6.3.2 en de simulator met iOS 26.5 werken op de Mac.
- Stap 2. Alle 132 zelftests van versie 73 zijn op de Mac twee keer geslaagd met `bash .github/scripts/zelftest.sh`, Python 3.12.16 en een tijdelijke Chrome Headless Shell 159.0.8154.112. De web-app is ongewijzigd. Voor fase 1 is nog een vaste installatie van Chrome nodig.
- Stap 3. Ima heeft het project gemaakt. Open voortaan `native/Regen.xcodeproj`. Debug en Release gebruiken `Proef.xcconfig`. Xcode bevestigt iOS 17.0, alleen iPhone, alleen staand en Nederlands. Het scherm leest de naam en het versienummer uit de app. Binnen 0.x is 0.1 gekozen. Op de gesimuleerde iPhone 17 slagen de drie tests voor naam, kenmerk, versie en openen. Bekijk het scherm in [licht](beelden/fase-0-iphone-17-licht.png) en [donker](beelden/fase-0-iphone-17-donker.png). Voor dit lege proefscherm heeft de web-app geen tegenhanger.
- Stap 4. De locatievraag en de verklaring over versleuteling zijn gelijk aan die in `ios/App/App/Info.plist`. Het opstartscherm heeft kleur `#1f5fb4`. Het icoon gebruikt de ongewijzigde afbeelding uit de winkelapp met een los geel merkje ‘proef’. De lagen zijn met Xcode samengevoegd en in het klein bekeken.
- Stap 5. Ima heeft het lokale pakket `RegenKern` aan het project toegevoegd. Het is gekoppeld aan de app Regen en Xcode bouwt beide nu samen. De proeftest die `APP_VERSION` vergelijkt met `app.js` en de bouw voor de simulator zijn opnieuw geslaagd op de Mac.
- Stap 6. Het teamnummer staat alleen in `native/Lokaal.xcconfig`. Vóór de eerste projectcommit zijn ook de tests gecontroleerd. De instellingen van Debug en Release zijn met het team op de Mac en zonder team in een schone kopie gecontroleerd.
- Stap 7 is vóór de eerste start van Xcode gedaan. Git negeert de lokale instellingen, bouwmappen en `Lokaal.xcconfig`. Met `git check-ignore` gecontroleerd dat het project, het voorbeeld en de Swift-code wel meekunnen.
- Stap 8. [De eerste controle op GitHub](https://github.com/ImaMeijer/regen/actions/runs/53338627964) is geslaagd. Bij wijzigingen in `native/` of `.github/workflows/native.yml` test GitHub RegenKern, bouwt voor de simulator zonder ondertekening en controleert het kenmerk en de naam van de app.
- Stap 9 is op GitHub gecontroleerd. De aanpassing van `publiceren.yml` zelf startte [Zelftests en publiceren](https://github.com/ImaMeijer/regen/actions/runs/53327359069) nog één keer. De webtests, de tests van de server en het publiceren slaagden. De volgende push (`f50d263`, alleen `native/STAND.md`) startte geen enkele taak.
- Stap 10 is meteen gedaan om elke volgende stap hier te kunnen bijhouden.

## Web-app gevolgd tot en met versie

Versie 73 (`APP_VERSION` in `app.js`, wijziging `1749f5c`) is het uitgangspunt. De rekenregels komen in fase 1.

## Besluiten van Ima

Nog geen aparte besluiten over de keuzes in hoofdstuk 10. Voor fase 0 gelden voorlopig de voorstellen K1, K2 en K7 uit het bouwplan. Vanaf iOS 17.0, “Regen proef” (`nl.regenapp.proef`) naast de winkelapp, Team ID alleen lokaal.

## Vragen voor Ima

Geen open ontwerpkeuzes in deze fase.

## Nog te doen in deze fase

- [ ] Koppel de iPhone eerst met Xcode op de Mac. Zet daarna op de iPhone de ontwikkelaarsmodus aan en bevestig dit na de herstart.
- [ ] Laat Ima de app vanuit Xcode op haar iPhone zetten. Blijft de winkelapp staan, heeft het tweede icoon een geel merkje ‘proef’ en toont het na de blauwe start alleen ‘Regen proef’ en ‘Versie 0.1’?

## Tests die zijn overgezet, later komen of vervallen

De 132 webtests slagen. Er zijn nog geen tests overgezet, uitgesteld of vervallen. In fase 1 krijgt elke zelftest uit `tests.js` een plek op een van de drie lijsten.
