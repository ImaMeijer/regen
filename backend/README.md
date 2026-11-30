# Regen · backend (fase 1)

De eigen server van de Regen-app. Hij haalt de **radarverwachting**, de **10-minutenmetingen** en de
**weerwaarschuwingen** rechtstreeks bij het KNMI Data Platform en geeft per plek één JSON terug. Daarmee vervalt
Buienradar, dat mobiele apps alleen met toestemming toestaat (audit F5). De modellen (HARMONIE, ICON-D2 en de
ensembles) komen voorlopig nog van Open-Meteo; die volgen in fase 2.

Alles staat in UTC. De app blijft zo dom als nu: de backend zoekt de juiste radarpixel en de stations in de buurt op,
en de app kiest daaruit wat hij toont, met de regels die hij al had.

## Bronnen (KNMI, CC BY 4.0)

| Bron | Dataset | Bestand | Nieuw |
|---|---|---|---|
| Radarverwachting, 2 uur | `radar_forecast` 2.0 | HDF5, ±290 kB: 25 beelden van 5 minuten op 1 km | elke 5 min, ±2,5 min na de tijd |
| Metingen | `10-minute-in-situ-meteorological-observations` 1.0 | NetCDF4, ±160 kB, alle stations | elke 10 min, ±3,5 min na de tijd |
| Waarschuwingen | `KNMI-public-weather-warnings` 1.0 | JSON, volledige momentopname | bij elke wijziging en dagelijks 05:30 UTC |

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

## API

- `GET /v1/point?lat=52.37&lon=4.90` → JSON met `nowcast` (vakjes `start` + `mmh`), `observations` (stations met
  afstand) en `warnings` (`active`), elk met bestand en tijden; `null` voor een bron die er niet is. Coördinaten worden
  op 3 decimalen afgerond (±100 m). `Cache-Control: max-age=60`, CORS open voor GET.
- `GET /health` → per bron de leeftijd en de laatste fout; `503` als een bron te oud is (radar 20 min, metingen 40 min,
  waarschuwingen 26 uur). Bedoeld voor de bewaking (F19).

## Lokaal draaien

```
cd backend
python -m pip install -e .[dev]
python -m pytest
python -m regen_backend fetch      # haalt van elke bron het nieuwste bestand naar data/
python -m regen_backend serve      # http://127.0.0.1:8080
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

## Vergelijken met Buienradar

`python -I tools/vergelijk_buienradar.py --api http://127.0.0.1:8080` legt de radar van de backend vakje voor vakje
naast Buienradar. Op 30 november 2026 was het droog, dus of de buien op dezelfde minuut vallen is nog niet getoetst.
Draai het bij de eerstvolgende bui.

## Nog niet gedaan (zie het stappenplan)

- De server zelf: een VPS in de EU met Cloudflare ervoor (accounts en sleutels regelt Ima).
- De live meldingen (MQTT) zijn gebouwd maar nog niet getest: daarvoor is de meldingensleutel nodig.
- Bewaking die een seintje geeft als `/health` faalt.
- De app standaard naar de backend laten wijzen zodra die live staat.
