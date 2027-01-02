# Stand van de iPhone-app

## Waar we zijn

2 januari 2027 · Fase 0, stap 2 afgerond. De volgende stap is samen met Ima het project in Xcode aanmaken (stap 3).

- De kopie met versie 72 had geen Git-geschiedenis. In de nieuwe map `regen-ios` staat de volledige repo op `main`. De eerste `git pull --rebase` bevestigde dat `098182c` de laatste wijziging was.
- Stap 1. Bij de eerste controle ontbraken Xcode en de hulpmiddelen van Apple. Daardoor werken `xcodebuild`, `swift` en de standaardversies van Git en Python nog niet. Met Git 2.56.0 en Python 3.12.16 uit Codex lukt de voorbereiding wel.
- Stap 2. Alle 132 zelftests van versie 73 zijn op de Mac geslaagd met `bash .github/scripts/zelftest.sh`, Python 3.12.16 en een tijdelijke Chrome Headless Shell 159.0.8154.112. De web-app is ongewijzigd. Voor fase 1 is nog een vaste installatie van Chrome nodig.
- Stap 7 is vóór de eerste start van Xcode gedaan. Git negeert de lokale instellingen, bouwmappen en `Lokaal.xcconfig`. Met `git check-ignore` gecontroleerd dat het project, het voorbeeld en de Swift-code wel meekunnen.
- Stap 9 is vóór de eerste push voorbereid en lokaal gecontroleerd. De push die `publiceren.yml` zelf wijzigt kan de site nog één keer publiceren. Controleer daarna op GitHub dat een wijziging in alleen `native/` de website ongemoeid laat.
- Stap 10 is meteen gedaan om elke volgende stap hier te kunnen bijhouden.

## Web-app gevolgd tot en met versie

Versie 73 (`APP_VERSION` in `app.js`, wijziging `1749f5c`) is het uitgangspunt. De rekenregels komen in fase 1.

## Besluiten van Ima

Nog geen aparte besluiten over de keuzes in hoofdstuk 10. Voor fase 0 gelden voorlopig de voorstellen K1, K2 en K7 uit het bouwplan. Vanaf iOS 17.0, “Regen proef” (`nl.regenapp.proef`) naast de winkelapp, Team ID alleen lokaal.

## Vragen voor Ima

Geen open ontwerpkeuzes in deze fase.

## Nog te doen in deze fase

- [ ] 3. Controleer Xcode en Swift na installatie. Maak samen met Ima het project Regen aan en stel de proefapp in. Toon de naam en het versienummer.
- [ ] 4. Neem de locatievraag en de verklaring over versleuteling over. Maak het proeficoon en het blauwe opstartscherm.
- [ ] 5. Maak RegenKern met één proeftest, voeg het toe in Xcode en draai de test op de Mac.
- [ ] 6. Houd de Team ID buiten Git en voeg een leeg voorbeeld toe.
- [ ] 8. Laat GitHub de test en de bouw voor de simulator uitvoeren.
- [ ] 9. Controleer bij de eerste push met alleen wijzigingen in `native/` dat ‘Zelftests en publiceren’ uitblijft.
- [ ] Meld Git op deze Mac aan bij GitHub. Ophalen lukt, terugsturen nog niet.
- [ ] Controleer de automatische tests op GitHub en laat Ima beide apps op de iPhone naast elkaar bekijken.

## Tests die zijn overgezet, later komen of vervallen

De 132 webtests slagen. Er zijn nog geen tests overgezet, uitgesteld of vervallen. In fase 1 krijgt elke zelftest uit `tests.js` een plek op een van de drie lijsten.
