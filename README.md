# Scripts voor ArcGIS Enterprise (publiceren en relaties)

Scripts om een kaart uit ArcGIS Pro te publiceren als **map image-service** op een federated ArcGIS Server, en die veilig te **overschrijven**. Er staan geen organisatie-specifieke namen in. De echte waarden vul je zelf in, in de werkomgeving.

Gemaakt voor ArcGIS Pro 3.3, ArcGIS API for Python 2.3 en Python 3.11.

> Deze repository is openbaar. Zet hier nooit servernamen, accounts, item-ID's, wachtwoorden of data, ook niet tijdelijk. Alles blijft zichtbaar in de geschiedenis.

## Wat gebruik je

| Bestand | Status | Gebruik |
|---|---|---|
| **`publiceren_cellen.md`** | **Getest in een echte omgeving**; de nieuwe automatische stap 0 en de nacontrole per laag zijn getest met een nagebootste omgeving | De standaard. Kopieer de cellen van stap 0 tot en met 4 in een nieuw Pro-notebook en vul stap 0 in |
| **`relaties_cellen.md`** | Getest met een nagebootste portal (in Pro en in VS Code) | Overzicht van wat wat gebruikt (app → web map → service → laag), met kapotte verwijzingen en verwijzingen naar een andere omgeving. Maakt een HTML-pagina en JSON. Leest alleen |
| `kladblok.md` | – | Tijdelijke stukjes tekst en code om te kopiëren |
| `bibliotheek/` | Alleen getest met een nagebootste omgeving | Dezelfde werkwijze als losse functies (`.py`) met een instellingenbestand. Voor later, als meerdere mensen of projecten het gebruiken |

## Werken vanuit VS Code (buiten ArcGIS Pro)

De cellen werken in een notebook **in Pro** én in **VS Code** met de Python van ArcGIS Pro (`arcgispro-py3`).

- **In Pro** pakken ze het open project (`CURRENT`) en de aanmelding van Pro (`GIS("home")`).
- **Buiten Pro** bestaat `CURRENT` niet. De automatische stap 0 zoekt dan het **enige `.aprx`** in de map (de repo) of gebruikt `PROJECT = r"pad\naar\project.aprx"`, en meldt aan met `GIS("pro")`.
- ArcGIS Pro moet op die computer **aangemeld** zijn bij de juiste portal; anders kan er niet gepubliceerd worden.
- **Sla het project eerst op in Pro** (Ctrl+S): buiten Pro leest het script de opgeslagen versie van het `.aprx`.
- Zet uitvoer nooit in git: `publiceren/`, `relaties/`, `*.sd`, `*.sddraft`, `*.csv` horen in `.gitignore`. Ook geen data (`.gdb`) en geen `.sde`-bestanden met wachtwoorden in de repository.

## Teaminstellingen: één keer vastleggen

Leg de omgevingen één keer vast in `config/geo_omgevingen.json` van de teamrepo (voorbeeld: `voorbeeld_geo_omgevingen.json`). Stap 0 van publiceren én relaties zoekt dat bestand zelf op (vanaf de notebookmap omhoog tot de root van de repo). Dan hoeft niemand `OMGEVINGEN` in de cel in te vullen. Een ingevulde regel in de cel gaat voor het bestand; stap 0 toont waar de omgevingen vandaan komen (`Omgevingen uit: …`). Het bestand bevat alleen hostnamen, servers en mappen, geen wachtwoorden of tokens.

## Werkwijze publiceren (publiceren_cellen.md)

