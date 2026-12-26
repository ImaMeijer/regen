# Regen · backend (fase 1 en fase 2)

De eigen server van de Regen-app. Hij haalt de **radarverwachting**, de **10-minutenmetingen** en de
**weerwaarschuwingen** rechtstreeks bij het KNMI Data Platform en geeft per plek één JSON terug. Daarmee vervalt
Buienradar, dat mobiele apps alleen met toestemming toestaat (audit F5). Sinds fase 2, stap 1 (3 december 2026)
**bewaart** hij ook de metingen en de **gemeten radar**, zodat de app het verstreken deel van vandaag gemeten toont
(zie "Metingen bewaren"). Sinds 3 december verwerkt hij ook de **modellen** zelf: HARMONIE en het HARMONIE-ensemble van
het KNMI, en het ECMWF-ensemble rechtstreeks van ECMWF (zie "Modellen"). Sinds app-versie 53 (3 december) komt
alles in de app van deze server; Open-Meteo en Buienradar doen niet meer mee.

Alles staat in UTC. De app blijft zo dom als nu: de backend zoekt de juiste radarpixel en de stations in de buurt op,
en de app kiest daaruit wat hij toont, met de regels die hij al had.

## Bronnen (KNMI, CC BY 4.0)

| Bron | Dataset | Bestand | Nieuw |
|---|---|---|---|
| Radarverwachting, 2 uur | `radar_forecast` 2.0 | HDF5, ±290 kB: 25 beelden van 5 minuten op 1 km | elke 5 min, ±2,5 min na de tijd |
| Metingen | `10-minute-in-situ-meteorological-observations` 1.0 | NetCDF4, ±160 kB, alle stations | elke 10 min, ±3,5 min na de tijd |
| Waarschuwingen | `KNMI-public-weather-warnings` 1.0 | JSON, volledige momentopname | bij elke wijziging en dagelijks 05:30 UTC |
| Gemeten radar (fase 2) | `nl_rdr_data_rtcor_5m` 1.0 | HDF5, ±90–160 kB: neerslag van 5 minuten op 1 km, bijgesteld met regenmeters | elke 5 min, ±1,5 min na de tijd |
| HARMONIE (fase 2) | `harmonie_arome_cy43_p1` 1.0 | tar, ±1 GB: 61 GRIB1-bestanden (stap 0–60 u), 49 velden, 390 × 390 punten | elk uur, ±2,3 uur na de run |
| HARMONIE-ensemble (fase 2) | `harmonie_arome_cy43_p2a` 1.0 | tar, ±2,25 GB: controle + 5 leden, 61 stappen, 20 velden | elk uur (de leden wisselen; 6 uur = 30 leden) |

Daarnaast het **ECMWF-ensemble** (fase 2) uit de open data van ECMWF (CC BY 4.0, "Bron: ECMWF"): GRIB2 voor de hele
wereld op 0,25°, 50 leden, runs van 00 en 12 UTC, alleen de 9 velden die de app gebruikt.

Bronvermelding: "Bron: KNMI" met een link; de JSON geeft die mee in `attribution`.

## Wat de backend doet

- **Radar** (`radar.py`): elk beeld is de neerslagsom in mm over de 5 minuten die *eindigen* op de geldigheidstijd.
  De app werkt met vakjes die *beginnen* op t, dus een vakje begint 5 minuten vóór de geldigheidstijd; mm/u = som × 12.
  De pixel voor een plek volgt uit de poolstereografische projectie van het KNMI (`geo.py`, getoetst op de vier
  hoekpunten van het rooster: binnen 5 m). Eerste beeld = laatste meting, daarna 24 stappen verwachting.
- **Metingen** (`observations.py`): alleen landstations; zeeplatforms en de Caribische stations vallen weg. De
  omschrijving maakt de backend uit de weercode `ww` (WMO-tabel 4680) en anders uit de bewolking `n`, in de woorden
  die `descKind` in de app al kent. De gevoelstemperatuur is de windchill (JAG/TI) onder 10 °C en de hitte-index vanaf
  27 °C; dat komt op 0,1 °C overeen met wat Buienradar gaf. De JSON bevat alle stations binnen 40 km; de app neemt de
  dichtstbijzijnde binnen 25 km als meting (F9), het zicht tot 30 km en de zon tot 40 km.
- **Waarschuwingen** (`weather_warnings.py`): de delen van een waarschuwing waarvan het gebied (GeoJSON) de plek
  bevat en die nog niet voorbij zijn, ook als ze pas later beginnen; de ernstigste eerst.
- **Metingen bewaren** (`history.py`, fase 2): zie hieronder.

## Metingen bewaren (fase 2, stap 1)

