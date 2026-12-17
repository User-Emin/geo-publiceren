# Cellen voor het publicatie-notebook

Elke stap heeft twee blokken: eerst de **uitleg** (tekstcel), dan de **code** (codecel).
Kopieer een blok met het kopieer-icoon rechtsboven in het blok.

> Openbare repository: hier staan geen echte waarden. De `[ ]`-plekken in stap 0 vul je zelf in.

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
## 0 – Instellingen (automatisch)
Leest zelf uit: welk project (in Pro het open project; in VS Code het enige .aprx in de map van de repo), portal, omgeving, account, medewerker, kaart, tabel en bestaand item-ID. Jij kiest alleen KAART en NAAM (leeg = automatisch) en vult OMGEVINGEN één keer in. Twijfel (meer kaarten, meer tabellen, meer items) = STOP, nooit gokken. Productie alleen met BEVESTIG_PRD = True.
```

## Stap 0 AUTOMATISCH – code

```python
import arcpy, getpass
from pathlib import Path
from urllib.parse import urlparse
from arcgis.gis import GIS

# ---- Jouw keuzes (leeg = automatisch) ----
PROJECT = ""          # leeg = in Pro het open project, buiten Pro (VS Code) het enige .aprx in deze map
KAART = ""            # leeg = de enige kaart in het project
NAAM  = ""            # leeg = naam van de kaart
BEVESTIG_PRD = False  # alleen True als je bewust naar productie publiceert
FEATURE_ACCESS  = False
FEATURE_RECHTEN = "Query"

# ---- Vast per omgeving: één keer invullen ----
OMGEVINGEN = {
    "[TEST-PORTAL-HOSTNAAM]": {"OMGEVING": "OTA", "SERVER": "https://[TEST-PORTAL-HOSTNAAM]/[SERVERPAD]",
                               "SERVERMAP": "[SERVERMAP]", "PORTALMAP": "[PORTALMAP]"},
    "[PRD-PORTAL-HOSTNAAM]":  {"OMGEVING": "PRD", "SERVER": "https://[PRD-PORTAL-HOSTNAAM]/[SERVERPAD]",
                               "SERVERMAP": "[SERVERMAP]", "PORTALMAP": "[PORTALMAP]"},
}

# ---- Vanaf hier niets aanpassen ----
def _stop(tekst):
    raise RuntimeError("STOP - " + tekst)

try:
    arcpy.mp.ArcGISProject("CURRENT")
    IN_PRO = True
except OSError:
    IN_PRO = False
VERBINDING = "home" if IN_PRO else "pro"   # buiten Pro: aanmelding van ArcGIS Pro (moet aangemeld zijn)
if not PROJECT:
    if IN_PRO:
        PROJECT = "CURRENT"
    else:
        gevonden = [p for p in Path.cwd().rglob("*.aprx") if ".backups" not in p.parts]
        if len(gevonden) != 1:
            _stop(f"buiten Pro {len(gevonden)} .aprx gevonden onder {Path.cwd()}; vul PROJECT in: {[str(p) for p in gevonden]}")
        PROJECT = str(gevonden[0])
aprx = arcpy.mp.ArcGISProject(PROJECT)

gis = GIS(VERBINDING)
me = gis.users.me
if me is None:
    _stop("anoniem - eerst aanmelden in ArcGIS Pro (rechtsboven, actieve portal)")
PORTAL = (urlparse(str(gis.url)).hostname or "").lower()
cfg = {k.lower(): v for k, v in OMGEVINGEN.items()}.get(PORTAL)
if cfg is None:
    _stop(f"Pro is aangemeld bij {PORTAL}; die staat niet in OMGEVINGEN")
OMGEVING, SERVER = cfg["OMGEVING"], cfg["SERVER"]
SERVERMAP, PORTALMAP = cfg["SERVERMAP"], cfg["PORTALMAP"]
ACCOUNT, MEDEWERKER = me.username, getpass.getuser()
if OMGEVING == "PRD" and not BEVESTIG_PRD:
    _stop("je zit op PRODUCTIE; zet BEVESTIG_PRD = True als dat de bedoeling is")

kaarten = aprx.listMaps()
if not KAART:
    if len(kaarten) != 1:
        _stop(f"{len(kaarten)} kaarten in het project; vul KAART in: {[k.name for k in kaarten]}")
    KAART = kaarten[0].name
gekozen = [k for k in kaarten if k.name == KAART]
if len(gekozen) != 1:
    _stop(f"kaart '{KAART}' {len(gekozen)}x gevonden; kaarten: {[k.name for k in kaarten]}")
tabellen = gekozen[0].listTables()
if len(tabellen) != 1:
    _stop(f"kaart '{KAART}' heeft {len(tabellen)} tabellen; precies 1 nodig: {[t.name for t in tabellen]}")
TABEL = tabellen[0].name

if not NAAM:
    if KAART.lower().startswith("map"):
        _stop(f"kaart heet '{KAART}'; geef de kaart een echte naam of vul NAAM in")
    NAAM = KAART
q = f'title:"{NAAM}" AND owner:{me.username}'
items = [i for i in gis.content.search(query=q, max_items=100)
         if i.title == NAAM and i.type == "Map Service"]
if len(items) > 1:
    _stop(f"{len(items)} items met titel '{NAAM}': {[i.id for i in items]}")
ITEM_ID = items[0].id if items else ""

