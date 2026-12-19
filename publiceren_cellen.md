# Cellen voor het publicatie-notebook

Elke stap heeft twee blokken: eerst de **uitleg** (tekstcel), dan de **code** (codecel).
Kopieer een blok met het kopieer-icoon rechtsboven in het blok.

> Openbare repository: hier staan geen echte waarden. De `[ ]`-plekken in stap 0 vul je zelf in.

---

## Controle – uitleg

```text
## Controle – Python, ArcGIS en aanmelding (leest alleen)
Draai dit als eerste in een nieuw notebook. Laat zien welke Python (moet arcgispro-py3 zijn), welke versies, welke portal actief is in ArcGIS Pro en als wie je bent aangemeld. ANONIEM of fout 002119 = eerst rechtsboven in ArcGIS Pro op Sign in.
```

## Controle – code

```python
import sys, arcpy, arcgis
from arcgis.gis import GIS

print("Python :", sys.executable)
print("Versies:", "Pro", arcpy.GetInstallInfo()["Version"], "| arcgis", arcgis.__version__)
print("Actieve portal in Pro:", arcpy.GetActivePortalURL())
gis = GIS("pro")
me = gis.users.me
print("Verbonden met:", gis.url)
print("Aangemeld als:", me.username if me else "ANONIEM - eerst Sign in in ArcGIS Pro")
```

---

## Hulp: server en mappen – uitleg

```text
## Hulp – server, servermap en portalmap vinden (leest alleen)
Draai na de controlecel. Leest uit je bestaande items op welke server(s) en in welke servermappen ze staan, en welke portalmappen je hebt. Daarmee vul je OMGEVINGEN in stap 0 in. Er wordt niets gewijzigd.
```

## Hulp: server en mappen – code

```python
import re, textwrap
from urllib.parse import urlparse
from collections import Counter
from arcgis.gis import GIS

gis = GIS("pro")
me = gis.users.me
if me is None:
    raise RuntimeError("STOP - anoniem: eerst Sign in in ArcGIS Pro")
HOST = urlparse(gis.url).hostname
print("Portal :", gis.url, "| account:", me.username)

TEST = re.compile(r"test|demo|poc|proef|sandbox|tijdelijk|tmp", re.I)
def _toon(namen):
    namen = sorted(namen, key=str.lower)
    tekst = ", ".join(f"*{n}*" if TEST.search(n) else n for n in namen)
    print(textwrap.fill(tekst, 100, initial_indent="    ", subsequent_indent="    "))
    proef = [n for n in namen if TEST.search(n)]
    print("    -> test/demo-achtig:", ", ".join(proef) if proef else "geen")

# 1. Welke servers van DEZE portal komen voor in je services (externe servers tellen niet mee)
servers = Counter()
for it in gis.content.search(query=f"owner:{me.username}", max_items=1000):
    url = getattr(it, "url", "") or ""
    if "/rest/services/" in url and urlparse(url).hostname == HOST:
        servers[f"https://{HOST}{urlparse(url).path.split('/rest/services/', 1)[0]}"] += 1

# 2. Per server de echte mappenlijst van de server zelf (volledig, geen grens van 1000 items)
for server in sorted(servers):
    try:
        info = gis._con.get(f"{server}/rest/services", {"f": "json"})
        mappen = [m for m in info.get("folders", []) if m not in ("System", "Utilities")]
        print(f"\nSERVER {server}  ({len(info.get('services', []))} services in root, {len(mappen)} mappen)")
    except Exception as fout:
        print(f"\nSERVER {server}: mappen niet op te vragen ({type(fout).__name__}); vraag je collega")
        continue
    _toon(mappen)

mapnamen = [(f.get("title") if isinstance(f, dict) else getattr(f, "name", str(f))) for f in (me.folders or [])]
print(f"\nPORTALMAP ({len(mapnamen)} mappen in My Content van {me.username}):")
_toon(mapnamen)
if not servers:
    print("\nGeen services van deze portal gevonden: vraag je collega de federated server-URL.")
```

---

## Hulp: eerdere publicatie zoeken – uitleg

```text
## Hulp – eerdere publicatie zoeken (leest alleen)
Zoekt items met ZOEK in de titel (standaard alleen van jouw account; ALLE_EIGENAREN = True zoekt breder) en toont type, eigenaar, server, servermap, portalmap en datum. Zo zie je waar een eerdere publicatie terechtkwam, als voorbeeld voor OMGEVINGEN in stap 0.
```

## Hulp: eerdere publicatie zoeken – code

```python
from datetime import datetime
from urllib.parse import urlparse
from arcgis.gis import GIS

ZOEK = "publicatie"      # deel van de titel
ALLE_EIGENAREN = False   # True = ook items van andere accounts

gis = GIS("pro")
me = gis.users.me
if me is None:
    raise RuntimeError("STOP - anoniem: eerst Sign in in ArcGIS Pro")
mapnamen = {f.get("id"): f.get("title") for f in (me.folders or []) if isinstance(f, dict)}
q = f'title:"{ZOEK}"' + ("" if ALLE_EIGENAREN else f" AND owner:{me.username}")
gevonden = gis.content.search(query=q, max_items=20)
print(f"{len(gevonden)} item(s) met '{ZOEK}' in de titel" + ("" if ALLE_EIGENAREN else f" van {me.username}") + "\n")
for i in gevonden:
    url = getattr(i, "url", "") or ""
    server = servermap = "-"
    if "/rest/services/" in url:
        voor, na = urlparse(url).path.split("/rest/services/", 1)
        delen = [d for d in na.split("/") if d]
        server = f"https://{urlparse(url).hostname}{voor}"
        servermap = delen[0] if len(delen) == 3 else "(root)"
    portalmap = (mapnamen.get(getattr(i, "ownerFolder", None), "(hoofdmap)")
                 if i.owner == me.username else "(map van " + i.owner + ")")
    ms = getattr(i, "modified", None)
    datum = f"{datetime.fromtimestamp(ms / 1000):%d-%m-%Y %H:%M}" if ms else "-"
    print(f"{i.title} | {i.type} | eigenaar: {i.owner}")
    print(f"   SERVER: {server} | SERVERMAP: {servermap} | PORTALMAP: {portalmap}")
    print(f"   ID: {i.id} | gewijzigd: {datum}")
```

---

## Hulp: item-eigenschappen – uitleg

```text
## Hulp – eigenschappen per item tonen (leest alleen)
Toont per item alles wat telt: titel, type, eigenaar, map, delen, datums, URL, samenvatting, beschrijving, tags, credits, gebruiksvoorwaarden, en van de service zelf de lagen, tabellen, capabilities en coördinatensysteem. Plus wat ervan afhangt (webkaarten, apps). Zoek op ITEM_IDS of op ZOEK in de titel. Er wordt niets gewijzigd.
```

## Hulp: item-eigenschappen – code