Keuzes van Ima (3 december 2026): de dagpagina van vandaag toont vóór nu alles gemeten (temperatuur, regen, weerbeeld,
wind); "vandaag x° tot y°", het dagicoontje en de regen van vandaag tellen de metingen tot nu plus de verwachting; de
stationsmetingen blijven voor altijd bewaard.

- **Stations, voor altijd:** elk 10-minutenbestand gaat met alle landstations in `metingen.sqlite` (in de datamap).
  Tabel `obs` met per station en tijd (Unix-seconden, UTC, het einde van de 10 minuten) de KNMI-variabelen `ta`, `tn`,
  `tx`, `td`, `rh`, `pp`, `ff`, `fx`, `dd`, `vv`, `ww`, `n`, `qg`, `ss`, `rg` en `dr`; tabel `station` met naam en
  plek; tabel `obs_file` welke bestanden er zijn. Ongeveer 7.500 rijen per dag, ±107 bytes per rij: **±290 MB per jaar**.
  Voor de controle van de verwachtingen later (F7, F8, de temperatuurcorrectie). Let op: het KNMI zet een
  10-minutenbestand na ±10 minuten opnieuw neer met een paar extra stations (alleen wind, langs de Zeeuwse kust); de
  server leest de eerste versie, dus die ontbreken in de database tenzij het bestand via het aanvullen binnenkwam.
- **Gemeten radar, 48 uur:** elk 5-minutenbeeld van `nl_rdr_data_rtcor_5m` wordt per uur opgeteld op het hele rooster
  (`radar-uur/JJJJMMDDUU.npz`, ±30–90 kB per uur). Een uur [u, u+1) zijn de twaalf beelden die eindigen op u:05 tot en
  met u+1:00. Met 10 of 11 beelden wordt de som naar 12 opgeschaald, met minder is er geen som. Per uur gaat ook de som
  op elk station in `metingen.sqlite` (tabel `radar_hour`), voor altijd. De radar zelf staat in het archief van het KNMI.
- **Per uur** (voor de app) rekent de server per station: de temperatuur op het hele uur (de meting die eindigt op u,
  net als het model), de laagste en hoogste temperatuur uit `tn` en `tx`, en over de zes metingen van het uur het
  gemiddelde van wind en zon, de windrichting als vectorgemiddelde, het middelste zicht en de middelste bewolking (okta;
  9 = hemel onzichtbaar door mist). Gemiddelden vragen minstens 4 van de 6 metingen.
- **Aanvullen na een start** (`Ingest.backfill`): de server vraagt bij het KNMI de bestanden van de laatste 27 uur op
  die ontbreken, op naam (`startAfterFilename`), en leest ze in een eigen map. Een hele dag is ±490 verzoeken (de
  geregistreerde sleutel mag er 1.000 per uur) en duurt een paar minuten; de API antwoordt intussen gewoon. Na een
  herstart ontbreekt meestal maar een paar minuten. Komt een melding van MQTT later binnen voor een bestand dat er al
  is, dan wordt het niet opnieuw opgehaald.

## Modellen (fase 2, stap 2 tot en met 4)

Een eigen proces naast de API: `python -m regen_backend modellen`, op de server de dienst `regen-modellen` (lagere
prioriteit, eigen MQTT-client-id, geheugen tot 2,5 GB). Het schrijft naar `modellen/` in de datamap; de API leest daaruit.

- **HARMONIE** (`harmonie.py`, `grib1.py`): elke nieuwe run komt binnen via de KNMI-meldingen en wordt als stroom
  ingelezen (geen tar op schijf). Een eigen GRIB1-lezer in numpy (eenvoudige pakking, regelmatig rooster) leest de
  velden die de app gebruikt: temperatuur en vocht op 2 m, wind en windstoten op 10 m, bewolking (totaal, laag,
  midden, hoog), zicht, neerslag, regen en sneeuw (opgeteld sinds de start) en straling (opgeteld). Nederland wordt
  uitgesneden (50,4–54,0 N, 2,6–7,8 O: 202 × 181 punten van ±2 km) en per run bewaard als één array (±130 MB),
  30 uur lang. Op de server kost een run 12–18 s.
- **HARMONIE-ensemble**: elk uurbestand heeft de controle en 5 leden; de laatste 6 bestanden samen geven 30 leden
  (een *lagged ensemble*). Per bestand worden neerslag, temperatuur, wind en bewolking bewaard (float16, ±100 MB),
  7 uur lang. Een bestand van 2,25 GB kost op de server ±40 s.
- **ECMWF-ensemble** (`ecmwf.py`): de werker kijkt elk half uur of er een nieuwere run van 00 of 12 UTC compleet is
  (één HEAD-verzoek). Per stap (24 tot 144 u per 3 uur, 150 tot 180 u per 6 uur: 47 stappen) leest hij het
  indexbestand en haalt de 450 berichten (9 velden × 50 leden) op met veel byte-ranges per verzoek; de server van
  ECMWF antwoordt met `multipart/byteranges`. Dat is ±225 MB per stap, ±10,6 GB per run, ±25 minuten op de server.
  Decoderen gaat met ecCodes (CCSDS-pakking; de Python-wheel brengt de bibliotheek mee).
