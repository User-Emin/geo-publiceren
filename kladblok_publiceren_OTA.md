# Cellen voor het publicatie-notebook

Elke stap heeft twee blokken: eerst de **uitleg** (tekstcel), dan de **code** (codecel).
Kopieer een blok met het kopieer-icoon rechtsboven in het blok.

> Openbare repository: hier staan geen echte waarden. De `[ ]`-plekken in stap 0 vul je zelf in.

---

## Stap 0 – uitleg

```text
## 0 – Instellingen
Pas alleen deze cel aan. Altijd eerst draaien, ook na heropenen. ITEM_ID leeg = nieuwe publicatie; ingevuld = overschrijven.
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
print("Instellingen geladen:", OMGEVING, "|", NAAM, "|", SERVER, "|", SERVERMAP)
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
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse
from arcgis.gis import GIS

WERKMAP = Path(arcpy.mp.ArcGISProject("CURRENT").homeFolder) / "publiceren"
ARCHIEF = WERKMAP / "archief"
ARCHIEF.mkdir(parents=True, exist_ok=True)

def verbind():
    gis = GIS("home")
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

def pakkettype(sddraft):
    t = Path(sddraft).read_text(encoding="utf-8", errors="ignore") if Path(sddraft).is_file() else ""
    if "esriServiceDefinitionType_Replacement" in t: return "vervanging"
    if "esriServiceDefinitionType_New" in t: return "nieuw"
    return "onbekend"

def maak_pakket(overschrijven):
    aprx = arcpy.mp.ArcGISProject("CURRENT")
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
    arcpy.server.StageService(str(sddraft), str(sd))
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
anderen = [i for i in zoek_titel(gis) if i.owner != ACCOUNT]
for i in anderen:
    print(f"LET OP: zelfde titel bij andere eigenaar: {i.id} | {i.owner}")
if not eigen and not anderen:
    print("Advies: NIEUW publiceren (ITEM_ID leeg laten).")
elif len(eigen) == 1 and not anderen:
    print(f"Advies: OVERSCHRIJVEN. Bestaand item: {eigen[0].id}")
    if ITEM_ID != eigen[0].id:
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
        gevonden = zoek_titel(gis, ACCOUNT)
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
Controleert item, toegang en het aantal rijen online tegen lokaal.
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

lokaal = int(arcpy.management.GetCount(
    str(Path(arcpy.mp.ArcGISProject("CURRENT").defaultGeodatabase) / TABEL))[0])
mil = MapImageLayer(item.url, gis=gis)
for o in list(mil.layers or []) + list(mil.tables or []):
    online = o.query(where="1=1", return_count_only=True)
    status = ("GELIJK" if online == lokaal else "VERSCHIL") if o.properties.name == TABEL else "-"
    print(f"{o.properties.name}: online={online}, lokaal={lokaal if status != '-' else '-'}, {status}")
print("Nacontrole afgerond. Geen wijzigingen uitgevoerd.")
```