```python
import re
from datetime import datetime
from arcgis.gis import GIS

ITEM_IDS = []          # bijv. ["<item-id>"]; leeg = zoek op ZOEK
ZOEK = ""              # deel van de titel; leeg + geen ID's = het item uit stap 0 (ITEM_ID)
ALLE_EIGENAREN = True  # False = alleen eigen items
MAX = 10

gis = GIS("pro")
me = gis.users.me
if me is None:
    raise RuntimeError("STOP - anoniem: eerst Sign in in ArcGIS Pro")
mapnamen = {f.get("id"): f.get("title") for f in (me.folders or []) if isinstance(f, dict)}

def _datum(ms):
    return f"{datetime.fromtimestamp(ms / 1000):%d-%m-%Y %H:%M}" if ms else "-"
def _kort(t, n=160):
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t or "")).strip()
    return (t[:n] + "...") if len(t) > n else (t or "-")
def _gedeeld(it):
    try:
        sw = it.shared_with
        groepen = [getattr(g, "title", str(g)) for g in sw.get("groups", [])]
        return ("iedereen" if sw.get("everyone") else "organisatie" if sw.get("org") else "privé") + \
               (f" + groepen: {', '.join(groepen)}" if groepen else "")
    except Exception:
        return getattr(it, "access", "?")

if ITEM_IDS:
    items = [i for i in (gis.content.get(x) for x in ITEM_IDS) if i is not None]
elif ZOEK:
    q = f'title:"{ZOEK}"' + ("" if ALLE_EIGENAREN else f" AND owner:{me.username}")
    items = gis.content.search(query=q, max_items=MAX)
elif globals().get("ITEM_ID"):
    items = [gis.content.get(ITEM_ID)]
else:
    raise RuntimeError("STOP - vul ITEM_IDS of ZOEK in (of draai eerst stap 0 bij een bestaand item)")
print(f"{len(items)} item(s)\n")

for it in items[:MAX]:
    print("=" * 70)
    print(f"{it.title}  |  {it.type}  |  ID {it.id}")
    map_ = mapnamen.get(getattr(it, "ownerFolder", None), "(hoofdmap)") if it.owner == me.username else "-"
    print(f"  Eigenaar  : {it.owner}  | portalmap: {map_}  | gedeeld: {_gedeeld(it)}")
    print(f"  Datums    : gemaakt {_datum(it.created)}  | gewijzigd {_datum(it.modified)}")
    print(f"  URL       : {getattr(it, 'url', None) or '-'}")
    print(f"  Samenvat. : {_kort(it.snippet)}")
    print(f"  Beschr.   : {_kort(it.description)}")
    print(f"  Tags      : {', '.join(it.tags or []) or '-'}")
    print(f"  Credits   : {_kort(it.accessInformation, 80)}")
    print(f"  Voorwaarden: {_kort(it.licenseInfo, 80)}")
    print(f"  Beveiligd tegen verwijderen: {getattr(it, 'protected', '?')}")
    url = getattr(it, "url", "") or ""
    if url.rstrip("/").endswith(("MapServer", "FeatureServer")):
        try:
            s = gis._con.get(url, {"f": "json"})
            lagen = [f"{l['id']}:{l['name']}" for l in s.get("layers", [])]
            tabellen = [f"{t['id']}:{t['name']}" for t in s.get("tables", [])]
            sr = (s.get("spatialReference") or {})
            print(f"  Service   : {'/'.join(url.rstrip('/').split('/')[-3:-1])} | capabilities: {s.get('capabilities', '-')}"
                  f" | max. records: {s.get('maxRecordCount', '-')} | EPSG {sr.get('latestWkid', sr.get('wkid', '-'))}")
            print(f"  Lagen     : {', '.join(lagen) or '-'}")
            print(f"  Tabellen  : {', '.join(tabellen) or '-'}")
        except Exception as fout:
            print(f"  Service   : niet op te vragen ({type(fout).__name__})")
    try:
        afh = it.dependent_to()
        lijst = afh.get("list", []) if isinstance(afh, dict) else afh
        namen = [f"{getattr(x, 'title', x)} ({getattr(x, 'type', '?')})" for x in lijst][:10]
        print(f"  Gebruikt in: {', '.join(namen) if namen else 'niets gevonden'}")
    except Exception:
        print("  Gebruikt in: niet op te vragen")
print("=" * 70)
```

---

## Stap 0 – uitleg

```text
## 0 – Instellingen
Pas alleen deze cel aan. Altijd eerst draaien, ook na heropenen. ITEM_ID leeg = nieuwe publicatie; ingevuld = overschrijven. FEATURE_ACCESS = True voegt een feature layer toe (standaard alleen Query = lezen). Let op: werkt alleen met data uit een database die geregistreerd is bij de server; met lokale data stopt stap 3 en wordt er niets geüpload.
```

## Stap 0 – code

```python
OMGEVING   = "[OMGEVING]"
MEDEWERKER = "[JOUW NAAM]"
PORTAL     = "[PORTAL-HOSTNAAM]"
ACCOUNT    = "[PUBLICATIE-ACCOUNT]"
NAAM       = "[TITEL VAN HET ITEM]"
KAART      = "Map"
TABEL      = "[NAAM VAN TABEL IN DE KAART]"
SERVER     = "https://[PORTAL-HOSTNAAM]/[SERVERPAD]"
SERVERMAP  = "[SERVERMAP]"
PORTALMAP  = "[PORTALMAP]"
ITEM_ID    = ""
FEATURE_ACCESS = False      # True = ook een feature layer naast de map image
FEATURE_RECHTEN = "Query"   # "Query" = alleen lezen. Bewerken pas na akkoord.
print("Instellingen geladen:", OMGEVING, "|", NAAM, "|", SERVER, "|", SERVERMAP,
      "| feature access:", FEATURE_ACCESS, FEATURE_RECHTEN if FEATURE_ACCESS else "")
```

---

## Stap 0 AUTOMATISCH – uitleg (alternatief: vervangt stap 0 én 0b)

```text
## 0 – Instellingen en omgevingscheck (automatisch, leest alleen)
Meestal hoef je niets in te vullen. De cel leest zelf: project, portal, account, versies, kaart, alle lagen en tabellen met aantallen, en of het item al bestaat (dan servicenaam, servermap, feature access en beschrijving/tags van dat item). BEDOELD leeg = volg de aanmelding in Pro, maar productie alleen met BEDOELD = "PRD". Bestaat het item al, dan uploadt stap 3 pas na OVERSCHRIJVEN = True. Bij twijfel: STOP met uitleg, nooit gokken.
```

## Stap 0 AUTOMATISCH – code