- **Na een start** haalt de werker in wat ontbreekt: de 2 nieuwste HARMONIE-runs en die van 27 uur geleden (zodat
  de voorbije uren van vandaag meteen gedekt zijn), de 6 nieuwste ensemblebestanden en de nieuwste ECMWF-run. De
  eerste keer is dat ±16 GB bij het KNMI en ±10 GB bij ECMWF.
- **Dataverkeer:** ±3,3 GB per uur bij het KNMI en ±21 GB per dag bij ECMWF, samen ±100 GB per dag. Het KNMI noemt
  geen grens voor de hoeveelheid, alleen 1.000 verzoeken per uur; dit zijn er ±50. Netcup rekent het verkeer als
  "flat rate". Fair use van het KNMI: alleen via de meldingen, nooit een bestand twee keer, langer wachten na elke fout.
- **Op de stations bewaard** (`verification.py`, `modelruns.sqlite`, voor F7 en F8): elke HARMONIE-run op elk
  KNMI-landstation per stap (±3.200 rijen per run), en per uur het ensemble op de stations: aantal leden, kans op
  ≥ 0,1 mm, mediaan van de regen en 10/50/90 % van de temperatuur. Samen ±5 GB per jaar.
- **Neerslag van de eerste uren, voor altijd** (`research.py`, sinds 14 december 2026, keuze van Ima): van elke
  HARMONIE-run en elk ensemblebestand de neerslag van stap 1 tot en met 8 op het hele uitgesneden gebied, in
  `onderzoek/harmonie/JJJJMM/JJJJMMDDUU.npz` en `onderzoek/harmonie_eps/…` in de datamap. `mm` is uint16 in honderdsten
  van een mm in het uur vóór elke stap (65535 = geen waarde), (stap, rij, kolom) voor de run en (lid, stap, rij,
  kolom) voor het ensemble; `meta` is JSON met run, stappen, leden en uitsnede. Lezen met `research.load_rain`. Voor
  het onderzoek naar een betere regenverwachting voor de komende twee uur: de runopslag bewaart een run 30 uur en het
  KNMI het ensemble ±4,5 dag, dus wat niet meteen bewaard wordt is weg. Gemeten op de server op 14 december (regen op
  driekwart van het gebied): gemiddeld 84 kB per run en 800 kB per ensemblebestand; was elke dag zo nat, dan is dat
  samen ±8 GB per jaar, in de praktijk minder (50 GB vrij). Staat niet in de reservekopie. Een fout bij het bewaren
  stopt de verwerking van de run niet. Bij het uitrollen op 14 december zijn de runs die er nog stonden met de hand
  bewaard: de reeks begint bij de run van 13 december 03 UTC, het ensemble bij 14 december 02 UTC.

Wat de API levert, in de vorm van Open-Meteo, zodat de app het leest zoals hij Open-Meteo las:

- `GET /v1/forecast?lat=..&lon=..` → `hourly.time` (UTC) en per veld `<veld>_knmi_harmonie_arome_netherlands`, van
  26 uur vóór het lopende uur tot het eind van de nieuwste run. Elk uur komt uit de nieuwste run die vóór dat uur
  begon (stap 1 of later): de voorbije uren uit de runs van die uren, de rest uit de nieuwste. Neerslag, regen,
  sneeuw (cm, 0,7 cm per mm water) en straling (gemiddelde W/m²) gelden voor het uur vóór de tijd, stoten zijn de
  hoogste van dat uur. De gevoelstemperatuur is die van de metingen (windchill onder 10 °C, hitte-index vanaf 27 °C),
  niet die van Open-Meteo. Vergeleken met Open-Meteo voor dezelfde run en plek: temperatuur, vocht, wind, stoten,
  bewolking en zicht gelijk.
- `GET /v1/ensemble?lat=..&lon=..` → de controle van het nieuwste bestand als gewone veldnaam, de 30 leden als
  `_member01..`, tot waar elk lid nog een waarde heeft (±57 uur). De regen van de voorbije uren is de gemeten radar,
  voor alle leden gelijk: de kans op regen voor vandaag telt wat er al viel.
- `GET /v1/ecmwf?lat=..&lon=..` → 50 leden, per uur van stap 24 tot 180: momentwaarden lineair ertussen, neerslag
  gelijk verdeeld over de uren van een stap, straling als hetzelfde deel van een heldere hemel in elk uur van de stap
  (de app leest het weerbeeld uit dat deel). Per rooster-cel één keer per run berekend.