1. **Stap 0:** gebruik bij voorkeur de **automatische stap 0** (vervangt 0 en 0b). `OMGEVINGEN` vul je één keer in; daarna hoef je meestal niets in te vullen. De cel leest de rest zelf en stopt met uitleg bij twijfel:
   - project (in Pro het open project, in VS Code het enige `.aprx` in de map of één map dieper), portal, account en versies (Pro, `arcgis`, Python, Portal, rol, user type);
   - **bedoeld tegen gelezen:** `BEDOELD` leeg volgt de aanmelding in Pro, maar alleen op test. Staat Pro op productie, dan STOP tot jij bewust `BEDOELD = "PRD"` zet. Vul je `BEDOELD` in en wijkt de aanmelding af, dan ook STOP;
   - de kaart (alleen 2D-kaarten) en **alle lagen en tabellen** met aantallen (met definition query, zonder invloed van een selectie). Kapotte bronnen, lagen uit een service, `memory`-lagen en dubbele namen geven een STOP;
   - het bestaande item, bij **alle eigenaren**: bestaat het alleen bij een ander account, dan STOP (overschrijven kan alleen de eigenaar);
   - bij overschrijven komen **server, servermap en servicenaam uit het bestaande item**, want die moeten exact gelijk zijn. Bij een nieuwe publicatie wordt de servicenaam veilig gemaakt (alleen letters, cijfers en `_`);
   - **overschrijven alleen bewust:** bestaat het item al, dan mag de proef meteen, maar uploaden pas na `OVERSCHRIJVEN = True`;
   - **feature access wordt overgenomen** van de bestaande service (`FEATURE_ACCESS = None`). Wijkt jouw keuze af (bijvoorbeeld uit terwijl er een feature layer is, wat apps zou breken), dan STOP. Bewust wijzigen alleen na afspraak met `FEATURE_ACCESS_WIJZIGEN = True`;
   - **samenvatting, beschrijving, tags, credits en gebruiksbeperkingen** van het bestaande item gaan mee in het pakket, zodat ze bij overschrijven niet leeg worden.
   
   De handmatige stap 0 kan nog steeds: `ITEM_ID` leeg = nieuw, ingevuld = overschrijven.
2. **Stap 1:** laadt de functies.
3. **Stap 2:** controleert portal en account, en geeft advies: nieuw of overschrijven.
4. **Stap 3:** maakt altijd eerst het pakket lokaal. Uploadt alleen bij `UITVOEREN = True`.
5. **Stap 4:** nacontrole van item, toegang en per laag en tabel het aantal rijen online tegen lokaal.

Wat er bewaard wordt (naast het Pro-project):

| Map of bestand | Inhoud |
|---|---|
| `publiceren/proef/` | Het laatste proefpakket per service. Een nieuwe proef vervangt de vorige; er is niets mee geüpload |
| `publiceren/archief/*.sd` en `.sddraft` | Elk pakket dat **echt geüpload** is, met tijdstempel. Een pakket van het type *vervanging* kan later teruggezet worden |
| `publiceren/archief/*_voor.json` | **Voor-foto** vlak vóór elk overschrijven: itemgegevens, delen, en de instellingen van map- en feature service. Klein (KB's), ook voor services die eerder met de hand gepubliceerd zijn |
| `publiceren/registratie.csv` | Eén regel per upload: naam, datum, tijd, omgeving, account, wat, item-ID |

Er wordt in het archief nooit iets verwijderd. Let op: bij data uit een geregistreerde database (SDE) bevat een pakket alleen verwijzingen; terugzetten herstelt dan de kaart en instellingen, niet de rijen in de database.

## Wat het nu kan

- Elke kaart met **tabellen en/of lagen met geometrie**, uit een file geodatabase of een enterprise geodatabase (SDE).
- **Nieuw publiceren**, met een stop als de titel al bestaat.
- **Overschrijven** met behoud van item-ID, waarbij het pakket als *vervanging* wordt gemaakt.
- **Feature access** (optioneel): een feature layer naast de map image, standaard alleen `Query` (lezen). Vereist data uit een **bij de server geregistreerde database**: bij lokale of niet-geregistreerde data weigert de controle het pakket (fout 00232) en wordt er niets geüpload.
- **Gegevensbron:** geregistreerde data wordt **verwezen**, en niet-geregistreerde data wordt **gekopieerd** naar de server (`copyDataToServer = False`).

## Nog niet (vervolgstappen)

| Onderdeel | Toelichting |
|---|---|
| Hosted feature layer of hosted table | Andere route: `HOSTING_SERVER` met `FEATURE`. De data wordt een kopie in de portal |
| Terugzetten naar een vorige versie | Kan met elk gearchiveerd pakket van het type *vervanging*. Een cel volgt |
| Portalmap aanmaken of item verplaatsen | Het item komt nu in de hoofdmap als de portalmap nog niet bestaat |
| Instellingen per omgeving (JSON) | Voor OTAP, zodat dezelfde code naar meerdere omgevingen kan |
| Tabellen lezen en bewerken in de database | Met `arcpy.da` in een edit sessie, met proefstand en backup |