```python
import sys, re, json, getpass
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
import arcpy, arcgis
from arcgis.gis import GIS

# ---- Jouw keuzes ----
BEDOELD = ""      # leeg = volg de aanmelding in Pro (alleen test). Productie alleen met "PRD".
NAAM    = ""      # leeg = de naam van de kaart
KAART   = ""      # leeg = de enige 2D-kaart in het project
PROJECT = ""      # leeg = in Pro het open project; in VS Code het enige .aprx in deze map, één map dieper, of in de repo
OVERSCHRIJVEN = False     # bestaat het item al: uploaden pas als dit True is
FEATURE_ACCESS  = None    # None = overnemen van de bestaande service (nieuw: uit); True/False = zelf kiezen
FEATURE_RECHTEN = None    # None = overnemen (nieuw: "Query" = alleen lezen)
FEATURE_ACCESS_WIJZIGEN = False  # alleen True na afspraak met de eigenaar: bestaande feature access aan/uit of andere rechten

# ---- Eén keer invullen per omgeving (hostnaam of volledige portal-URL mag allebei) ----
OMGEVINGEN = {
    "[TEST-PORTAL-HOSTNAAM]": {"OMGEVING": "OTA", "SERVER": "https://[TEST-PORTAL-HOSTNAAM]/[SERVERPAD]",
                               "SERVERMAP": "[SERVERMAP]", "PORTALMAP": "[PORTALMAP]"},
    "[PRD-PORTAL-HOSTNAAM]":  {"OMGEVING": "PRD", "SERVER": "https://[PRD-PORTAL-HOSTNAAM]/[SERVERPAD]",
                               "SERVERMAP": "[SERVERMAP]", "PORTALMAP": "[PORTALMAP]"},
}

# ---- Vanaf hier niets aanpassen ----
def _stop(tekst):
    raise RuntimeError("STOP - " + tekst)

def _gedeelde_omgevingen(naam="geo_omgevingen.json"):
    """Teaminstellingen: config/{naam} in de repo. Eén keer vastgelegd, iedereen leest het; niets in te vullen."""
    for map_ in [Path.cwd(), *Path.cwd().parents]:
        for pad in (map_ / "config" / naam, map_ / naam):
            if pad.is_file():
                try:
                    data = json.loads(pad.read_text(encoding="utf-8-sig"))
                except ValueError as fout:
                    raise RuntimeError(f"STOP - {pad} is geen geldige JSON: {fout}") from None
                return pad, {k: v for k, v in data.items() if not str(k).startswith("_")}
        if (map_ / ".git").exists():   # niet verder zoeken dan de repo
            break
    return None, {}

_bron, _gedeeld = _gedeelde_omgevingen()
_eigen = {k: v for k, v in OMGEVINGEN.items() if "[" not in str(k)}   # ingevulde regels in de cel gaan voor
OMGEVINGEN = {**_gedeeld, **_eigen}
OMGEVINGEN_BRON = " + ".join(x for x in (str(_bron) if _bron else "", "eigen regels in de cel" if _eigen else "") if x) \
                  or "nog niets ingevuld"

def _host(waarde):
    w = str(waarde or "").strip().lower()
    if "[" in w:          # nog niet ingevulde [plek]
        return w
    try:
        return (urlparse(w if "://" in w else "https://" + w).hostname or "").strip(".")
    except ValueError:
        return w

def _omgeving(w):
    w = str(w or "").strip().upper()
    return {"T": "OTA", "TEST": "OTA", "O": "OTA", "A": "OTA", "ACC": "OTA",
            "P": "PRD", "PROD": "PRD", "PRODUCTIE": "PRD"}.get(w, w)

def _tel(obj):
    """Aantal rijen zoals de service ze toont: met definition query, zonder invloed van een selectie.
    None = niet te tellen zonder de selectie in Pro (maak de selectie leeg en draai opnieuw)."""
    dq = (getattr(obj, "definitionQuery", "") or "").strip()
    try:
        if dq:
            with arcpy.da.SearchCursor(obj.dataSource, ["OID@"], where_clause=dq) as c:
                return sum(1 for _ in c)
        return int(arcpy.management.GetCount(obj.dataSource)[0])
    except Exception:
        selectie = obj.getSelectionSet() if hasattr(obj, "getSelectionSet") else None
        return None if selectie else int(arcpy.management.GetCount(obj)[0])

# 1. Project: in Pro het open project, buiten Pro (VS Code) een .aprx op schijf
try:
    arcpy.mp.ArcGISProject("CURRENT")
    IN_PRO = True
except OSError:
    IN_PRO = False
VERBINDING = "home" if IN_PRO else "pro"
if not PROJECT:
    if IN_PRO:
        PROJECT = "CURRENT"
    else:
        gevonden = sorted({p.resolve() for p in list(Path.cwd().glob("*.aprx")) + list(Path.cwd().glob("*/*.aprx"))
                           if ".backups" not in p.parts and not p.name.startswith("~")})
        if not gevonden:
            # Niet in de werkmap: zoek in de hele git-repo (bijv. src/arcgispro/<project>/<project>.aprx)
            wortel = next((p for p in [Path.cwd(), *Path.cwd().parents] if (p / ".git").exists()), None)
            if wortel:
                gevonden = sorted({p.resolve() for p in wortel.rglob("*.aprx")
                                   if not {".backups", ".git"} & set(p.parts) and not p.name.startswith("~")})
                if len(gevonden) == 1:
                    print("Project gevonden in de repo:", gevonden[0])
        if len(gevonden) != 1:
            # Niet (precies één) gevonden: laat ook de Pro-projecten van deze gebruiker zien, nieuwste eerst
            kandidaten = set()
            for patroon in ["Documents/ArcGIS/Projects/*/*.aprx", "Documents/Projects/*/*.aprx",
                            "OneDrive*/Documen*/ArcGIS/Projects/*/*.aprx", "OneDrive*/Documen*/Projects/*/*.aprx"]:
                try:
                    kandidaten |= {p.resolve() for p in Path.home().glob(patroon) if ".backups" not in p.parts}
                except OSError:
                    pass
            lijst = sorted(set(gevonden) | kandidaten, key=lambda p: p.stat().st_mtime, reverse=True)[:10]
            regels = "\n".join(f"   PROJECT = r\"{p}\"   (opgeslagen {datetime.fromtimestamp(p.stat().st_mtime):%d-%m-%Y %H:%M})"
                                for p in lijst) or "   (geen gevonden - zoek het .aprx in de Verkenner, Shift+rechtsklik > Copy as path)"
            _stop(f"buiten Pro {len(gevonden)} .aprx gevonden in de werkmap {Path.cwd()} (één map dieper en de repo meegezocht).\n"
                  f"Kies je project en zet die regel bovenaan bij 'Jouw keuzes':\n{regels}")
        PROJECT = str(gevonden[0])
aprx = arcpy.mp.ArcGISProject(PROJECT)

# 2. Verbinding: waar is Pro aangemeld, en is dat waar je heen wilt?
gis = GIS(VERBINDING)
me = gis.users.me
if me is None:
    _stop("anoniem - meld je eerst aan in ArcGIS Pro (rechtsboven, actieve portal)")
PORTAL = _host(gis.url)
try:
    actief = _host(arcpy.GetActivePortalURL())
except Exception:
    actief = PORTAL
if actief and actief != PORTAL:
    _stop(f"verbinding ({PORTAL}) is niet de actieve portal in Pro ({actief}); herstart de kernel en draai opnieuw")
cfg = {_host(k): v for k, v in OMGEVINGEN.items()}.get(PORTAL)
if cfg is None:
    _stop(f"Pro is aangemeld bij {PORTAL}; die staat niet in OMGEVINGEN (bron: {OMGEVINGEN_BRON}). Wissel in Pro "
          f"van portal, of leg '{PORTAL}' één keer vast in config/geo_omgevingen.json van de teamrepo")
leeg = [k for k, v in cfg.items() if "[" in str(v)]
if leeg:
    _stop(f"OMGEVINGEN voor {PORTAL} is nog niet ingevuld: {leeg}")
OMGEVING = _omgeving(cfg["OMGEVING"])
GEWENST = _omgeving(BEDOELD)
if not GEWENST and OMGEVING == "PRD":
    _stop(f"Pro is aangemeld bij PRODUCTIE ({PORTAL}). Wil je echt naar productie, zet dan BEDOELD = \"PRD\"; "
          f"anders wissel je in Pro naar de testportal")
if GEWENST and OMGEVING != GEWENST:
    _stop(f"je bedoelt {GEWENST}, maar Pro is aangemeld bij {OMGEVING} ({PORTAL}). "
          f"Wissel in Pro van portal, of pas BEDOELD aan")
BEVESTIG_PRD = OMGEVING == "PRD"   # kan alleen als jij BEDOELD = "PRD" hebt gezet
SERVER, SERVERMAP, PORTALMAP = cfg["SERVER"].rstrip("/"), cfg["SERVERMAP"], cfg["PORTALMAP"]
ACCOUNT, MEDEWERKER = me.username, getpass.getuser()

# 3. Versies vastleggen (welke functies en velden mogen we gebruiken)
try:
    PORTAL_VERSIE = gis.properties["currentVersion"]
except Exception:
    PORTAL_VERSIE = getattr(gis, "version", "?")
VERSIES = {"Pro": arcpy.GetInstallInfo().get("Version", "?"), "arcgis": arcgis.__version__,
           "Python": sys.version.split()[0], "Portal": PORTAL_VERSIE,
           "rol": getattr(me, "role", "?"), "user type": getattr(me, "userLicenseTypeId", "?")}

# 4. Kaart: precies één 2D-kaart, of de kaart die jij noemt
kaarten = [m for m in aprx.listMaps() if getattr(m, "mapType", "MAP") == "MAP"]
if not KAART:
    if len(kaarten) != 1:
        _stop(f"{len(kaarten)} 2D-kaarten in het project; vul KAART in: {[k.name for k in kaarten]}")
    KAART = kaarten[0].name
gekozen = [k for k in kaarten if k.name == KAART]
if len(gekozen) != 1:
    _stop(f"kaart '{KAART}' {len(gekozen)}x gevonden; 2D-kaarten: {[k.name for k in kaarten]}")
kaart = gekozen[0]

# 5. Bronnen: alle lagen en tabellen met data, met aantallen
BRONNEN, problemen = {}, []
for obj in list(kaart.listLayers()) + list(kaart.listTables()):
    if getattr(obj, "isGroupLayer", False) or getattr(obj, "isBasemapLayer", False):
        continue
    if hasattr(obj, "supports") and not obj.supports("DATASOURCE"):
        continue
    if getattr(obj, "isBroken", False):
        problemen.append(f"'{obj.name}' heeft een kapotte gegevensbron")
        continue
    if getattr(obj, "isWebLayer", False):
        problemen.append(f"'{obj.name}' komt uit een service; publiceer de bron, niet de service")
        continue
    if str(obj.dataSource).lower().startswith("memory"):
        problemen.append(f"'{obj.name}' staat alleen in het geheugen (memory)")
        continue
    if obj.name in BRONNEN:
        problemen.append(f"naam '{obj.name}' komt twee keer voor; geef lagen en tabellen unieke namen")
        continue
    is_tabel = not hasattr(obj, "isFeatureLayer")
    if is_tabel or obj.isFeatureLayer:
        BRONNEN[obj.name] = {"soort": "tabel" if is_tabel else "laag", "bron": obj.dataSource, "rijen": _tel(obj)}
    else:
        BRONNEN[obj.name] = {"soort": "raster/overig", "bron": obj.dataSource, "rijen": None}
if problemen:
    _stop("in kaart '" + KAART + "': " + "; ".join(problemen))
if not BRONNEN:
    _stop(f"kaart '{KAART}' heeft geen lagen of tabellen met data")
alleen = [n for n, b in BRONNEN.items() if b["soort"] == "tabel"]
TABEL = alleen[0] if len(alleen) == 1 else ""   # voor oudere cellen; de nacontrole gebruikt BRONNEN

# 6. Bestaand item? Zoek op titel bij alle eigenaren
def _zoek(titel):
    q = 'title:"' + titel.replace('"', '\\"') + '"'
    return [i for i in gis.content.search(query=q, max_items=100)
            if i.title == titel and i.type == "Map Service"]

if not NAAM:
    standaard = re.fullmatch(r"(map|kaart)\s*\d*", KAART.strip(), re.IGNORECASE)
    if standaard:
        # Naam = blijvende titel en service-URL: niet raden, wel een voorstel doen en de inhoud laten zien
        print(f"Kaart '{KAART}' bevat:")
        for n, b in BRONNEN.items():
            print(f"  {b['soort']:<6} {n}: {'-' if b['rijen'] is None else b['rijen']} rijen")
        voorstel = re.sub(r"_+", "_", re.sub(r"[^A-Za-z0-9_]", "_", Path(aprx.filePath).stem)).strip("_")[:120]
        bezet = _zoek(voorstel) if voorstel else []
        status = ("bestaat al bij " + ", ".join(sorted({i.owner for i in bezet}))) if bezet else "nog vrij"
        _stop(f"de kaart heet '{KAART}' (standaardnaam van Pro). De naam wordt de blijvende titel en service-URL, "
              f"dus die kies je zelf. Voorstel uit de projectnaam ({status}):\n    NAAM = \"{voorstel}\"\n"
              f"Plak die regel bij 'Jouw keuzes' (of een eigen naam) en draai opnieuw. De kaart hernoemen in Pro kan ook, "
              f"maar wijzigt het project.")
    NAAM = KAART
items = _zoek(NAAM)
eigen = [i for i in items if i.owner == ACCOUNT]
anderen = [i for i in items if i.owner != ACCOUNT]
if len(eigen) > 1:
    _stop(f"{len(eigen)} eigen items met titel '{NAAM}': {[i.id for i in eigen]}; overleg welke de juiste is")
if anderen and not eigen:
    _stop(f"'{NAAM}' bestaat al bij een andere eigenaar ({', '.join(sorted({i.owner for i in anderen}))}); "
          f"overschrijven kan alleen de eigenaar. Overleg, of kies een andere NAAM")
ITEM_ID = eigen[0].id if eigen else ""

# 7. Server, servermap en servicenaam: bij overschrijven uit het bestaande item (moet exact gelijk zijn)
if ITEM_ID:
    pad = urlparse(eigen[0].url or "").path
    if "/rest/services/" not in pad:
        _stop(f"item {ITEM_ID} heeft geen service-URL: {eigen[0].url}")
    voor, na = pad.split("/rest/services/", 1)
    delen = [d for d in na.split("/") if d]
    if len(delen) < 2 or delen[-1] != "MapServer":
        _stop(f"onverwachte service-URL: {eigen[0].url}")
    url_server = f"https://{urlparse(eigen[0].url).hostname}{voor}"
    if url_server.lower() != SERVER.lower() or (delen[0] if len(delen) == 3 else "") != SERVERMAP:
        print(f"LET OP: het item staat op {url_server} | map '{delen[0] if len(delen) == 3 else '(root)'}'; "
              f"OMGEVINGEN zegt {SERVER} | '{SERVERMAP}'. Overschrijven gebruikt die van het item.")
    SERVER = url_server
    SERVERMAP = delen[0] if len(delen) == 3 else ""
    DIENSTNAAM = delen[-2]
else:
    DIENSTNAAM = re.sub(r"_+", "_", re.sub(r"[^A-Za-z0-9_]", "_", NAAM)).strip("_")[:120]
    if not DIENSTNAAM:
        _stop(f"'{NAAM}' geeft geen geldige servicenaam (alleen letters, cijfers en _)")
    if DIENSTNAAM != NAAM:
        print(f"LET OP: servicenaam mag alleen letters, cijfers en _ bevatten: '{NAAM}' wordt '{DIENSTNAAM}'")
        if _zoek(DIENSTNAAM):
            _stop(f"er bestaat al een item '{DIENSTNAAM}'; vul NAAM daarmee in om te overschrijven")
        NAAM = DIENSTNAAM

# 8. Bestaand item: eigenschappen behouden en feature access overnemen of bewaken
BEHOUD, BESTAAND_FA, BESTAANDE_RECHTEN = {}, False, ""
if OVERSCHRIJVEN and not ITEM_ID:
    _stop(f"OVERSCHRIJVEN = True, maar er is geen eigen item '{NAAM}'; controleer NAAM of KAART")
if ITEM_ID:
    it = eigen[0]
    tags = getattr(it, "tags", None) or []
    BEHOUD = {k: v for k, v in {"summary": getattr(it, "snippet", None), "description": getattr(it, "description", None),
                                "tags": ", ".join(tags) if isinstance(tags, list) else tags,
                                "credits": getattr(it, "accessInformation", None),
                                "useLimitations": getattr(it, "licenseInfo", None)}.items() if v}
    fs_url = it.url.rsplit("/MapServer", 1)[0] + "/FeatureServer"
    fs_items = [i for i in gis.content.search(query=f"owner:{ACCOUNT} AND type:\"Feature Service\"", max_items=1000)
                if (i.url or "").rstrip("/").lower() == fs_url.lower()]
    try:
        from arcgis.features import FeatureLayerCollection
        caps = FeatureLayerCollection(fs_url, gis).properties.capabilities
        BESTAAND_FA = True
        BESTAANDE_RECHTEN = ",".join(sorted(r.strip() for r in str(caps).split(",") if r.strip()))
    except Exception:
        if fs_items:
            _stop(f"er hoort een feature layer bij ({fs_items[0].id}), maar de rechten zijn niet te lezen; overleg eerst")
if FEATURE_ACCESS is None:
    FEATURE_ACCESS = BESTAAND_FA
if FEATURE_RECHTEN is None:
    FEATURE_RECHTEN = BESTAANDE_RECHTEN if BESTAAND_FA else "Query"
if ITEM_ID and not FEATURE_ACCESS_WIJZIGEN:
    if bool(FEATURE_ACCESS) != BESTAAND_FA:
        _stop(f"de bestaande service heeft feature access {'AAN' if BESTAAND_FA else 'UIT'}, jij kiest "
              f"{'AAN' if FEATURE_ACCESS else 'UIT'}. " + ("Overschrijven zou de feature layer weghalen en apps die hem "
              "gebruiken breken. " if BESTAAND_FA else "") + "Laat FEATURE_ACCESS = None (overnemen), of na afspraak "
              "FEATURE_ACCESS_WIJZIGEN = True")
    if FEATURE_ACCESS and {r.strip() for r in FEATURE_RECHTEN.split(",")} != set(BESTAANDE_RECHTEN.split(",")):
        _stop(f"bestaande rechten {BESTAANDE_RECHTEN}, jij kiest {FEATURE_RECHTEN}. Laat FEATURE_RECHTEN = None "
              f"(overnemen), of na afspraak FEATURE_ACCESS_WIJZIGEN = True")

# 9. Overzicht
print(">>>", OMGEVING, "|", PORTAL, "| account:", ACCOUNT, "| medewerker:", MEDEWERKER)
print("Werkmap:", Path.cwd(), "<- controleer: is dit jouw eigen map/kloon?")
print("Omgevingen uit:", OMGEVINGEN_BRON)
print("Versies:", " | ".join(f"{k} {v}" for k, v in VERSIES.items()))
if IN_PRO:
    print("Project:", aprx.filePath, "| in Pro")
else:
    opgeslagen = datetime.fromtimestamp(Path(aprx.filePath).stat().st_mtime)
    print("Project:", aprx.filePath, f"| buiten Pro, opgeslagen {opgeslagen:%d-%m-%Y %H:%M} (eerst Ctrl+S in Pro!)")
print("Kaart  :", KAART)
for n, b in BRONNEN.items():
    rijen = b["rijen"] if b["rijen"] is not None else ("-" if b["soort"] == "raster/overig" else "? (selectie actief)")
    print(f"  {b['soort']:<6} {n}: {rijen} rijen | {b['bron']}")
if ITEM_ID:
    print("Actie  : OVERSCHRIJVEN item", ITEM_ID, "(bevestigd)" if OVERSCHRIJVEN else
          "<- upload pas na OVERSCHRIJVEN = True (proef mag nu al)")
    print("Behoud :", ", ".join(BEHOUD) or "geen beschrijving/tags op het item")
else:
    print("Actie  : NIEUWE publicatie")
print("Naam   :", NAAM, "| service:", DIENSTNAAM, "|", SERVER, "/", SERVERMAP or "(root)", "| portalmap:", PORTALMAP)
print("Feature access:", "AAN " + FEATURE_RECHTEN if FEATURE_ACCESS else "uit",
      f"(bestaand: {'AAN ' + BESTAANDE_RECHTEN if BESTAAND_FA else 'uit'})" if ITEM_ID else "")
for i in anderen:
    print(f"LET OP: zelfde titel ook bij {i.owner}: {i.id}")
print("ALLES KLOPT - door naar stap 1.")
```