print(">>>", OMGEVING, "|", PORTAL, "| account:", ACCOUNT, "| medewerker:", MEDEWERKER)
print("Project:", aprx.filePath, "| in Pro" if IN_PRO else "| buiten Pro (eerst opslaan in Pro!)")
print("Kaart :", KAART, "| tabel:", TABEL, "| rijen:", arcpy.management.GetCount(tabellen[0])[0])
print("Bron  :", tabellen[0].dataSource)
print("Naam  :", NAAM, "|", SERVER, "/", SERVERMAP, "| portalmap:", PORTALMAP)
print("Actie :", f"OVERSCHRIJVEN item {ITEM_ID}" if ITEM_ID else "NIEUWE publicatie")
print("Feature access:", FEATURE_ACCESS, FEATURE_RECHTEN if FEATURE_ACCESS else "")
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
if len(kaarten) == 1:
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
import arcpy, csv
import xml.dom.minidom as DOM
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse
from arcgis.gis import GIS

PROJECT_PAD = globals().get("PROJECT") or "CURRENT"   # in Pro: open project; in VS Code: pad uit stap 0
VERBINDING  = globals().get("VERBINDING") or "home"    # in Pro "home", buiten Pro "pro"
WERKMAP = Path(arcpy.mp.ArcGISProject(PROJECT_PAD).homeFolder) / "publiceren"
ARCHIEF = WERKMAP / "archief"
ARCHIEF.mkdir(parents=True, exist_ok=True)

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

TOEGESTANE_RECHTEN = {"Query", "Create", "Update", "Delete", "Editing", "Uploads", "Sync", "Extract"}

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

def maak_pakket(overschrijven):
    aprx = arcpy.mp.ArcGISProject(PROJECT_PAD)
    kaarten = [m for m in aprx.listMaps() if m.name == KAART]
    if len(kaarten) != 1:
        raise RuntimeError(f"STOP: verwacht precies één kaart '{KAART}', gevonden: {len(kaarten)}")
    d = kaarten[0].getWebLayerSharingDraft("FEDERATED_SERVER", "MAP_IMAGE", NAAM)
    d.federatedServerUrl = SERVER
    d.copyDataToServer = False
    d.overwriteExistingService = overschrijven
    d.checkUniqueIDAssignment = True
    d.serverFolder = SERVERMAP
    d.portalFolder = PORTALMAP
    basis = f"{NAAM}_{datetime.now():%Y%m%d_%H%M%S}"
    stam, n = basis, 2
    while (ARCHIEF / f"{stam}.sd").exists():
        stam, n = f"{basis}_{n}", n + 1
    sddraft, sd = ARCHIEF / f"{stam}.sddraft", ARCHIEF / f"{stam}.sd"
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
        fout = arcpy.GetMessages(2)
        if FEATURE_ACCESS and "00232" in fout:
            raise RuntimeError("STOP: feature access vereist data uit een database die geregistreerd "
                               "is bij de server. Lokale data kan alleen zonder feature access "
                               "(of als hosted feature layer). Er is niets geüpload.") from None
        raise
    waarschuwingen = arcpy.GetMessages(1)
    if waarschuwingen:
        print("Waarschuwingen bij het maken van het pakket:\n" + waarschuwingen)
    print(f"Pakket: {sd.name} | type: {pakkettype(sddraft)}")
    return sd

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
Maakt altijd eerst het pakket lokaal (publiceert niets). Uploadt alleen bij UITVOEREN = True. Zet daarna UITVOEREN terug op False.
```

## Stap 3 – code

```python
UITVOEREN = False

overschrijven = bool(ITEM_ID)
if overschrijven:
    oud = gis.content.get(ITEM_ID)
    if oud is None or oud.owner != ACCOUNT or oud.title != NAAM:
        raise RuntimeError("STOP: ITEM_ID bestaat niet, of eigenaar/titel klopt niet")
elif zoek_titel(gis):
    raise RuntimeError("STOP: titel bestaat al - zet ITEM_ID in stap 0 om te overschrijven")

print(f"PLAN: {'OVERSCHRIJVEN' if overschrijven else 'NIEUW'} {NAAM} -> {SERVER} | {SERVERMAP} | privé")
sd = maak_pakket(overschrijven)

if not UITVOEREN:
    print("PROEF: pakket gemaakt, niets geüpload.")
else:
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
        print("Nieuw item-ID:", item.id if item else "nog niet gevonden",
              "<- zet dit als ITEM_ID in stap 0")
    if item:
        print(f"URL: {item.url}\nToegang: {item.access}")
    registreer("overschreven" if overschrijven else "eerste publicatie", item.id if item else "")
```

---

## Stap 4 – uitleg

```text
## 4 – Nacontrole (leest alleen)
Controleert item, toegang en het aantal rijen online tegen lokaal. Bij feature access ook de rechten en de toegang van de feature layer.
```

## Stap 4 – code

```python
try:
    from arcgis.mapping import MapImageLayer
except ImportError:
    from arcgis.layers import MapImageLayer

item = gis.content.get(ITEM_ID)
if item is None:
    raise RuntimeError("STOP: ITEM_ID ontbreekt of bestaat niet")
print(f"Item: {item.title} ({item.id}) | {item.type} | {item.owner}")
print(f"URL: {item.url}\nToegang: {item.access}")

_kaart = [m for m in arcpy.mp.ArcGISProject(PROJECT_PAD).listMaps() if m.name == KAART][0]
_tab = [t for t in _kaart.listTables() if t.name == TABEL]
if not _tab:
    raise RuntimeError(f"STOP: tabel '{TABEL}' niet in kaart '{KAART}'")
lokaal = int(arcpy.management.GetCount(_tab[0])[0])
mil = MapImageLayer(item.url, gis=gis)
for o in list(mil.layers or []) + list(mil.tables or []):
    online = o.query(where="1=1", return_count_only=True)
    status = ("GELIJK" if online == lokaal else "VERSCHIL") if o.properties.name == TABEL else "-"
    print(f"{o.properties.name}: online={online}, lokaal={lokaal if status != '-' else '-'}, {status}")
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
