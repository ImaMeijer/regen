# Stand van de iPhone-app

## Waar we zijn

2 januari 2027 · Fase 0, stap 3 is begonnen. De webtests slagen. Zodra Xcode is geïnstalleerd, maakt Ima het project Regen in de map `native/`. Maak geen nieuwe Git-repo aan.

- De kopie met versie 72 had geen Git-geschiedenis. In de nieuwe map `regen-ios` staat de volledige repo op `main`. De eerste `git pull --rebase` bevestigde dat `098182c` de laatste wijziging was.
- De GitHub-aanmelding werkt. Gebruik op deze Mac zo nodig `git -c credential.helper=manager push origin main` met de Git-versie uit Codex.
- Stap 1. Bij de eerste controle ontbraken Xcode en de hulpmiddelen van Apple. Daardoor werken `xcodebuild`, `swift` en de standaardversies van Git en Python nog niet. Met Git 2.56.0 en Python 3.12.16 uit Codex lukt de voorbereiding wel.
- Stap 2. Alle 132 zelftests van versie 73 zijn op de Mac twee keer geslaagd met `bash .github/scripts/zelftest.sh`, Python 3.12.16 en een tijdelijke Chrome Headless Shell 159.0.8154.112. De web-app is ongewijzigd. Voor fase 1 is nog een vaste installatie van Chrome nodig.
- Stappen 3 en 6 voorbereid. `Proef.xcconfig` bevat de instellingen voor de proefapp. Als eerste versienummer is 0.1 gekozen binnen de reeks 0.x uit het plan. `Lokaal.voorbeeld.xcconfig` is leeg op de plek van de Team ID. De instellingen zijn nog niet gekoppeld of in Xcode getest.
- Stap 7 is vóór de eerste start van Xcode gedaan. Git negeert de lokale instellingen, bouwmappen en `Lokaal.xcconfig`. Met `git check-ignore` gecontroleerd dat het project, het voorbeeld en de Swift-code wel meekunnen.
- Stap 9 is op GitHub gecontroleerd. De aanpassing van `publiceren.yml` zelf startte [Zelftests en publiceren](https://github.com/ImaMeijer/regen/actions/runs/53327359069) nog één keer. De webtests, de tests van de server en het publiceren slaagden. De volgende push (`f50d263`, alleen `native/STAND.md`) startte geen enkele taak.
- Stap 10 is meteen gedaan om elke volgende stap hier te kunnen bijhouden.

## Web-app gevolgd tot en met versie

Versie 73 (`APP_VERSION` in `app.js`, wijziging `1749f5c`) is het uitgangspunt. De rekenregels komen in fase 1.

## Besluiten van Ima

Nog geen aparte besluiten over de keuzes in hoofdstuk 10. Voor fase 0 gelden voorlopig de voorstellen K1, K2 en K7 uit het bouwplan. Vanaf iOS 17.0, “Regen proef” (`nl.regenapp.proef`) naast de winkelapp, Team ID alleen lokaal.

## Vragen voor Ima

Geen open ontwerpkeuzes in deze fase.

## Nog te doen in deze fase

- [ ] 3. Controleer Xcode en Swift na installatie. Zet het door Ima gemaakte project op `native/Regen.xcodeproj`. Koppel `Proef.xcconfig` aan de app voor Debug en Release. Controleer Nederlands, de naam, het kenmerk en het versienummer. Toon naam en versie op het eerste scherm.
- [ ] 4. Neem de locatievraag en de verklaring over versleuteling over. Maak het proeficoon en het blauwe opstartscherm.
- [ ] 5. Maak RegenKern met één proeftest, voeg het toe in Xcode en draai de test op de Mac.
- [ ] 6. Zet de Team ID uit het nieuwe Xcode-project alleen in `native/Lokaal.xcconfig`. Controleer vóór de eerste commit van het project ook de testonderdelen.
- [ ] 8. Laat GitHub de test en de bouw voor de simulator uitvoeren.
- [ ] Controleer de automatische tests op GitHub en laat Ima beide apps op de iPhone naast elkaar bekijken.

## Tests die zijn overgezet, later komen of vervallen

De 132 webtests slagen. Er zijn nog geen tests overgezet, uitgesteld of vervallen. In fase 1 krijgt elke zelftest uit `tests.js` een plek op een van de drie lijsten.