---

## Stap 0b – uitleg

```text
## 0b – Omgevingscheck (leest alleen)
Niet aanpassen, behalve PRD_HOST één keer invullen. Leest uit ArcGIS Pro waar je echt bent (portal, account, kaart, tabel, bestaand item) en vergelijkt dat met stap 0. Klopt iets niet, dan STOP en draait de rest niet. Bij productie moet BEVESTIG_PRD = True in stap 0 staan.
```

## Stap 0b – code

```python
import arcpy
from urllib.parse import urlparse
from arcgis.gis import GIS

PRD_HOST = "[PRD-PORTAL-HOSTNAAM]"   # één keer invullen: hostnaam van productie
fouten = []

def check(wat, verwacht, gezien):
    ok = str(verwacht).strip().lower() == str(gezien).strip().lower()
    print(("OK  " if ok else "XX  ") + f"{wat:<9} verwacht: {verwacht}  |  gezien: {gezien}")
    if not ok:
        fouten.append(wat)

gis  = GIS(globals().get("VERBINDING") or "home")
host = (urlparse(str(gis.url)).hostname or "").lower()
me   = gis.users.me
is_prd = host == PRD_HOST.lower()
print(">>> Je zit nu op:", host, "(PRODUCTIE)" if is_prd else "(geen productie)")
print()

check("Portal", PORTAL, host)
check("Omgeving", "PRD" if OMGEVING.upper() == "PRD" else "niet PRD", "PRD" if is_prd else "niet PRD")
check("Account", ACCOUNT, me.username if me else "ANONIEM - eerst aanmelden")

aprx = arcpy.mp.ArcGISProject(globals().get("PROJECT") or "CURRENT")
kaarten = [m for m in aprx.listMaps() if m.name == KAART]
check("Kaart", KAART, kaarten[0].name if len(kaarten) == 1 else f"{len(kaarten)} kaarten met deze naam")
if len(kaarten) == 1 and TABEL:
    tabellen = [t for t in kaarten[0].listTables() if t.name == TABEL]
    alle = [t.name for t in kaarten[0].listTables()]
    check("Tabel", TABEL, TABEL if tabellen else f"niet in kaart, wel: {alle}")
    if tabellen:
        print("    bron :", tabellen[0].dataSource)
        print("    rijen:", arcpy.management.GetCount(tabellen[0])[0])

if me:
    q = f'title:"{NAAM}" AND owner:{me.username}'
    ids = [i.id for i in gis.content.search(query=q, max_items=100) if i.title == NAAM]
    if ITEM_ID:
        check("Item-ID", ITEM_ID, ITEM_ID if ITEM_ID in ids else f"niet gevonden ({len(ids)} met deze titel)")
    else:
        check("Nieuw", "nog geen item", "nog geen item" if not ids else f"bestaat al: {ids}")

if is_prd and not globals().get("BEVESTIG_PRD", False):
    print("XX  PRD      zet BEVESTIG_PRD = True in stap 0 om door te gaan")
    fouten.append("PRD niet bevestigd")

print()
if fouten:
    raise RuntimeError("STOP - klopt niet: " + ", ".join(fouten))
print("ALLES KLOPT - door naar stap 1.")
```