- `GET /v1/windfield` → de wind op 10 m over het hele gebied voor de windkaart, zonder plaats in het verzoek. Binair:
  `RGW1`, de lengte van de kop (uint32, little endian), de kop als JSON (`times`, `nx`, `ny`, `lat0`, `lon0`, `dlat`,
  `dlon`, `scale`, `missing`, `run`) en dan per uur eerst u (naar het oosten) en dan v (naar het noorden) als int8 in
  stappen van 0,25 m/s, rijen van zuid naar noord, −128 is "geen waarde". Van het lopende uur tot het einde van de
  nieuwste run, elk uur uit dezelfde run als bij `/v1/forecast`. Een cel is het gemiddelde van 2 × 2 roosterpunten
  (±4 km, 101 × 90 cellen); 58 uur is ±1 MB, met gzip ±370 kB. Eén keer per run en uur gemaakt en bewaard; `ETag` en
  `304`.
- `GET /v1/field?layer=pressure` → de luchtdruk op zeeniveau voor de isobaren van de windkaart, in dezelfde vorm als
  het windveld maar met `RGF1` vooraan en één getal per cel: int16 (little endian) in stappen van 0,05 hPa, −32768 is
  "geen waarde". Een cel is het gemiddelde van 4 × 4 roosterpunten (±8 km, 50 × 45 cellen); 58 uur is 256 kB, met
  gzip ±80 kB. De druk (GRIB-sleutel 1/103/0, Pa) staat sinds 10 december 2026 per run in `<run>.extra.npy` naast het
  runbestand, in hPa, en bewust niet in de lijst `fields`: de puntreeks neemt een uur alleen uit runs met dezelfde
  velden. De druk ligt over de wind van de kaart en komt daarom uit dezelfde runs: elk uur uit de run die het
  windveld voor dat uur neemt, of het uur ontbreekt als die run de druk niet heeft. Nooit uit een andere run. Heeft
  de nieuwste run de druk niet, dan antwoordt de route `503`.
  Met `&run=2026-12-10T19:00Z` (de `run` uit de kop van het windveld) komt de druk van precies die run, zoals hij
  was toen die run de nieuwste was. Zo vraagt de kaart hem op (sinds versie 65 van de app): een nieuwere run op de
  server, of bytes die onderweg bewaard zijn, kunnen dan niet de lijnen van een andere run geven. `404` als die run
  er niet (meer) is of de druk niet heeft, `400` bij een andere schrijfwijze. Van de runs die zo gevraagd zijn
  bewaart de server de laatste drie.
- `GET /v1/field?layer=precipitation` → de neerslag van HARMONIE voor de regenkaart, in dezelfde vorm als de druk:
  mm in het uur vóór elk tijdstip (dus ook het gemiddelde in mm/u over dat uur), int16 in stappen van 0,02 mm, het
  gemiddelde van 2 × 2 roosterpunten (±4 km, 101 × 90 cellen). Uit het runbestand zelf, voor elke run die er is.
- `GET /v1/rainmap` → de radar voor de regenkaart, zonder plaats in het verzoek: de gemeten beelden van de laatste 2 uur
  (`nl_rdr_data_rtcor_5m`, 25 beelden van 5 minuten) en daarachter de beelden van de radarverwachting ná de nieuwste
  meting (`radar_forecast`, tot 2 uur vooruit). Binair: `RGR1`, de lengte van de kop (uint32, little endian), de kop als
  JSON (`observed` en `nowcast`: het EINDE van elke 5 minuten, `nx`, `ny`, `lat0`, `lon0`, `dlat`, `dlon`, `zero`,
  `per_decade`, `missing`) en dan per beeld 400 rijen van zuid naar noord van 360 bytes. Een byte is de intensiteit:
  0 = droog, 255 = geen meting, anders mm/u = 0,05 × 10^((byte − 1) / 50). Het rooster is lengte en breedte over het
  gebied van de modellen, cellen van ±1 km: elke cel neemt het radarpunt onder zijn midden (`rainmap.py`). 49 beelden
  zijn 6,9 MB, met gzip ±1 MB op een buiige avond. De server bewaart de 25 gemeten beelden in het geheugen en in
  `regenkaart/gemeten.npz`, zodat een herstart ze meteen heeft; ontbreekt er een van de laatste 2 uur, dan haalt het
  aanvullen na een start hem opnieuw op. `ETag` en `304`; `503` zolang er geen beeld is.
  In de kop staat ook `motion`: voor elk paar opeenvolgende beelden hoe de buien verschoven zijn, als vier verschuivingen
  `[cellen oost, cellen noord]` voor het zuidwestelijke, zuidoostelijke, noordwestelijke en noordoostelijke kwart van de
  kaart (de piek van de kruiscorrelatie, per paar één keer uitgerekend). De kaart schuift daarmee beide beelden naar het
  moment ertussen voordat ze mengt, zodat een bui verschuift in plaats van hier uit te doven en daar op te komen. Een
  kwart met nauwelijks regen neemt de verschuiving van de hele kaart; lijken de beelden niet op elkaar, dan is ze nul.
