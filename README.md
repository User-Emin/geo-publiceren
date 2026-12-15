# Publiceren naar ArcGIS Enterprise met Python

Algemene scripts om een kaart uit ArcGIS Pro te publiceren als **map image-service** op een federated ArcGIS Server, en die veilig te **overschrijven** of **terug te zetten**. Er staan geen organisatie-specifieke namen in: alle waarden komen uit een instellingenbestand dat lokaal blijft.

Gemaakt voor ArcGIS Pro 3.3, ArcGIS API for Python 2.3 en Python 3.11.

## Bestanden

| Bestand | Wat |
|---|---|
| `geo_basis.py` | Algemene bouwstenen: instellingen laden, verbinden en controleren, items zoeken, backup, tellen, registratie |
| `geo_publiceren.py` | Advies, pakket maken, publiceren of overschrijven, nacontrole, terugzetten |
| `publiceren_sjabloon.ipynb` | Notebook dat de functies stap voor stap gebruikt |
| `instellingen_voorbeeld.json` | Voorbeeld van de instellingen (zonder echte waarden) |

## Eerste keer instellen

1. Zet `geo_basis.py`, `geo_publiceren.py` en `publiceren_sjabloon.ipynb` in de projectmap van je ArcGIS Pro-project (de map met het `.aprx`).
2. Kopieer `instellingen_voorbeeld.json` naar `instellingen_<OMGEVING>.json`, bijvoorbeeld `instellingen_TEST.json`, en vul de echte waarden in.
3. Zet de lagen en tabellen die je wilt publiceren in de kaart die je bij `kaart` noemt.
4. Zet in de kaarteigenschappen **Allow assignment of unique numeric IDs for sharing web layers** aan.
5. Open `publiceren_sjabloon.ipynb` in Pro en draai de cellen van boven naar beneden.

## Instellingen

| Sleutel | Betekenis |
|---|---|
| `omgeving` | Naam van de omgeving, komt in de registratie |
| `portal_host` | Hostnaam van de portal; het script stopt bij een andere portal |
| `account` | Account dat moet zijn aangemeld; het script stopt bij een ander account |
| `naam` | Titel van het item en naam van de service |
| `kaart` | Naam van de kaart in het Pro-project |
| `server` | URL van de federated server |
| `servermap` | Map op de server (komt in de service-URL) |
| `portalmap` | Map in de portal-inhoud van het account |
| `samenvatting`, `tags` | Metadata van het item |
| `item_id` | Leeg bij een nieuwe publicatie; daarna het ID invullen voor overschrijven en nacontrole |
| `tabellen` | Voor de nacontrole: naam in de service → lokaal pad. Leeg pad = zelfde naam in de standaard-geodatabase |

## Veiligheid

- Elke cel die iets verandert, staat standaard op `UITVOEREN = False`. Dan wordt alleen lokaal een pakket gemaakt.
- `publiceer(..., "nieuw")` stopt als de titel al bestaat, bij welke eigenaar dan ook.
- `publiceer(..., "overschrijven")` werkt alleen op het item uit `item_id`, van het juiste account en met de juiste titel. Het item-ID blijft gelijk.
- Elk pakket wordt met tijdstempel bewaard in `publiceren/archief` en nooit overschreven.
- `terugzetten()` accepteert alleen pakketten van het type *vervanging*.
- Elke upload komt in `publiceren/registratie.csv`.
- Er wordt nooit iets verwijderd.
- Wis de notebook-uitvoer voordat je het notebook deelt.

## Getest en nog te controleren

Getest met een nagebootste ArcGIS-omgeving: nieuw publiceren, de naamcontrole, overschrijven met behoud van item-ID, de nacontrole, het archief, terugzetten en de registratie. De werkwijze zelf is ook in een echte omgeving getest met losse notebookcellen.

Nog te controleren bij het eerste echte gebruik:
- Bij overschrijven moet `maak_pakket` als type **vervanging** tonen.
- Het aanmaken van de portalmap en het verplaatsen van het item. Lukt dat niet, dan geeft het script een melding en blijft het item in de hoofdmap.
- De nacontrole met lagen die geometrie hebben (tot nu toe getest met een tabel).

## Ophalen in een omgeving zonder git

1. Open deze repository in de browser van je werkomgeving.
2. Klik op een bestand en kies **Download raw file**.
3. Zet `geo_basis.py`, `geo_publiceren.py` en `publiceren_sjabloon.ipynb` in de projectmap.
4. Maak daar zelf `instellingen_<OMGEVING>.json` aan. Echte instellingen komen **nooit** in deze repository; `.gitignore` houdt ze buiten.

Bij een nieuwe versie vervang je alleen de `.py`-bestanden. Je instellingen en archief blijven staan.