---

## Stap 1 – uitleg

```text
## 1 – Functies
Niet aanpassen. Definieert de controles, het pakket maken, uploaden en registreren. Doet zelf niets.
```

## Stap 1 – code

```python
_mist = [n for n in ("NAAM", "KAART", "SERVER", "OMGEVING", "ACCOUNT") if n not in globals()]
if _mist:
    raise RuntimeError(f"STOP: {', '.join(_mist)} ontbreekt - draai eerst stap 0 (tot ALLES KLOPT). "
                       "Na een herstart van de kernel altijd van boven naar beneden.")

import arcpy, csv, json, re
import xml.dom.minidom as DOM
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse
from arcgis.gis import GIS

PROJECT_PAD = globals().get("PROJECT") or "CURRENT"   # in Pro: open project; in VS Code: pad uit stap 0
DIENSTNAAM  = globals().get("DIENSTNAAM") or NAAM      # servicenaam op de server (bij overschrijven die van het item)
VERBINDING  = globals().get("VERBINDING") or "home"    # in Pro "home", buiten Pro "pro"
WERKMAP = Path(arcpy.mp.ArcGISProject(PROJECT_PAD).homeFolder) / "publiceren"
ARCHIEF = WERKMAP / "archief"   # alleen wat echt geüpload is
PROEF   = WERKMAP / "proef"     # proefpakketten; elke proef vervangt de vorige
ARCHIEF.mkdir(parents=True, exist_ok=True)
PROEF.mkdir(parents=True, exist_ok=True)

def verbind():
    gis = GIS(VERBINDING)
    host = (urlparse(str(gis.url)).hostname or "").lower()
    if host != PORTAL.lower():
        raise RuntimeError(f"STOP: verbonden met {host}, verwacht {PORTAL}")
    me = gis.users.me
    if me is None:
        raise RuntimeError("STOP: anoniem - eerst aanmelden in ArcGIS Pro")
    if me.username != ACCOUNT:
        raise RuntimeError(f"STOP: aangemeld als {me.username}, verwacht {ACCOUNT}")
    return gis

def zoek_titel(gis, eigenaar=None):
    q = f'title:"{NAAM}"' + (f" AND owner:{eigenaar}" if eigenaar else "")
    return [i for i in gis.content.search(query=q, max_items=1000)
            if i.title == NAAM and (eigenaar is None or i.owner == eigenaar)]

TOEGESTANE_RECHTEN = {"Query", "Create", "Update", "Delete", "Editing", "Uploads", "Sync", "Extract", "ChangeTracking"}

def _extensie(doc, naam):
    for t in doc.getElementsByTagName("TypeName"):
        if t.firstChild is not None and t.firstChild.data == naam:
            return t.parentNode
    return None

def _kind(el, tag):
    return next((c for c in el.childNodes if c.nodeType == 1 and c.tagName == tag), None)

def _rechten_el(ext):
    for k in ext.getElementsByTagName("Key"):
        if k.firstChild is not None and k.firstChild.data == "WebCapabilities":
            v = k.nextSibling
            while v is not None and v.nodeType != 1:
                v = v.nextSibling
            return v
    return None

def _zet_tekst(doc, el, tekst):
    if el.firstChild is not None:
        el.firstChild.data = tekst
    else:
        el.appendChild(doc.createTextNode(tekst))

def lees_feature_access(sddraft):
    doc = DOM.parse(str(sddraft))
    ext = _extensie(doc, "FeatureServer")
    if ext is None:
        return False, ""
    aan = _kind(ext, "Enabled")
    rechten = _rechten_el(ext)
    return ((aan is not None and aan.firstChild is not None and aan.firstChild.data == "true"),
            (rechten.firstChild.data if rechten is not None and rechten.firstChild is not None else ""))

def zet_feature_access(sddraft, rechten):
    onbekend = {r.strip() for r in rechten.split(",")} - TOEGESTANE_RECHTEN
    if onbekend:
        raise RuntimeError(f"STOP: onbekende rechten: {onbekend}")
    doc = DOM.parse(str(sddraft))
    ext = _extensie(doc, "FeatureServer")
    if ext is None or _kind(ext, "Enabled") is None or _rechten_el(ext) is None:
        raise RuntimeError("STOP: FeatureServer-instellingen niet gevonden in het .sddraft")
    _zet_tekst(doc, _kind(ext, "Enabled"), "true")
    _zet_tekst(doc, _rechten_el(ext), rechten)
    with open(sddraft, "w", encoding="utf-8") as f:
        doc.writexml(f)

def pakkettype(sddraft):
    t = Path(sddraft).read_text(encoding="utf-8", errors="ignore") if Path(sddraft).is_file() else ""
    if "esriServiceDefinitionType_Replacement" in t: return "vervanging"
    if "esriServiceDefinitionType_New" in t: return "nieuw"
    return "onbekend"

# Esri-analyzercodes (Pro 3.x) met wat je eraan doet
ANALYSE_HULP = {
    "00231": "de gegevensbron is niet geregistreerd bij de server. Registreer de database/map als data store "
             "(beheer/collega), of gebruik data uit een al geregistreerde bron. Het script kopieert bewust geen data.",
    "00232": "feature access vereist data uit een database die geregistreerd is bij de server. "
             "Zet FEATURE_ACCESS uit, of gebruik een geregistreerde database.",
    "24011": "laagdata is niet geregistreerd bij de server en wordt bij uploaden GEKOPIEERD (momentopname, niet live). "
             "Alleen uploaden met DATA_KOPIEREN = True in stap 3, na afspraak; anders de bron laten registreren.",
    "24012": "tabeldata is niet geregistreerd bij de server en wordt bij uploaden GEKOPIEERD (momentopname, niet live). "
             "Alleen uploaden met DATA_KOPIEREN = True in stap 3, na afspraak; anders de bron laten registreren.",
    "24078": "deze laag (meestal een basiskaart of webdienst) gaat niet mee in de service. Normaal voor een "
             "basiskaart; de webkaart voegt die zelf toe. Is het een laag die wél mee moet, kies dan een andere bron.",
    "00374": "vaste laagnummers staan uit. Het script zet dit zelf aan; komt dit toch terug, zet in Pro "
             "Kaarteigenschappen > Algemeen > 'Allow assignment of unique numeric IDs' aan en sla op.",
}

def analyse_uitleg(fout):
    """Maakt de afgekapte analyzer-JSON leesbaar: per code de melding, het object en wat te doen."""
    regels = []
    for blok in re.findall(r"\((\[\{.*?\}\])\)", fout, re.S):
        try:
            lijst = json.loads(blok)
        except ValueError:
            continue
        for m in lijst:
            code = str(m.get("code", "?"))
            regels.append(f"  {code}: {m.get('message', '')} | object: {m.get('object', '-')}"
                          + (f"\n         -> {ANALYSE_HULP[code]}" if code in ANALYSE_HULP else ""))
    return "\n".join(regels) if regels else fout

def _laagnummers_aan(kaart):
    """Zet vaste laagnummers aan (Esri-analyzerfout 00374) en geeft elke laag/tabel een eigen nummer.
    Bestaande geldige nummers blijven staan. Geeft True als er iets veranderd is."""
    cim = kaart.getDefinition("V3")
    if getattr(cim, "useServiceLayerIDs", False):
        return False
    cim.useServiceLayerIDs = True
    kaart.setDefinition(cim)
    bezet = set()
    for obj in list(kaart.listLayers()) + list(kaart.listTables()):
        if not hasattr(obj, "getDefinition"):
            continue
        o = obj.getDefinition("V3")
        nr = getattr(o, "serviceLayerID", None)
        if not isinstance(nr, int) or nr < 0 or nr in bezet:
            nr = max(bezet) + 1 if bezet else 0
            o.serviceLayerID = nr
            obj.setDefinition(o)
        bezet.add(nr)
    return True

def maak_pakket(overschrijven, proef=True):
    """Webkaarten verwijzen naar laagnummers; vaste nummers voorkomen dat een overschrijving ze laat verspringen.
    Staan ze uit, dan werkt het script op een tijdelijke kopie van het project (zelfde map, zodat relatieve
    datapaden kloppen). De Esri-analyse leest het project van schijf, dus alleen in het geheugen aanzetten
    is niet genoeg. Het eigen project wordt nooit gewijzigd; de kopie wordt na het pakket verwijderd."""
    aprx = arcpy.mp.ArcGISProject(PROJECT_PAD)
    kaarten = [m for m in aprx.listMaps() if m.name == KAART]
    if len(kaarten) != 1:
        raise RuntimeError(f"STOP: verwacht precies één kaart '{KAART}', gevonden: {len(kaarten)}")
    if not _laagnummers_aan(kaarten[0]):
        return _maak_pakket_uit(kaarten[0], overschrijven, proef)
    bron = Path(aprx.filePath)
    kopie = bron.with_name(f"{bron.stem}_publicatiekopie.aprx")
    aprx.saveACopy(str(kopie))
    print("Vaste laagnummers aangezet in een tijdelijke projectkopie (eigen project niet gewijzigd). "
          "Blijvend: in Pro Kaarteigenschappen > Algemeen > 'Allow assignment of unique numeric IDs' aan en opslaan.")
    try:
        kopie_aprx = arcpy.mp.ArcGISProject(str(kopie))
        kaart = [m for m in kopie_aprx.listMaps() if m.name == KAART][0]
        return _maak_pakket_uit(kaart, overschrijven, proef)
    finally:
        kopie_aprx = kaart = None
        try:
            kopie.unlink(missing_ok=True)
        except OSError:
            print(f"LET OP: tijdelijke kopie niet verwijderd (in gebruik): {kopie} - later zelf weggooien, niet committen")

def _maak_pakket_uit(kaart, overschrijven, proef):
    d = kaart.getWebLayerSharingDraft("FEDERATED_SERVER", "MAP_IMAGE", DIENSTNAAM)
    d.federatedServerUrl = SERVER
    d.copyDataToServer = False
    d.overwriteExistingService = overschrijven
    d.checkUniqueIDAssignment = True
    d.serverFolder = SERVERMAP
    d.portalFolder = PORTALMAP
    if overschrijven:   # Esri: bij overschrijven alle eigenschappen opnieuw meegeven, anders kunnen ze leeg worden
        for veld, waarde in (globals().get("BEHOUD") or {}).items():
            setattr(d, veld, waarde)
    if proef:
        map_, stam = PROEF, DIENSTNAAM
        for ext in (".sd", ".sddraft"):
            (map_ / f"{stam}{ext}").unlink(missing_ok=True)   # vorige proef van deze service vervangen
    else:
        map_ = ARCHIEF
        basis = f"{DIENSTNAAM}_{datetime.now():%Y%m%d_%H%M%S}"
        stam, n = basis, 2
        while (map_ / f"{stam}.sd").exists():
            stam, n = f"{basis}_{n}", n + 1
    sddraft, sd = map_ / f"{stam}.sddraft", map_ / f"{stam}.sd"
    d.exportToSDDraft(str(sddraft))
    if FEATURE_ACCESS:
        zet_feature_access(sddraft, FEATURE_RECHTEN)
        if FEATURE_RECHTEN != "Query":
            print(f"LET OP: rechten {FEATURE_RECHTEN} - bewerken via de portal wordt mogelijk")
    aan, rechten = lees_feature_access(sddraft)
    print(f"Feature access in pakket: {'AAN' if aan else 'uit'}" + (f" | rechten: {rechten}" if aan else ""))
    if aan != FEATURE_ACCESS:
        raise RuntimeError("STOP: feature access in het pakket wijkt af van de instelling")
    try:
        arcpy.server.StageService(str(sddraft), str(sd))
    except arcpy.ExecuteError:
        raise RuntimeError("STOP: het pakket is afgekeurd door de Esri-analyse; er is niets geüpload.\n"
                           + analyse_uitleg(arcpy.GetMessages(2))) from None
    waarschuwingen = arcpy.GetMessages(1)
    if waarschuwingen:
        print("Waarschuwingen bij het maken van het pakket (geen blokkade):\n" + analyse_uitleg(waarschuwingen))
    # Esri kopieert niet-geregistreerde data toch naar de server (24011/24012), ook met copyDataToServer = False
    kopie = [c for c in ("24011", "24012") if f'"{c}"' in (waarschuwingen or "")]
    if kopie:
        if proef:
            print(f"LET OP ({', '.join(kopie)}): bij een echte upload wordt data naar de server gekopieerd. "
                  "Dat kan pas met DATA_KOPIEREN = True in stap 3.")
        elif not globals().get("DATA_KOPIEREN", False):
            raise RuntimeError(f"STOP ({', '.join(kopie)}): de data zou naar de server gekopieerd worden "
                               "(momentopname, niet live). Er is niets geüpload. Zet na afspraak DATA_KOPIEREN = True "
                               "in stap 3, of laat de bron registreren als data store.")
    print(f"Pakket: {sd.parent.name}/{sd.name} | type: {pakkettype(sddraft)}")
    return sd

def _json_veilig(o):
    if hasattr(o, "keys"):
        return {k: o[k] for k in o.keys()}
    if isinstance(o, (set, tuple)):
        return list(o)
    return str(o)

def bewaar_voorfoto(gis, item):
    """Leest alleen: legt item, delen en service-instellingen vast vóór het overschrijven."""
    import json
    velden = ["id", "title", "type", "owner", "access", "snippet", "description", "tags", "accessInformation",
              "licenseInfo", "url", "typeKeywords", "extent", "spatialReference", "created", "modified"]
    foto = {"moment": f"{datetime.now():%Y-%m-%d %H:%M:%S}", "omgeving": OMGEVING, "account": ACCOUNT,
            "item": {v: getattr(item, v, None) for v in velden}, "fouten": []}
    try:
        foto["delen"] = item.shared_with
    except Exception as e:
        foto["fouten"].append(f"delen: {e}")
    try:
        from arcgis.mapping import MapImageLayer as _MIL
    except ImportError:
        from arcgis.layers import MapImageLayer as _MIL
    try:
        foto["mapserver"] = _MIL(item.url, gis=gis).properties
    except Exception as e:
        foto["fouten"].append(f"mapserver: {e}")
    try:
        from arcgis.features import FeatureLayerCollection
        foto["featureserver"] = FeatureLayerCollection(item.url.rsplit("/MapServer", 1)[0] + "/FeatureServer", gis).properties
    except Exception:
        foto["featureserver"] = None   # geen feature access
    pad = ARCHIEF / f"{DIENSTNAAM}_{datetime.now():%Y%m%d_%H%M%S}_voor.json"
    pad.write_text(json.dumps(foto, default=_json_veilig, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Voor-foto: archief/{pad.name}" + (f" (let op: {foto['fouten']})" if foto["fouten"] else ""))
    return pad

def tel_bron(obj):
    """Aantal rijen zoals de service ze toont: met definition query, zonder invloed van een selectie.
    None = niet te tellen zonder de selectie in Pro (maak de selectie leeg en draai opnieuw)."""
    dq = (getattr(obj, "definitionQuery", "") or "").strip()
    try:
        if dq:
            with arcpy.da.SearchCursor(obj.dataSource, ["OID@"], where_clause=dq) as c:
                return sum(1 for _ in c)
        return int(arcpy.management.GetCount(obj.dataSource)[0])
    except Exception:
        selectie = obj.getSelectionSet() if hasattr(obj, "getSelectionSet") else None
        return None if selectie else int(arcpy.management.GetCount(obj)[0])

def registreer(actie, item_id=""):
    pad = WERKMAP / "registratie.csv"
    nieuw = not pad.is_file()
    nu = datetime.now()
    with pad.open("a", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        if nieuw:
            w.writerow(["Naam", "Datum", "Tijd", "Omgeving", "Account", "Wat", "ItemID"])
        w.writerow([MEDEWERKER, f"{nu:%d-%m-%Y}", f"{nu:%H:%M}", OMGEVING, ACCOUNT,
                    f"{actie} {NAAM}", item_id])
    print(f"Geregistreerd: {actie} {NAAM}")

print("Functies geladen.")
```