- Alle zeven: `Cache-Control: max-age=300`; `503` zolang er nog geen run is, `404` buiten Nederland (de kaartvelden niet). `/health`
  toont onder `models` per model de nieuwste run en de leeftijd, en telt ze sinds app-versie 53 mee voor `ok` (zie API).

## API

- `GET /v1/point?lat=52.37&lon=4.90` → JSON met `nowcast` (vakjes `start` + `mmh`), `observations` (stations met
  afstand), `warnings` (`active`) en `past`, elk met bestand en tijden; `null` voor een bron die er niet is.
  - `&nowcast=eigen` (proef, sinds 26 december 2026): de vakjes met het eigen model erin (`regen_backend/eigen.py`).
    `nowcast.model` noemt het radarbeeld waar het model op rekende, of is `null` zolang de KNMI-nowcast er staat: bij een
    nieuwe plek de eerste minuten, buiten Nederland met 30 km rand, zonder HARMONIE of stations, en als de uitkomst ouder
    is dan 15 minuten. Standaard geeft de server de KNMI-nowcast. Voor iedereen aanzetten:
    `Environment=REGEN_NOWCAST=eigen` in `deploy/regen-backend.service`, dan `deploy.sh`; `&nowcast=knmi` geeft dan nog
    steeds de KNMI-nowcast. Terugzetten: de regel weghalen.
  Coördinaten worden op 3 decimalen afgerond (±100 m). `Cache-Control: max-age=60`, CORS open voor GET.
  - `past`: `hours` (de 26 hele uren vóór het lopende uur, UTC, oudste eerst: genoeg voor vandaag vanaf middernacht,
    ook op de dag van 25 uur), `radar.mm` (gemeten mm per uur op de plek, `null` zonder som) en `stations` (binnen
    40 km, dichtstbij eerst), elk met per veld uit `fields` (`temp`, `tmin`, `tmax`, `wind_ms`, `gust_ms`, `wind_dir`,
    `visibility_m`, `sun_wm2`, `cloud_okta`) een lijst gelijk aan `hours`. De app kiest daaruit met dezelfde regels als
    voor nu. Onverpakt ±20 kB; Cloudflare comprimeert het.
- `GET /health` → de versie (`version`, de commit), per bron de leeftijd en de laatste fout; `503` als een bron te oud is (radar 20 min, metingen 40 min,
  waarschuwingen 26 uur, gemeten radar 20 min, en sinds app-versie 53 de nieuwste run van `harmonie` en
  `harmonie_eps` 6 uur, van `ecmwf` 30 uur). Onder `history` hoeveel van de 26 uren een radarsom hebben, hoeveel
  10-minutenbestanden er zijn (van de 156) en hoe groot de database is; dat telt niet mee voor `ok`. Bedoeld voor de
  bewaking (F19).

## Lokaal draaien

```
cd backend
python -m pip install -e .[dev]
python -m pytest
python -m regen_backend fetch      # haalt van elke bron het nieuwste bestand naar data/ en vult de metingen aan
python -m regen_backend serve      # http://127.0.0.1:8080
python -m regen_backend serve --aanvullen-uren 4   # lokaal: maar 4 uur aanvullen, dat spaart de sleutel
python -m regen_backend modellen   # de modelverwerking (let op: ±16 GB bij de eerste start; lokaal --niet-inhalen)
```

Daarna de app openen met `?api=http://127.0.0.1:8080` (alleen adressen op deze computer of het thuisnetwerk worden
geaccepteerd). Zonder die parameter gebruikt de app nog Buienradar.

Instellingen staan in de omgeving of in `backend/.env` (niet in git):

| Variabele | Wat |
|---|---|
| `KNMI_API_KEY` | Open Data API. Lokaal mag de openbare anonieme sleutel van de ontwikkelaarspagina; die wordt door iedereen gedeeld en zit vaak aan zijn limiet. Op de server een geregistreerde sleutel (1.000 verzoeken per uur). |
| `KNMI_NOTIFY_KEY` | Notification Service (MQTT). Zonder deze sleutel komen er geen live updates: alleen wat bij het starten is opgehaald. |
| `KNMI_MQTT_CLIENT_ID` | Vaste client-id; anders maakt de server er zelf een en bewaart die in `data/`. |
| `REGEN_DATA_DIR` | Map voor de opgehaalde bestanden (standaard `backend/data`). Per bron blijven de nieuwste 3 staan. |

