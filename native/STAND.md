# Stand van de iPhone-app

## Waar we zijn

2 januari 2027 · Fase 0, stap 5. RegenKern is aangemaakt en de proeftest slaagt op de Mac. De koppeling in Xcode moet nog worden gecontroleerd.

- De kopie met versie 72 had geen Git-geschiedenis. In de nieuwe map `regen-ios` staat de volledige repo op `main`. De eerste `git pull --rebase` bevestigde dat `098182c` de laatste wijziging was.
- De GitHub-aanmelding werkt. Gebruik op deze Mac zo nodig `git -c credential.helper=manager push origin main` met de Git-versie uit Codex.
- Stap 1. Xcode 26.5 en Swift 6.3.2 werken op de Mac. De iOS-onderdelen werden bij de eerste controle van het project nog gedownload.
- Stap 2. Alle 132 zelftests van versie 73 zijn op de Mac twee keer geslaagd met `bash .github/scripts/zelftest.sh`, Python 3.12.16 en een tijdelijke Chrome Headless Shell 159.0.8154.112. De web-app is ongewijzigd. Voor fase 1 is nog een vaste installatie van Chrome nodig.
- Stap 3. Ima heeft het project gemaakt. Open voortaan `native/Regen.xcodeproj`. Zowel Debug als Release gebruikt `Proef.xcconfig`. Naam, kenmerk, iOS 17.0, alleen iPhone, alleen staand en Nederlands zijn nagekeken met Xcode. De Swift-code van het eerste scherm is gecontroleerd. De naam en het versienummer komen uit de app. Voor de eerste versie is 0.1 gekozen binnen de reeks 0.x.
- Stap 4. De locatievraag en de verklaring over versleuteling zijn gelijk aan die in `ios/App/App/Info.plist`. Het opstartscherm heeft kleur `#1f5fb4`. Het icoon gebruikt de ongewijzigde afbeelding uit de winkelapp met een los geel merkje ‘proef’. De lagen zijn met Xcode samengevoegd en in het klein bekeken.
- Stap 5. Het pakket `RegenKern` heeft geen externe afhankelijkheden. Eén proeftest vergelijkt `APP_VERSION` met `app.js` en is op de Mac geslaagd. De 132 webtests staan hier los van.
- Stap 6. Het teamnummer staat alleen in `native/Lokaal.xcconfig`. Vóór de eerste projectcommit zijn ook de tests gecontroleerd. De instellingen van Debug en Release zijn met het team op de Mac en zonder team in een schone kopie gecontroleerd.
- Stap 7 is vóór de eerste start van Xcode gedaan. Git negeert de lokale instellingen, bouwmappen en `Lokaal.xcconfig`. Met `git check-ignore` gecontroleerd dat het project, het voorbeeld en de Swift-code wel meekunnen.
- Stap 8. De taak ‘Regen proef’ draait bij een push in `native/` of een wijziging van de taak zelf. De taak test RegenKern, bouwt voor de simulator zonder ondertekening en controleert het kenmerk en de naam van de gebouwde app.
- Stap 9 is op GitHub gecontroleerd. De aanpassing van `publiceren.yml` zelf startte [Zelftests en publiceren](https://github.com/ImaMeijer/regen/actions/runs/53327359069) nog één keer. De webtests, de tests van de server en het publiceren slaagden. De volgende push (`f50d263`, alleen `native/STAND.md`) startte geen enkele taak.
- Stap 10 is meteen gedaan om elke volgende stap hier te kunnen bijhouden.

## Web-app gevolgd tot en met versie

Versie 73 (`APP_VERSION` in `app.js`, wijziging `1749f5c`) is het uitgangspunt. De rekenregels komen in fase 1.

## Besluiten van Ima

Nog geen aparte besluiten over de keuzes in hoofdstuk 10. Voor fase 0 gelden voorlopig de voorstellen K1, K2 en K7 uit het bouwplan. Vanaf iOS 17.0, “Regen proef” (`nl.regenapp.proef`) naast de winkelapp, Team ID alleen lokaal.

## Vragen voor Ima

Geen open ontwerpkeuzes in deze fase.

## Nog te doen in deze fase

- [ ] Bouw en bekijk de app op de Mac zodra iOS klaar is. Controleer ook de tests van het beginscherm.
- [ ] 5. Voeg in Xcode de lokale map `native/RegenKern` toe aan Regen en controleer de koppeling.
- [ ] 8. Controleer het resultaat van de eerste automatische bouw op GitHub.
- [ ] Controleer de automatische tests op GitHub en laat Ima beide apps op de iPhone naast elkaar bekijken.

## Tests die zijn overgezet, later komen of vervallen

De 132 webtests slagen. Er zijn nog geen tests overgezet, uitgesteld of vervallen. In fase 1 krijgt elke zelftest uit `tests.js` een plek op een van de drie lijsten.