---

## Stap 2 – uitleg

```text
## 2 – Verbinding, rechten en advies (leest alleen)
Stopt bij een verkeerde portal of een verkeerd account. Zegt of het nieuw publiceren of overschrijven wordt.
```

## Stap 2 – code

```python
_mist = [n for n in ("verbind", "zoek_titel", "ACCOUNT", "ITEM_ID") if n not in globals()]
if _mist:
    raise RuntimeError(f"STOP: {', '.join(_mist)} ontbreekt - de kernel is waarschijnlijk opnieuw gestart. "
                       "Draai eerst stap 0 en 1 van boven naar beneden.")
gis = verbind()
me = gis.users.me
print(f"Verbonden: {gis.url} | {me.username} | {me.role}")
print("Publish-rechten:", [p for p in me.privileges if "publish" in p])

eigen = zoek_titel(gis, ACCOUNT)
map_items = [i for i in eigen if i.type == "Map Service"]
feature_items = [i for i in eigen if i.type == "Feature Service"]
overig = [i for i in eigen if i.type not in ("Map Service", "Feature Service")]
anderen = [i for i in zoek_titel(gis) if i.owner != ACCOUNT]
for i in anderen:
    print(f"LET OP: zelfde titel bij andere eigenaar: {i.id} | {i.owner}")
for i in feature_items:
    print(f"Bijbehorende feature layer: {i.id} | toegang: {i.access}")
if not eigen and not anderen:
    print("Advies: NIEUW publiceren (ITEM_ID leeg laten).")
elif len(map_items) == 1 and len(feature_items) <= 1 and not overig and not anderen:
    print(f"Advies: OVERSCHRIJVEN. Bestaand item: {map_items[0].id}")
    if ITEM_ID != map_items[0].id:
        print("Zet dit ID als ITEM_ID in stap 0.")
else:
    print("Advies: STOP - titel komt meerdere keren voor. Overleg eerst.")
```