Het KNMI verbiedt sleutels in een app en ziet steeds opnieuw opvragen als misbruik. Daarom komt een nieuw bestand
binnen via een MQTT-melding en vraagt de server bij het starten alleen één keer het nieuwste bestand per bron op.

## De server (live sinds 1 december 2026)

- **Adres:** `https://api.regenapp.nl` (`/v1/point`, `/health`).
- **Machine:** Netcup VPS 500 G12.5 (2 vCore x86, 4 GB, 64 GB, EU), Ubuntu 24.04, tijdzone Amsterdam.
- **Inloggen:** alleen met de SSH-sleutel `~/.ssh/regen_server` op de laptop. Het adres staat niet in deze (openbare)
  repo: het staat in de notities van Ima en in `backend/deploy/server.local` (niet in git), dat `deploy.sh` leest.
  Sinds 6 december 2026 (QA-rapport, iteratie 1); het oude adres staat nog in de git-historie, dus een nieuw adres bij
  Netcup en SSH alleen via Cloudflare Access of een VPN zijn de volgende stap (samen met Ima, want een fout sluit je buiten).
- **Firewall:** binnen alleen SSH (ufw). De backend luistert alleen op `127.0.0.1:8080`. De buitenwereld komt via **Cloudflare Tunnel** (`cloudflared`, tunnel `regen-api`, configuratie in `/etc/cloudflared/config.yml`), dus er staan geen webpoorten open en HTTPS regelt Cloudflare. DNS: `api.regenapp.nl` is een CNAME naar de tunnel, in de Cloudflare-zone van regenapp.nl.
- **Service:** `regen-backend` (systemd, `deploy/regen-backend.service`), draait als gebruiker `regen` en mag alleen in `/var/lib/regen` schrijven. Daarnaast `regen-modellen` (`deploy/regen-modellen.service`, fase 2): de modelverwerking, met lagere prioriteit (Nice 10, schijf "idle") en geheugen tot 1,6 GB (zacht) en 2,5 GB (hard); `deploy.sh` zet en herstart ze allebei. Let op: een herstart onderbreekt een ECMWF-run die bezig is (±25 minuten), die begint dan opnieuw. De sleutels staan in `/etc/regen/regen.env` (alleen root en `regen`); vervangen kan met `regen-sleutels` op de server.
- **Eigen regenmodel, op proef** (sinds 24 december 2026): de dienst `regen-nowcast` (`tools/nowcast_server.py`) rekent na
  elk radarbeeld de beslisbomen en het netwerk voor de 52 stations van de toets, een aantal vaste, willekeurige plekken en
  de plekken die de app vraagt. **De app toont dit alleen met `?eigen=1`** (proef). De twee diensten wisselen twee kleine
  bestanden uit in `/run`, dus in het geheugen: `regen-backend` zet er de gevraagde radarvakjes van 1 km in (hoogstens 250,
  twee uur lang, zonder iets over wie het vroeg), `regen-nowcast` de klassen per vakje. Er komt geen plek op schijf. Valt
  `regen-nowcast` uit, dan toont de app vanzelf de KNMI-nowcast. Hij heeft eigen code (`/opt/regen/nowcast`), eigen
  software (`/opt/regen/venv-nowcast`, versies in `deploy/nowcast-eisen.txt`) en een eigen datamap
  (`/var/lib/regen/nowcast`): `status.json` (laatste ronde, rekentijd, geheugen, tellingen) en per dag
  `uitkomst/JJJJMMDD.jsonl.gz` met de kansen, de klassen en de KNMI-nowcast op de stations. Radar, metingen en
  KNMI-nowcast leest hij uit de map van `regen-backend`; alleen de hoogte van de buien en de HARMONIE-velden haalt hij
  zelf op. Laagste voorrang, geheugen tot 1,5 GB (in gebruik ±0,45 GB, tijdens een ronde kort 1,1 GB), en bij
  geheugentekort valt hij als eerste om. Een ronde kost ±35 s voor 200 plekken en ±55 s voor 500.
  Neerzetten en bijwerken: `bash backend/deploy/nowcast-uitrollen.sh` (`deploy.sh` raakt hem niet aan). Narekenen op de
  laptop: `python -I tools/nowcast_server.py vergelijk`. Weghalen: `systemctl disable --now regen-nowcast`.
- **Beveiligingsupdates** gaan automatisch (unattended-upgrades).
- **Hartslag** (`deploy/regen-hartslag.timer`, elke 5 minuten): `python -m regen_backend hartslag` kijkt naar de eigen
  `/health` en de vrije schijfruimte (minstens 10 % en 3 GB) en meldt dat aan een bewakingsdienst buiten de server:
  `HARTSLAG_URL` in `/etc/regen/regen.env` (een ping-adres, bijvoorbeeld van healthchecks.io; bij een probleem gaat
  het naar `HARTSLAG_URL/fail`). Blijft de hartslag weg, dan waarschuwt die dienst ook: dan ligt de hele server stil.
  Zonder `HARTSLAG_URL` doet de timer niets.