---

## Stap 3 – uitleg

```text
## 3 – Publiceren of overschrijven
Maakt altijd eerst het pakket lokaal (publiceert niets; proef in publiceren/proef). Uploadt alleen bij UITVOEREN = True, en bij overschrijven alleen als OVERSCHRIJVEN = True in stap 0. Vóór het overschrijven wordt een voor-foto van item en service bewaard. Zet daarna UITVOEREN terug op False.
```

## Stap 3 – code

```python
UITVOEREN = False
DATA_KOPIEREN = False   # True alleen na afspraak: niet-geregistreerde data wordt dan naar de server gekopieerd

_mist = [n for n in ("gis", "maak_pakket", "zoek_titel", "ITEM_ID", "NAAM") if n not in globals()]
if _mist:
    raise RuntimeError(f"STOP: {', '.join(_mist)} ontbreekt - de kernel is waarschijnlijk opnieuw gestart. "
                       "Draai eerst stap 0, 1 en 2 van boven naar beneden.")

overschrijven = bool(ITEM_ID)
if overschrijven:
    oud = gis.content.get(ITEM_ID)
    if oud is None or oud.owner != ACCOUNT or oud.title != NAAM:
        raise RuntimeError("STOP: ITEM_ID bestaat niet, of eigenaar/titel klopt niet")
elif zoek_titel(gis):
    raise RuntimeError("STOP: titel bestaat al - zet ITEM_ID in stap 0 om te overschrijven")
if UITVOEREN and overschrijven and not globals().get("OVERSCHRIJVEN", True):
    raise RuntimeError("STOP: dit overschrijft een bestaand item; zet OVERSCHRIJVEN = True in stap 0 en draai 0 t/m 3 opnieuw")

print(f"PLAN: {'OVERSCHRIJVEN' if overschrijven else 'NIEUW'} {NAAM} (service {DIENSTNAAM}) -> {SERVER} | {SERVERMAP or '(root)'}")
sd = maak_pakket(overschrijven, proef=not UITVOEREN)

if not UITVOEREN:
    print("PROEF: pakket gemaakt, niets geüpload.")
else:
    if overschrijven:
        bewaar_voorfoto(gis, oud)
    try:
        arcpy.server.UploadServiceDefinition(str(sd), SERVER)
    except arcpy.ExecuteError:
        print(arcpy.GetMessages(2)); raise
    if overschrijven:
        item = gis.content.get(ITEM_ID)
        print("Zelfde item-ID:", item.id == ITEM_ID)
    else:
        gevonden = [i for i in zoek_titel(gis, ACCOUNT) if i.type == "Map Service"]
        item = gevonden[0] if gevonden else None
        if item:
            ITEM_ID = item.id   # stap 4 kan meteen; stap 0 vindt het item bij opnieuw draaien ook zelf
        print("Nieuw item-ID:", item.id if item else "nog niet gevonden (draai stap 0 opnieuw)")
    if item:
        print(f"URL: {item.url}\nToegang: {item.access}")
    registreer("overschreven" if overschrijven else "eerste publicatie", item.id if item else "")
```

---

## Stap 4 – uitleg

```text
## 4 – Nacontrole (leest alleen)
Controleert item, toegang en per laag en tabel het aantal rijen online tegen lokaal (gekoppeld op naam). Bij feature access ook de rechten en de toegang van de feature layer.
```

## Stap 4 – code

```python
_mist = [n for n in ("gis", "ITEM_ID", "KAART", "PROJECT_PAD", "tel_bron") if n not in globals()]
if _mist:
    raise RuntimeError(f"STOP: {', '.join(_mist)} ontbreekt - de kernel is waarschijnlijk opnieuw gestart. "
                       "Draai eerst stap 0, 1 en 2 van boven naar beneden.")
try:
    from arcgis.mapping import MapImageLayer
except ImportError:
    from arcgis.layers import MapImageLayer

if not ITEM_ID:
    raise RuntimeError("STOP: er is nog geen item om te controleren (ITEM_ID leeg). Eerst publiceren in stap 3 "
                       "met UITVOEREN = True; daarna stap 4.")
item = gis.content.get(ITEM_ID)
if item is None:
    raise RuntimeError("STOP: ITEM_ID bestaat niet (meer) of je hebt geen toegang")
print(f"Item: {item.title} ({item.id}) | {item.type} | {item.owner}")
print(f"URL: {item.url}\nToegang: {item.access}")

_kaarten = [m for m in arcpy.mp.ArcGISProject(PROJECT_PAD).listMaps() if m.name == KAART]
if len(_kaarten) != 1:
    raise RuntimeError(f"STOP: kaart '{KAART}' {len(_kaarten)}x gevonden")
_namen = list(globals().get("BRONNEN") or ([TABEL] if TABEL else []))
if not _namen:
    raise RuntimeError("STOP: geen BRONNEN of TABEL; draai eerst stap 0")
lokaal = {o.name: tel_bron(o) for o in list(_kaarten[0].listLayers()) + list(_kaarten[0].listTables())
          if o.name in _namen and (not hasattr(o, "isFeatureLayer") or o.isFeatureLayer)}
mil = MapImageLayer(item.url, gis=gis)
online = {}
for o in list(mil.layers or []) + list(mil.tables or []):
    try:
        online[o.properties.name] = o.query(where="1=1", return_count_only=True)
    except Exception:
        online.setdefault(o.properties.name, None)   # groeplaag of raster: geen telling
verschil = 0
for naam in _namen:
    l, o = lokaal.get(naam), online.get(naam, "ontbreekt")
    if naam not in lokaal:
        status = "geen telling (raster/overig)"
    elif l is None:
        status = "lokaal onbekend (selectie actief in Pro)"
    elif o == "ontbreekt":
        status = "ONTBREEKT ONLINE"; verschil += 1
    else:
        status = "GELIJK" if o == l else "VERSCHIL"; verschil += o != l
    print(f"{naam}: online={o}, lokaal={l}, {status}")
for naam in sorted(set(online) - set(_namen)):
    print(f"{naam}: alleen online (groeplaag of extra laag), online={online[naam]}")
print("Rijen:", "alles gelijk" if not verschil else f"{verschil} afwijking(en) - eerst uitzoeken")
fs_items = [i for i in zoek_titel(gis, ACCOUNT) if i.type == "Feature Service"]
if FEATURE_ACCESS:
    from arcgis.features import FeatureLayerCollection
    fs_url = item.url.replace("/MapServer", "/FeatureServer")
    flc = FeatureLayerCollection(fs_url, gis)
    online_rechten = {r.strip() for r in flc.properties.capabilities.split(",")}
    verwacht = {r.strip() for r in FEATURE_RECHTEN.split(",")}
    print(f"FeatureServer: {fs_url}")
    print(f"Rechten online: {flc.properties.capabilities} ->",
          "OK" if online_rechten == verwacht else f"AFWIJKING (verwacht {FEATURE_RECHTEN})")
    for i in fs_items:
        print(f"Feature layer-item: {i.id} | toegang: {i.access}",
              "" if i.access == item.access else "<- LET OP: andere toegang dan de map image")
elif fs_items:
    print("LET OP: er staat nog een feature layer-item:", [i.id for i in fs_items])
print("Nacontrole afgerond. Geen wijzigingen uitgevoerd.")
```