- **Reservekopie** (`deploy/regen-reservekopie.timer`, elke nacht om 03:40): `python -m regen_backend reservekopie`
  kopieert `metingen.sqlite` en `modelruns.sqlite` met de back-up-functie van SQLite (veilig terwijl de diensten
  schrijven), controleert de kopie en zet hem gecomprimeerd in `/var/lib/regen/reservekopie/JJJJMMDD/`; de nieuwste
  3 nachten blijven. Terugzetten: dienst stoppen, `gunzip -c …/metingen.sqlite.gz > /var/lib/regen/metingen.sqlite`
  (als gebruiker `regen`), dienst starten; de tests oefenen dat (`beheer.restore`).
- **Kopie buiten de server** (sinds 7 december 2026, QA-6): na elke gelukte reservekopie start
  `regen-kopie-buiten` (`OnSuccess=`). `python -m regen_backend kopie-buiten` pakt de nieuwste nacht uit en zet hem
  met **restic** versleuteld in **Cloudflare R2** (opslagbak `regen-reservekopie`, EU-jurisdictie). Uitgepakt, omdat
  restic dan alleen opslaat wat veranderd is (een gzip is elke nacht helemaal anders). restic bewaart 7 dagen, 4 weken
  en 12 maanden en leest elke nacht 5 % van wat er staat terug (`restic check --read-data-subset=5%`). De toegang
  staat in `/etc/regen/kopie.env` en het wachtwoord in `/etc/regen/kopie.wachtwoord` (alleen root en `regen`); Ima
  zet ze met `regen-kopiesleutels`. Het wachtwoord staat ook bij Ima: zonder dat is de kopie onleesbaar. Zonder
  `kopie.env` doet de dienst niets.
- **De hartslag kijkt ook naar de kopieën:** "fail" als de nieuwste kopie op de server ouder is dan 26 uur, of de
  nieuwste in R2 (zodra er een is geweest; `reservekopie/buiten.ok`).
- **Wachthond:** de API stopt zichzelf als radar én metingen allebei ouder zijn dan 45 minuten terwijl hij al zo lang
  draait; systemd start hem opnieuw, en bij het starten haalt hij het nieuwste op en verbindt hij opnieuw met de
  meldingen. De verbinding met de meldingen (MQTT) probeert het zelf opnieuw, ook de eerste keer (`beheer.listen_forever`).
- **Starten:** de API antwoordt zodra wat op schijf staat geladen is (seconden); ophalen bij het KNMI, de meldingen en
  het aanvullen gaan daarna op de achtergrond. Tot 6 december kwam het ophalen eerst, met tot 60 s per verzoek.
- **Versie:** `deploy.sh` zet de commit in `/opt/regen/app/VERSIE`; `/health` toont die als `version`.
- **Redelijk gebruik van het KNMI** (de regels op developer.dataplatform.knmi.nl/fair-use, gelezen op 7 december 2026):
  - Na een 429 (te veel verzoeken), een 5xx of een verbroken verbinding wacht het aanvullen eerst 60 s, dan 120 en
    240 s, en stopt het na vier zulke fouten op rij (`BACKFILL_WAIT`, `BACKFILL_GIVE_UP` in `ingest.py`). Tot dan ging
    het meteen door met het volgende bestand: na een paar herstarts kort na elkaar konden dat honderden verzoeken zijn
    die allemaal 429 kregen. De meldingen lopen intussen gewoon door; de rest komt bij de volgende start.
  - Kondigt het KNMI met de kopregel `X-KNMI-Deprecation` aan dat een dataset of API-versie verdwijnt, dan komt dat
    in het logboek en per dataset in `knmi-afschaffing.json` in de datamap; `/health` toont het onder
    `knmi_deprecation` (telt niet mee voor `ok`). Beide diensten schrijven het.
  - De herkenning bij elk verzoek (`User-Agent`) noemt de repo, en `REGEN_CONTACT` uit `/etc/regen/regen.env` als
    die er staat (bijvoorbeeld `support@regenapp.nl`, zodra dat adres werkt).
  - Al in orde: nieuwe bestanden via de meldingen in plaats van steeds opnieuw vragen, geen bestand twee keer, ±50
    verzoeken per uur bij een grens van 1.000, de sleutels alleen op de server, één vaste client-id per dienst.

Opnieuw opbouwen of bijwerken:

| Wat | Hoe |
|---|---|
| Kale server inrichten | `ssh … 'bash -s' < backend/deploy/server-inrichten.sh` |
| Nieuwe versie van de backend erop zetten | `bash backend/deploy/deploy.sh` (vanaf de laptop, Git Bash). Alleen gecommitte code, eerst de tests, daarna moet `/health` binnen 90 s antwoorden; anders zet het script de vorige versie terug. |
| Sleutels vervangen | `ssh -t … regen-sleutels` (herstart beide diensten; andere regels in `regen.env` blijven staan) |
| Hartslag aanzetten | `HARTSLAG_URL=https://hc-ping.com/…` toevoegen aan `/etc/regen/regen.env` |
| Toegang tot R2 zetten of vervangen | `ssh -t … regen-kopiesleutels` (vraagt adres, sleutels en wachtwoord zonder ze te tonen; maakt de opslag aan als die er niet is; verandert niets als R2 weigert) |
| Kopie naar R2 met de hand | `ssh … systemctl start regen-kopie-buiten` en `journalctl -u regen-kopie-buiten -n 20` |
| Terughalen uit R2 | op de server als root: `set -a; . /etc/regen/kopie.env; set +a; restic snapshots`, dan `restic restore latest --target /tmp/herstel` (of een id uit de lijst); de databases staan dan onversleuteld in `/tmp/herstel/var/lib/regen/reservekopie/buiten/`. Dienst stoppen, het bestand als gebruiker `regen` naar `/var/lib/regen/` kopiëren, dienst starten. Op een nieuwe server: eerst inrichten, `deploy.sh` en `regen-kopiesleutels` met hetzelfde wachtwoord. |
| Logboek bekijken | `ssh … journalctl -u regen-backend -n 50` (de modellen: `-u regen-modellen`; hartslag en kopie: `-u regen-hartslag`, `-u regen-reservekopie`, `-u regen-kopie-buiten`) |
| Cloudflare Tunnel opnieuw koppelen | `cloudflared tunnel login` op de server, link openen, dan `tunnel create`, `tunnel route dns` en `/etc/cloudflared/config.yml` zoals hierboven |

## Bewaking

De hartslag hierboven is de eerste lijn, zodra `HARTSLAG_URL` er staat. Op 6 december bleek dat GitHub de geplande
runs van de Action hieronder maar 1 tot 4 keer per dag startte in plaats van 48 keer: de Action is de tweede lijn.

De GitHub Action `Bewaking backend` (`.github/workflows/bewaking.yml`, script `.github/scripts/bewaking.py`) kijkt
elk half uur (om :07 en :37) naar `/health`. Gaat dat twee keer op rij mis, met vijf minuten ertussen, dan opent
de Action een issue "Storing: api.regenapp.nl" met het label `storing`. Daarin staat wat er mis is (server
onbereikbaar, of welke KNMI-bron of welk model te oud is) en waar je moet kijken. De eigenaar van de repo wordt erin genoemd,
dus GitHub stuurt een melding. Zolang de storing duurt, komt er geen nieuw issue bij. Is het weer in orde, dan
sluit de Action het issue met een opmerking. Een storing geeft dus één melding bij het begin en één bij het einde.

- **Proberen zonder iets te veranderen:** `python -I .github/scripts/bewaking.py --droog`
  (met `--url …/bestaat-niet --wacht 0` om een storing na te bootsen).
- **Met de hand starten:** `gh workflow run bewaking.yml` (of met `-f url=… -f wacht=0` om te testen).
- **Let op:** GitHub zet geplande workflows in een openbare repo uit na 60 dagen zonder commits, en mailt dat
  vooraf. De Action weer aanzetten kan onder Actions. Een geplande run kan ook een paar minuten later starten.

## Vergelijken met Buienradar

`python -I tools/vergelijk_buienradar.py --api http://127.0.0.1:8080` legt de radar van de backend vakje voor vakje
naast Buienradar. Op 30 november 2026 was het droog, dus of de buien op dezelfde minuut vallen is nog niet getoetst.
Draai het bij de eerstvolgende bui.

## Nog niet gedaan (zie het stappenplan)

- ~~De server zelf~~: staat sinds 1 december 2026 (zie hierboven).
- ~~De live meldingen (MQTT)~~: getest op 1 december 2026, lokaal en op de server.
- ~~Bewaking die een seintje geeft als `/health` faalt~~: zie "Bewaking" hierboven (2 december 2026).
- ~~De app standaard naar de backend laten wijzen~~: versie 42, 1 december 2026.
- ~~Metingen bewaren (fase 2, stap 1)~~: zie "Metingen bewaren" (3 december 2026).
- ~~De rest van fase 2~~: HARMONIE, het HARMONIE-ensemble en het ECMWF-ensemble draaien sinds 3 december op de server
  (zie "Modellen"); zoeken gaat via PDOK (app versie 44). Sinds app-versie 53 zijn ze de standaard, tellen ze mee in
  `/health` en is Open-Meteo eruit. Nog te doen: de temperatuur van HARMONIE corrigeren zodra er genoeg bewaarde runs
  en metingen zijn.
