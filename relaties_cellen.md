# Cellen voor het relatie-notebook

Maakt een overzicht van **wat wat gebruikt** in een portal: app → web map → laag-item (service) → laag/tabel.
Het resultaat is een **HTML-pagina** (3D-grafiek met zoeken, legenda, details en een lijst met problemen) en een **JSON-bestand** met dezelfde gegevens.

- **Leest alleen.** Er wordt niets in de portal veranderd. Je eigen account is genoeg; je ziet alleen wat met jou gedeeld is.
- **Problemen die het vindt:** verwijzingen naar items die niet (meer) bestaan of niet toegankelijk zijn, en verwijzingen naar een andere omgeving (bijvoorbeeld van productie naar test).
- **De HTML en JSON bevatten interne namen.** Ze blijven in je eigen projectmap. Zet ze nooit in deze repository of op een openbare site.

Elke stap heeft twee blokken: eerst de **uitleg** (tekstcel, Markdown), dan de **code** (codecel).

---

## Stap 0 – uitleg

```text
## 0 – Instellingen en verbinding (automatisch, leest alleen)
Meestal hoef je alleen FOCUS te kiezen (leeg = hele portal). De cel leest zelf waar Pro is aangemeld (in Pro en in VS Code), welke omgeving dat is en welke omgeving "de andere" is. OMGEVINGEN vul je één keer in. Uitvoer gaat naar Documenten\geo-uitvoer\relaties, buiten git.
```

## Stap 0 – code

```python
import json
from pathlib import Path
from urllib.parse import urlparse
import arcpy
from arcgis.gis import GIS

# ---- Jouw keuzes ----
FOCUS        = ""      # leeg = hele portal, of een deel van een titel
MET_DATA     = True    # lagen en tabellen uit de web maps tonen
BASISKAARTEN = False   # basiskaartlagen meenemen
ONGEBRUIKT   = False   # ook laag-items tonen die nergens gebruikt worden
MAX_ITEMS    = 10000

# ---- Eén keer invullen: hostnaam (of URL) van elke portal -> naam van de omgeving ----
OMGEVINGEN  = {"[TEST-PORTAL-HOSTNAAM]": "OTA", "[PRD-PORTAL-HOSTNAAM]": "PRD"}
EIGEN_HOSTS = []       # extra hostnamen die bij de huidige omgeving horen (bv. een aparte serverhost)

# ---- Vanaf hier niets aanpassen ----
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
    if "[" in w:
        return ""
    try:
        return (urlparse(w if "://" in w else "https://" + w).hostname or "").strip(".")
    except ValueError:
        return ""

try:
    arcpy.mp.ArcGISProject("CURRENT")
    IN_PRO = True
except OSError:
    IN_PRO = False
VERBINDING = "home" if IN_PRO else "pro"
_gis = GIS(VERBINDING)
if _gis.users.me is None:
    raise RuntimeError("STOP - anoniem: meld je eerst aan in ArcGIS Pro (rechtsboven, actieve portal)")
PORTAL = _host(_gis.url)
bekend = {_host(k): (v.get("OMGEVING") if isinstance(v, dict) else v) for k, v in OMGEVINGEN.items() if _host(k)}
if PORTAL not in bekend:
    raise RuntimeError(f"STOP - Pro is aangemeld bij {PORTAL}, maar die staat niet in OMGEVINGEN "
                       f"(bron: {OMGEVINGEN_BRON}). Leg de omgevingen één keer vast in config/geo_omgevingen.json "
                       f"van de teamrepo, of zet bij 'Jouw keuzes' bijvoorbeeld:\n"
                       f'    OMGEVINGEN = {{"{PORTAL}": "OTA", "[PRD-PORTAL-HOSTNAAM]": "PRD"}}')
OMGEVING = bekend[PORTAL]
ANDERE_OMGEVING = sorted(h for h in bekend if h != PORTAL)
UITVOERMAP = Path.home() / "Documents" / "geo-uitvoer" / "relaties"
print(f">>> {OMGEVING} | {PORTAL} | account: {_gis.users.me.username} | {'in Pro' if IN_PRO else 'buiten Pro (VS Code)'}")
print("Andere omgeving (rood):", ", ".join(ANDERE_OMGEVING) or "-", "| focus:", FOCUS or "alles")
print("Omgevingen uit:", OMGEVINGEN_BRON)
print("Uitvoermap:", UITVOERMAP, "(buiten git)")
```

---

## Stap 1 – uitleg

```text
## 1 – Functies
Niet aanpassen. Definieert het lezen van items en verwijzingen en het maken van de pagina. Doet zelf niets.
```

## Stap 1 – code

```python
import re, json
from pathlib import Path
from datetime import datetime
from collections import Counter
from urllib.parse import urlparse
import arcpy
from arcgis.gis import GIS

UITVOERMAP = Path(globals().get("UITVOERMAP") or
                  Path(arcpy.mp.ArcGISProject(globals().get("PROJECT") or "CURRENT").homeFolder) / "relaties")
UITVOERMAP.mkdir(parents=True, exist_ok=True)

GROEPEN = [  # Okabe-Ito-kleuren (ook goed bij kleurenblindheid)
    {"group": "app",           "label": "App (web app, dashboard, experience ...)", "niveau": 1, "kleur": "#0072B2"},
    {"group": "workflow",      "label": "Workflow",                     "niveau": 1, "kleur": "#CC79A7"},
    {"group": "webmap",        "label": "Web map",                      "niveau": 2, "kleur": "#009E73"},
    {"group": "service",       "label": "Laag-item (service)",          "niveau": 3, "kleur": "#E69F00"},
    {"group": "service_los",   "label": "Service zonder portal-item",   "niveau": 3, "kleur": "#D55E00"},
    {"group": "extern",        "label": "Externe bron (andere host)",   "niveau": 3, "kleur": "#999999"},
    {"group": "overig",        "label": "Ander item",                   "niveau": 3, "kleur": "#BBBBBB"},
    {"group": "ontbrekend",    "label": "Niet gevonden (bestaat niet of geen toegang)", "niveau": 3, "kleur": "#000000"},
    {"group": "laag",          "label": "Data: laag",                   "niveau": 4, "kleur": "#56B4E9"},
    {"group": "tabel",         "label": "Data: tabel",                  "niveau": 4, "kleur": "#F0E442"},
]
NIVEAU = {g["group"]: g["niveau"] for g in GROEPEN}

APP_TYPES = {"Web Mapping Application", "Dashboard", "Web Experience", "StoryMap",
             "Hub Site Application", "Hub Page", "Form", "Web Scene", "Application"}
SERVICE_TYPES = {"Map Service", "Feature Service", "Image Service", "Vector Tile Service",
                 "Scene Service", "WMS", "WMTS", "Elevation Layer", "Geoprocessing Service",
                 "Geocoding Service", "Network Analysis Service"}
ITEM_SLEUTELS = {"itemid", "webmap", "portalitemid", "mapid", "appid", "sourceitemid"}
HEX_RE = re.compile(r"\b[0-9a-f]{32}\b", re.I)
URL_ID_RE = re.compile(r"(?:[?&](?:id|webmap|appid|itemid)=|/items/)([0-9a-f]{32})", re.I)
SERVICE_RE = re.compile(r"https?://[^\s\"'<>]+?/rest/services/[^\s\"'<>?]+?/"
                        r"(?:MapServer|FeatureServer|ImageServer|VectorTileServer|SceneServer|GPServer|GeocodeServer|NAServer)"
                        r"(?:/\d+)?", re.I)
SERVICE_DELEN = re.compile(r"https?://([^/]+)(/.*?/rest/services/.+?/(?:mapserver|featureserver|imageserver|"
                           r"vectortileserver|sceneserver|gpserver|geocodeserver|naserver))(?:/(\d+))?/?$", re.I)

def verbind():
    gis = GIS(globals().get("VERBINDING") or "home")
    host = (urlparse(str(gis.url)).hostname or "").lower()
    if host != PORTAL.lower():
        raise RuntimeError(f"STOP: verbonden met {host}, verwacht {PORTAL}")
    if gis.users.me is None:
        raise RuntimeError("STOP: anoniem - eerst aanmelden in ArcGIS Pro")
    return gis

def host_van(url):
    return (urlparse(str(url or "")).hostname or "").lower()

def soort_host(host):
    if not host or host == PORTAL.lower() or host in [h.lower() for h in EIGEN_HOSTS]:
        return "eigen"
    if host in [h.lower() for h in ANDERE_OMGEVING]:
        return "andere omgeving"
    return "extern"

def service_sleutel(url):
    """(sleutel, laagnummer) voor een service-URL, anders (None, None)."""
    m = SERVICE_DELEN.match(str(url or "").split("?")[0].strip())
    if not m:
        return None, None
    return f"{m.group(1).lower()}{m.group(2).lower()}", m.group(3)

def groep_van(item):
    t = getattr(item, "type", "") or ""
    if t == "Web Map":
        return "webmap"
    if "workflow" in t.lower():
        return "workflow"
    if t in APP_TYPES or "application" in t.lower():
        return "app"
    if t in SERVICE_TYPES or "/rest/services/" in str(getattr(item, "url", "") or "").lower():
        return "service"
    return "overig"

def lees_data(item):
    try:
        data = item.get_data()
    except Exception:
        return None
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except Exception:
            return None
    return data if isinstance(data, (dict, list)) else None

def verwijzingen(data):
    """(zekere item-ID's, alle 32-tekens-ID's, service-URL's) uit de JSON van een item."""
    zeker = set()
    def loop(o, sleutel=""):
        if isinstance(o, dict):
            for k, v in o.items():
                loop(v, str(k))
        elif isinstance(o, list):
            for v in o:
                loop(v, sleutel)
        elif isinstance(o, str) and sleutel.lower().replace("_", "") in ITEM_SLEUTELS \
                and HEX_RE.fullmatch(o.strip()):
            zeker.add(o.strip().lower())
    loop(data)
    tekst = json.dumps(data, ensure_ascii=False)
    zeker |= {m.lower() for m in URL_ID_RE.findall(tekst)}
    return zeker, {m.lower() for m in HEX_RE.findall(tekst)}, set(SERVICE_RE.findall(tekst))

def webmap_lagen(data):
    """(titel, url, itemId, soort) voor elke laag en tabel in een web map, ook in groepslagen."""
    def loop(lijst, soort):
        for l in lijst or []:
            if not isinstance(l, dict):
                continue
            if l.get("layers") and not l.get("url"):
                yield from loop(l["layers"], soort)
                continue
            yield (l.get("title") or l.get("name") or "", l.get("url") or "",
                   str(l.get("itemId") or "").lower(), soort)
    yield from loop(data.get("operationalLayers"), "laag")
    yield from loop(data.get("tables"), "tabel")
    if BASISKAARTEN:
        yield from loop((data.get("baseMap") or {}).get("baseMapLayers"), "laag")

print("Functies geladen.")
```

---

## Stap 2 – uitleg

```text
## 2 – Verbinden en items ophalen (leest alleen)
Stopt bij een verkeerde portal. Haalt alle items op die jouw account mag zien.
```

## Stap 2 – code

```python
gis = verbind()
PORTAL_URL = str(gis.url).rstrip("/")
alle = gis.content.search(query="", max_items=MAX_ITEMS)
ITEMS = {i.id.lower(): i for i in alle}
print(f"Verbonden: {PORTAL_URL} | items zichtbaar voor dit account: {len(ITEMS)}")
print(Counter(groep_van(i) for i in alle))
if len(alle) >= MAX_ITEMS:
    print("LET OP: maximum bereikt - verhoog MAX_ITEMS in stap 0.")
```

---

## Stap 3 – uitleg

```text
## 3 – Relaties bepalen (leest alleen)
Leest elke app, workflow en web map en zoekt waar die naar verwijst. Duurt enkele minuten bij veel items.
```

## Stap 3 – code

```python
nodes, links, problemen = {}, {}, []
url_index = {}
for i in alle:
    k, _ = service_sleutel(getattr(i, "url", None))
    if k and groep_van(i) == "service":
        url_index.setdefault(k, i.id.lower())

def node_item(item):
    nid = item.id.lower()
    if nid not in nodes:
        url = str(getattr(item, "url", "") or "")
        nodes[nid] = {"id": nid, "name": item.title, "group": groep_van(item), "type": item.type,
                      "owner": getattr(item, "owner", ""), "access": getattr(item, "access", ""),
                      "url": url, "item": True, "flags": []}
        if soort_host(host_van(url)) == "andere omgeving":
            nodes[nid]["flags"].append("andere omgeving")
    return nid

def node_service(url):
    k, _ = service_sleutel(url)
    if k and k in url_index:
        return node_item(ITEMS[url_index[k]])
    if not k:   # geen ArcGIS-service, bv. WMS of WMTS van een andere organisatie
        k = str(url).split("?")[0].lower().split("://", 1)[-1]
    nid = f"svc:{k}"
    if nid not in nodes:
        soort = soort_host(host_van(url))
        groep = {"eigen": "service_los", "extern": "extern"}.get(soort, "service_los")
        m = re.search(r"/rest/services/(.+?)/(\w+Server)", str(url), re.I)
        naam = f"{m.group(1)} ({m.group(2)})" if m else str(url).split("?")[0].split("://", 1)[-1]
        nodes[nid] = {"id": nid, "name": naam, "group": groep, "type": "service-URL",
                      "owner": "", "access": "", "url": url.split("?")[0], "item": False,
                      "flags": ["andere omgeving"] if soort == "andere omgeving" else []}
    return nid

def link(bron, doel, laag_titel=None):
    if bron == doel:
        return
    soort = "normaal"
    if nodes[doel]["group"] == "ontbrekend":
        soort = "ontbrekend" + (", andere omgeving" if "andere omgeving" in nodes[doel]["flags"] else "")
    elif "andere omgeving" in nodes[doel]["flags"]:
        soort = "andere omgeving"
    if links.get((bron, doel), "normaal") == "normaal":
        links[(bron, doel)] = soort
    if soort != "normaal":
        problemen.append({"bron": bron, "doel": doel, "reden": soort, "laag": laag_titel or ""})

def node_ontbrekend(item_id):
    gevonden = None
    try:
        gevonden = gis.content.get(item_id)
    except Exception:
        pass
    if gevonden is not None:
        ITEMS[item_id] = gevonden
        return node_item(gevonden)
    nid = f"ontbrekend:{item_id}"
    nodes.setdefault(nid, {"id": nid, "name": f"Niet gevonden: {item_id}", "group": "ontbrekend",
                           "type": "item-ID", "owner": "", "access": "", "url": "", "item": False,
                           "flags": ["ontbrekend"]})
    return nid

lezen = [i for i in alle if groep_van(i) in ("app", "workflow", "webmap")]
niet_gelezen = []
data_gebruik = Counter()
for nr, item in enumerate(lezen, 1):
    bron = node_item(item)
    data = lees_data(item)
    if data is None:
        niet_gelezen.append(item.title)
        continue
    if groep_van(item) == "webmap" and isinstance(data, dict):
        alleen = {k: v for k, v in data.items() if BASISKAARTEN or k != "baseMap"}
        zeker, alle_ids, _ = verwijzingen(alleen)
        for titel, url, laag_id, soort in webmap_lagen(data):
            if laag_id and laag_id in ITEMS:
                doel = node_item(ITEMS[laag_id])
            elif laag_id:
                doel = node_ontbrekend(laag_id)
                if nodes[doel]["group"] == "ontbrekend" and soort_host(host_van(url)) == "andere omgeving":
                    nodes[doel]["url"] = url.split("?")[0]
                    if "andere omgeving" not in nodes[doel]["flags"]:
                        nodes[doel]["flags"].append("andere omgeving")
            elif url:
                doel = node_service(url)
            else:
                continue
            link(bron, doel, titel)
            k, nr_laag = service_sleutel(url)
            if MET_DATA and k and nr_laag is not None and nodes[doel]["group"] != "ontbrekend":
                lid = f"{soort}:{k}/{nr_laag}"
                nodes.setdefault(lid, {"id": lid, "name": titel or lid, "group": soort, "type": soort,
                                       "owner": "", "access": "", "url": f"{url.split('?')[0]}",
                                       "item": False, "flags": []})
                links.setdefault((doel, lid), "normaal")
                data_gebruik[lid] += 1
    else:
        zeker, alle_ids, urls = verwijzingen(data)
        for url in urls:
            if service_sleutel(url)[0]:
                link(bron, node_service(url))
    for doel_id in alle_ids & set(ITEMS) - {bron}:
        link(bron, node_item(ITEMS[doel_id]))
    for doel_id in zeker - set(ITEMS):
        if (bron, f"ontbrekend:{doel_id}") not in links:
            link(bron, node_ontbrekend(doel_id))
    if nr % 50 == 0:
        print(f"  {nr}/{len(lezen)} gelezen")

if ONGEBRUIKT:
    for i in alle:
        if groep_van(i) == "service":
            node_item(i)
elif FOCUS:   # wat je zoekt hoort in beeld, ook als het (nog) nergens gebruikt wordt, bv. een net gepubliceerde service
    for i in alle:
        if groep_van(i) == "service" and FOCUS.lower() in str(i.title).lower():
            node_item(i)

gebruikt = Counter(d for (_, d) in links)
for n in nodes.values():
    n["niveau"] = NIVEAU.get(n["group"], 3)
    n["val"] = 1 + (data_gebruik[n["id"]] if n["group"] in ("laag", "tabel") else gebruikt[n["id"]])

if FOCUS:
    omlaag, omhoog = {}, {}
    for (s, t) in links:
        omlaag.setdefault(s, set()).add(t)
        omhoog.setdefault(t, set()).add(s)
    def bereik(start, buren):
        gezien, rand = set(start), set(start)
        while rand:
            rand = {b for i in rand for b in buren.get(i, ())} - gezien
            gezien |= rand
        return gezien
    start = {i for i, n in nodes.items() if FOCUS.lower() in str(n["name"]).lower()}
    houden = bereik(start, omlaag) | bereik(start, omhoog)   # wat het gebruikt + wie het gebruikt
    houden |= {p["doel"] for p in problemen if p["bron"] in houden}   # probleemdoelen altijd zichtbaar in de grafiek
    nodes = {i: n for i, n in nodes.items() if i in houden}
    links = {k: v for k, v in links.items() if k[0] in houden and k[1] in houden}
    problemen = [p for p in problemen if p["bron"] in houden]
    print(f"Focus '{FOCUS}': {len(start)} startitem(s)")

problemen = [dict(t) for t in {tuple(sorted(p.items())) for p in problemen}]
print(f"Items: {len(nodes)} | relaties: {len(links)} | problemen: {len(problemen)}")
print(Counter(n["group"] for n in nodes.values()))
print("Per soort probleem:", dict(Counter(p["reden"] for p in problemen)))
per_bron = Counter((p["reden"], p["bron"]) for p in problemen)
for (reden, bron), aantal in sorted(per_bron.items(), key=lambda x: (x[0][0], -x[1]))[:30]:
    print(f"  {reden.upper()}: {nodes[bron]['name']} ({nodes[bron]['type']}) - {aantal}x")
if any(p["reden"].startswith("ontbrekend") for p in problemen):
    print("Let op: 'niet gevonden' = bestaat niet OF geen toegang voor dit account. Controleer met een beheeraccount.")
if niet_gelezen:
    print(f"Niet te lezen ({len(niet_gelezen)}):", ", ".join(niet_gelezen[:10]))
```

---

## Stap 4 – uitleg

```text
## 4 – Pagina en JSON opslaan
Schrijft relaties_<omgeving>_<datum>.html en .json in de uitvoermap uit stap 0 (Documenten\geo-uitvoer\relaties, buiten git). De pagina toont de keten van links naar rechts (apps, web maps, services, data); klik een item voor de hele keten en wat het raakt. Werkt zonder internet; 3D is optioneel. Bevat interne namen: niet openbaar delen.
```

## Stap 4 – code

```python
HTML = r"""<!DOCTYPE html>
<html lang="nl"><head><meta charset="utf-8"><title>Relaties __TITEL__</title>
<style>
:root{--rand:#d0d7de;--tekst:#1f2328;--stil:#57606a;--blauw:#0969da;--rood:#cf222e}
*{box-sizing:border-box}
body{margin:0;font-family:"Segoe UI",system-ui,Arial,sans-serif;font-size:13px;color:var(--tekst);background:#f6f8fa;overflow:hidden}
.paneel{position:absolute;top:12px;max-height:calc(100vh - 24px);overflow:auto;background:#fff;border:1px solid var(--rand);
border-radius:10px;padding:12px 14px;z-index:3;box-shadow:0 2px 10px rgba(31,35,40,.06)}
#links{left:12px;width:300px}#rechts{right:12px;width:340px;display:none}
h1{font-size:16px;margin:0 0 4px;line-height:1.3;overflow-wrap:anywhere}h2{font-size:12px;margin:14px 0 6px;text-transform:uppercase;letter-spacing:.04em;color:var(--stil)}
.meta{color:var(--stil);line-height:1.5}
.rij{display:flex;align-items:center;gap:8px;padding:2px 0;cursor:pointer;user-select:none}.rij.uit{opacity:.35}
.bol{width:10px;height:10px;border-radius:3px;flex:none}
input[type=search]{width:100%;padding:6px 9px;border:1px solid var(--rand);border-radius:6px;font:inherit}
button{font:inherit;font-size:12px;margin:6px 6px 0 0;padding:4px 10px;border:1px solid var(--rand);background:#f6f8fa;border-radius:6px;cursor:pointer}
button:hover{background:#eef1f4}
.naam{color:var(--blauw);cursor:pointer;overflow-wrap:anywhere}.naam:hover{text-decoration:underline}
ul{margin:2px 0 6px 16px;padding:0}li{margin:2px 0}
.prob{display:grid;grid-template-columns:auto 1fr;gap:4px 8px;padding:6px 0;border-bottom:1px solid #eef1f4}
.label{display:inline-block;align-self:start;padding:1px 6px;border-radius:10px;background:#ffebe9;color:var(--rood);font-size:11px;white-space:nowrap}
.label.oranje{background:#fff1e5;color:#bc4c00}
dl{margin:8px 0}dt{color:var(--stil);font-size:11px;margin-top:6px}dd{margin:0;overflow-wrap:anywhere}
.impact{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0}.impact>span{background:#f6f8fa;border:1px solid var(--rand);border-radius:6px;padding:2px 8px}
#kaart{position:absolute;left:0;top:0;width:100%;height:100%;cursor:grab;touch-action:none}#kaart.slepen{cursor:grabbing}
#wereld.zacht{transition:transform .45s ease}
.knoop{cursor:pointer}.knoop rect.vlak{fill:#fff;stroke:var(--rand);stroke-width:1}
.knoop:hover rect.vlak{stroke:#8c959f}
.knoop.probleem rect.vlak{stroke:var(--rood);stroke-width:1.5}
.knoop.ontbrekend rect.vlak{fill:#f6f8fa;stroke-dasharray:4 3}
.knoop.gekozen rect.vlak{stroke:var(--blauw);stroke-width:2.5}
.t1{font-size:12.5px;font-weight:600;fill:var(--tekst)}.t2{font-size:11px;fill:var(--stil)}.tel{font-size:11px;fill:var(--stil)}
.lijn{fill:none;stroke:#b6bec8;stroke-width:1.2}.lijn.fout{stroke:var(--rood);stroke-width:1.8}
.lijn.licht{stroke:var(--blauw);stroke-width:2}.lijn.fout.licht{stroke:var(--rood);stroke-width:2.4}
.dim{opacity:.12}
.kop{font-size:12px;font-weight:600;fill:var(--stil);letter-spacing:.04em}
#graph3d{position:absolute;inset:0;display:none;background:#fff}
#hint{position:absolute;bottom:10px;left:50%;transform:translateX(-50%);color:var(--stil);font-size:11.5px;background:rgba(255,255,255,.9);padding:3px 10px;border-radius:10px;z-index:2}
#leeg{position:absolute;top:45%;left:50%;transform:translateX(-50%);color:var(--stil);display:none}
</style>
</head><body>
<svg id="kaart"><defs>
<marker id="pijl" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="#b6bec8"/></marker>
<marker id="pijlRood" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="#cf222e"/></marker>
<marker id="pijlBlauw" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" fill="#0969da"/></marker>
</defs><g id="wereld"><g id="koppen"></g><g id="lijnen"></g><g id="knopen"></g></g></svg>
<div id="graph3d"></div>
<div id="leeg">Geen items om te tonen met deze keuzes.</div>
<div class="paneel" id="links">
<h1>Relaties __TITEL__</h1><div class="meta" id="meta"></div>
<h2>Zoeken</h2><input type="search" id="zoek" list="namen" placeholder="Naam van een item ..."><datalist id="namen"></datalist>
<h2>Soorten <span style="text-transform:none;letter-spacing:0">(klik = aan/uit)</span></h2><div id="legenda"></div>
<h2>Weergave</h2>
<label><input type="checkbox" id="alleenProblemen"> Alleen problemen en wat ermee samenhangt</label><br>
<button id="passend">Passend maken</button><button id="alles">Alles tonen</button><button id="wissel3d">3D-weergave</button>
<h2 id="probKop"></h2><div id="problemen"></div>
<p class="meta" style="margin-top:12px">Lees van links naar rechts: een app gebruikt een web map, die een service gebruikt, die data toont. Klik een item: de hele keten licht op en rechts staat wat het raakt. Rood = niet gevonden of andere omgeving.</p>
</div>
<div class="paneel" id="rechts"></div>
<div id="hint">Slepen = schuiven · scrollwiel = zoomen · klik = keten tonen · klik op lege plek = alles weer zichtbaar</div>
<script>
const D = __DATA__;
const veilig = t => String(t ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const kleur = Object.fromEntries(D.groepen.map(g => [g.group, g.kleur]));
const groepLabel = Object.fromEntries(D.groepen.map(g => [g.group, g.label]));
const knoop = Object.fromEntries(D.nodes.map(n => [n.id, n]));
const uit = {}, inn = {};
D.links.forEach(l => { l.s = l.source; l.t = l.target; (uit[l.s] ??= []).push(l); (inn[l.t] ??= []).push(l); });
const verborgen = new Set();
let alleenProb = false, gekozen = null, Graph3D = null;
const SVGNS = "http://www.w3.org/2000/svg";

// Kolommen: vaste plek per soort; onbekende soorten (niet gevonden, extern, overig) volgen hun bron
const BASIS = {app: 0, workflow: 0, webmap: 1, service: 2, service_los: 2, laag: 3, tabel: 3};
const KOLOMKOP = ["APPS", "WEB MAPS", "SERVICES", "DATA"];
const KB = 236, H = 44, RIJ = 10, KOLAFSTAND = 110, BOVEN = 56;

const korteId = id => String(id).replace(/^.*:/, "").slice(-6);
const titel = n => n.group === "ontbrekend" ? "Niet gevonden" : n.name;
const ondertitel = n => n.group === "ontbrekend" ? `item-id …${korteId(n.id)} · of geen toegang`
  : `${groepLabel[n.group] ? groepLabel[n.group].replace(/ \(.*\)$/, "") : n.group}${n.type && n.type !== n.group ? " · " + n.type : ""}`;
const kort = (t, max) => t.length > max ? t.slice(0, max - 1) + "…" : t;

// Wat hangt met een probleem samen (voor de filter)
const probSet = new Set();
D.links.filter(l => l.soort !== "normaal").forEach(l => { probSet.add(l.s); probSet.add(l.t); });
D.nodes.filter(n => (n.flags || []).length).forEach(n => probSet.add(n.id));
[...probSet].forEach(id => { const st = [id]; while (st.length) { const x = st.pop(); (inn[x] || []).forEach(l => { if (!probSet.has(l.s)) { probSet.add(l.s); st.push(l.s); } }); } });
const zichtbaar = id => { const n = knoop[id]; return n && !verborgen.has(n.group) && (!alleenProb || probSet.has(id)); };

function keten(id) {   // id + alles wat het (indirect) gebruikt + alles wat het (indirect) gebruikt
  const omhoog = new Set([id]), omlaag = new Set([id]);
  let st = [id]; while (st.length) { const x = st.pop(); (inn[x] || []).forEach(l => { if (!omhoog.has(l.s)) { omhoog.add(l.s); st.push(l.s); } }); }
  st = [id]; while (st.length) { const x = st.pop(); (uit[x] || []).forEach(l => { if (!omlaag.has(l.t)) { omlaag.add(l.t); st.push(l.t); } }); }
  return {omhoog, omlaag, alle: new Set([...omhoog, ...omlaag])};
}

// ---------- opbouw: kolommen, volgorde met weinig kruisingen, posities ----------
let POS = {}, maat = {w: 0, h: 0};
function opbouw() {
  const ids = D.nodes.map(n => n.id).filter(zichtbaar), vis = new Set(ids);
  const kol = {};
  ids.forEach(id => kol[id] = BASIS[knoop[id].group]);
  const ouders = id => (inn[id] || []).map(l => l.s).filter(s => vis.has(s));
  const kinderen = id => (uit[id] || []).map(l => l.t).filter(t => vis.has(t));
  for (let r = 0; r < 4; r++) ids.forEach(id => {
    if (knoop[id].group in BASIS) return;
    const ps = ouders(id).filter(p => kol[p] !== undefined), cs = kinderen(id).filter(c => kol[c] !== undefined);
    kol[id] = ps.length ? Math.min(3, Math.max(...ps.map(p => kol[p])) + 1) : cs.length ? Math.max(0, Math.min(...cs.map(c => kol[c])) - 1) : 2;
  });
  ids.forEach(id => { if (kol[id] === undefined) kol[id] = 2; });
  const kolommen = [[], [], [], []];
  ids.forEach(id => kolommen[kol[id]].push(id));
  kolommen.forEach(k => k.sort((a, b) => (knoop[a].group + titel(knoop[a])).localeCompare(knoop[b].group + titel(knoop[b]), "nl")));
  const plek = {};
  const nummer = () => kolommen.forEach(k => k.forEach((id, i) => plek[id] = i / Math.max(1, k.length - 1)));
  const gem = (arr, d) => arr.length ? arr.reduce((s, x) => s + plek[x], 0) / arr.length : d;
  nummer();
  for (let ronde = 0; ronde < 6; ronde++) {   // zwaartepunt-methode: buren op gelijke hoogte, minder kruisende lijnen
    for (let c = 1; c < 4; c++) { kolommen[c].sort((a, b) => gem(ouders(a), plek[a]) - gem(ouders(b), plek[b])); nummer(); }
    for (let c = 2; c >= 0; c--) { kolommen[c].sort((a, b) => gem(kinderen(a), plek[a]) - gem(kinderen(b), plek[b])); nummer(); }
  }
  const hoogste = Math.max(1, ...kolommen.map(k => k.length));
  POS = {};
  kolommen.forEach((k, c) => {
    const start = BOVEN + (hoogste - k.length) * (H + RIJ) / 2;
    k.forEach((id, i) => POS[id] = {x: c * (KB + KOLAFSTAND), y: start + i * (H + RIJ), kol: c});
  });
  maat = {w: 4 * KB + 3 * KOLAFSTAND, h: BOVEN + hoogste * (H + RIJ)};
  teken(kolommen, vis);
}

function el(naam, attrs, ouder) { const e = document.createElementNS(SVGNS, naam); for (const k in attrs) e.setAttribute(k, attrs[k]); if (ouder) ouder.appendChild(e); return e; }

function teken(kolommen, vis) {
  const koppen = document.getElementById("koppen"), lijnen = document.getElementById("lijnen"), knopen = document.getElementById("knopen");
  koppen.innerHTML = lijnen.innerHTML = knopen.innerHTML = "";
  document.getElementById("leeg").style.display = vis.size ? "none" : "block";
  kolommen.forEach((k, c) => { if (!k.length) return;
    const t = el("text", {x: c * (KB + KOLAFSTAND), y: 30, class: "kop"}, koppen); const mis = k.filter(id => knoop[id].group === "ontbrekend").length;
    t.textContent = `${KOLOMKOP[c]}  ·  ${k.length - mis}` + (mis ? `  (+${mis} niet gevonden)` : ""); });
  D.links.forEach(l => {
    if (!vis.has(l.s) || !vis.has(l.t)) return;
    const a = POS[l.s], b = POS[l.t], ya = a.y + H / 2, yb = b.y + H / 2;
    let d;
    if (b.kol > a.kol) { const x1 = a.x + KB, x2 = b.x - 2, m = (x2 - x1) / 2; d = `M${x1} ${ya}C${x1 + m} ${ya},${x2 - m} ${yb},${x2} ${yb}`; }
    else { const x1 = a.x, x2 = b.x - 2, bocht = 46 + Math.abs(yb - ya) * 0.08; d = `M${x1} ${ya}C${x1 - bocht} ${ya},${x2 - bocht} ${yb},${x2} ${yb}`; }
    const fout = l.soort !== "normaal";
    const p = el("path", {d, class: "lijn" + (fout ? " fout" : ""), "marker-end": fout ? "url(#pijlRood)" : "url(#pijl)"}, lijnen);
    p.dataset.s = l.s; p.dataset.t = l.t;
    const tt = el("title", {}, p); tt.textContent = `${titel(knoop[l.s])} → ${titel(knoop[l.t])}${fout ? " (" + l.soort + ")" : ""}`;
  });
  Object.entries(POS).forEach(([id, p]) => {
    const n = knoop[id], fout = (n.flags || []).length || n.group === "ontbrekend";
    const g = el("g", {class: "knoop" + (fout ? " probleem" : "") + (n.group === "ontbrekend" ? " ontbrekend" : ""), transform: `translate(${p.x},${p.y})`}, knopen);
    g.dataset.id = id;
    el("rect", {class: "vlak", width: KB, height: H, rx: 8}, g);
    el("rect", {x: 0, y: 0, width: 5, height: H, rx: 2.5, fill: kleur[n.group] || "#999"}, g);
    const t1 = el("text", {x: 14, y: 18, class: "t1"}, g); t1.textContent = kort(titel(n), 30);
    const t2 = el("text", {x: 14, y: 34, class: "t2"}, g); t2.textContent = kort(ondertitel(n), 38);
    const nIn = (inn[id] || []).length;
    if (nIn > 1) { const t3 = el("text", {x: KB - 10, y: 18, class: "tel", "text-anchor": "end"}, g); t3.textContent = `${nIn}×`; }
    const tt = el("title", {}, g); tt.textContent = `${titel(n)}\n${ondertitel(n)}${nIn ? `\nGebruikt door ${nIn}` : ""}`;
    g.addEventListener("click", e => { e.stopPropagation(); if (!gesleept) toon(id); });
  });
  markeer();
}

function markeer() {
  const k = gekozen && POS[gekozen] ? keten(gekozen).alle : null;
  document.querySelectorAll(".knoop").forEach(g => { g.classList.toggle("dim", !!k && !k.has(g.dataset.id)); g.classList.toggle("gekozen", g.dataset.id === gekozen); });
  document.querySelectorAll(".lijn").forEach(p => {
    const aan = !!k && k.has(p.dataset.s) && k.has(p.dataset.t);
    p.classList.toggle("dim", !!k && !aan); p.classList.toggle("licht", aan);
    const fout = p.classList.contains("fout");
    p.setAttribute("marker-end", fout ? "url(#pijlRood)" : aan ? "url(#pijlBlauw)" : "url(#pijl)");
  });
}

// ---------- schuiven en zoomen ----------
const svg = document.getElementById("kaart"), wereld = document.getElementById("wereld");
let V = {k: 1, x: 0, y: 0}, gesleept = false;
const zet = (zacht) => { wereld.classList.toggle("zacht", !!zacht); wereld.style.transform = `translate(${V.x}px,${V.y}px) scale(${V.k})`; };
const linksVrij = () => document.getElementById("links").getBoundingClientRect().right + 16;
const rechtsVrij = () => { const r = document.getElementById("rechts"); return r.style.display === "block" ? innerWidth - r.getBoundingClientRect().left + 16 : 16; };
function passend(zacht) {
  const bw = innerWidth - linksVrij() - rechtsVrij(), bh = innerHeight - 40;
  // past het niet in de hoogte, dan op breedte passend (leesbaar) en verticaal schuiven/scrollen
  V.k = Math.max(0.15, Math.min(1.15, bw / (maat.w + 40), Math.max(bh / (maat.h + 20), 0.62)));
  V.x = linksVrij() + (bw - maat.w * V.k) / 2; V.y = 16 + Math.max(0, (bh - maat.h * V.k) / 2);
  zet(zacht);
}
function centreer(id) {
  const p = POS[id]; if (!p) return;
  const bwVrij = innerWidth - linksVrij() - rechtsVrij();
  if (Math.min(bwVrij / (maat.w + 40), (innerHeight - 40) / (maat.h + 20)) >= 0.6) { passend(true); return; }   // past leesbaar tussen de panelen
  const sx = V.x + p.x * V.k, sy = V.y + p.y * V.k;
  if (sx >= linksVrij() && sx + KB * V.k <= innerWidth - rechtsVrij() && sy >= 10 && sy + H * V.k <= innerHeight - 40) return;   // al in beeld
  const bw = innerWidth - linksVrij() - rechtsVrij();
  if (V.k < 0.6) V.k = 0.8;
  V.x = linksVrij() + bw / 2 - (p.x + KB / 2) * V.k; V.y = innerHeight / 2 - (p.y + H / 2) * V.k; zet(true);
}
svg.addEventListener("wheel", e => { e.preventDefault();
  const f = Math.exp(-e.deltaY * 0.0015), k = Math.max(0.1, Math.min(3, V.k * f));
  V.x = e.clientX - (e.clientX - V.x) * k / V.k; V.y = e.clientY - (e.clientY - V.y) * k / V.k; V.k = k; zet(false); }, {passive: false});
let sleep = null;
svg.addEventListener("pointerdown", e => { sleep = {x: e.clientX, y: e.clientY, vx: V.x, vy: V.y}; gesleept = false; });
addEventListener("pointermove", e => { if (!sleep) return; const dx = e.clientX - sleep.x, dy = e.clientY - sleep.y;
  if (Math.abs(dx) + Math.abs(dy) > 4) { gesleept = true; svg.classList.add("slepen"); }
  if (gesleept) { V.x = sleep.vx + dx; V.y = sleep.vy + dy; zet(false); } });
addEventListener("pointerup", () => { sleep = null; svg.classList.remove("slepen"); setTimeout(() => gesleept = false, 0); });
svg.addEventListener("click", () => { if (!gesleept && gekozen) { gekozen = null; document.getElementById("rechts").style.display = "none"; markeer(); } });

// ---------- paneel links ----------
const m = D.meta;
document.getElementById("meta").innerHTML = `${veilig(m.omgeving)} · ${veilig(m.datum)} ${veilig(m.tijd)}<br>${D.nodes.length} items · ${D.links.length} relaties`
  + (m.focus ? `<br>Focus: ${veilig(m.focus)}` : "") + `<br>${veilig(m.portal)}`;
const aantal = {}; D.nodes.forEach(n => aantal[n.group] = (aantal[n.group] || 0) + 1);
function legenda() {
  document.getElementById("legenda").innerHTML = D.groepen.filter(g => aantal[g.group]).map(g =>
    `<div class="rij ${verborgen.has(g.group) ? "uit" : ""}" data-g="${g.group}"><span class="bol" style="background:${g.kleur}"></span>${veilig(g.label)} <span class="meta">${aantal[g.group]}</span></div>`).join("");
  document.querySelectorAll("#legenda .rij").forEach(r => r.onclick = () => {
    const g = r.dataset.g; verborgen.has(g) ? verborgen.delete(g) : verborgen.add(g); legenda(); opbouw(); passend(true); ververs3d(); });
}
legenda();
document.getElementById("namen").innerHTML = [...new Set(D.nodes.map(n => titel(n)))].sort().map(n => `<option value="${veilig(n)}">`).join("");
document.getElementById("zoek").addEventListener("change", e => {
  const q = e.target.value.trim().toLowerCase(); if (!q) return;
  const n = D.nodes.find(n => titel(n).toLowerCase() === q) || D.nodes.find(n => titel(n).toLowerCase().includes(q));
  if (n) toon(n.id);
});
const naam = id => { const n = knoop[id]; return `<span class="naam" data-id="${veilig(id)}">${veilig(n ? (n.group === "ontbrekend" ? "Niet gevonden (…" + korteId(id) + ")" : n.name) : id)}</span>`; };
function koppelNamen(el) { el.querySelectorAll(".naam").forEach(s => s.onclick = () => toon(s.dataset.id)); }
const pk = document.getElementById("probKop");
pk.textContent = D.problemen.length ? `Problemen · ${D.problemen.length}` : "Geen problemen gevonden";
pk.style.color = D.problemen.length ? "var(--rood)" : "";
const pl = document.getElementById("problemen");
pl.innerHTML = D.problemen.map(p => `<div class="prob"><span class="label ${p.reden.startsWith("andere") ? "oranje" : ""}">${veilig(p.reden)}</span><div>${naam(p.bron)}<br><span class="meta">gebruikt</span> ${naam(p.doel)}${p.laag ? `<br><span class="meta">laag: ${veilig(p.laag)}</span>` : ""}</div></div>`).join("");
koppelNamen(pl);

// ---------- details rechts ----------
function lijst(arr, kant) {
  if (!arr || !arr.length) return "<span class='meta'>geen</span>";
  return "<ul>" + arr.map(l => `<li>${naam(kant === "in" ? l.s : l.t)}${l.soort !== "normaal" ? ` <span class="label">${veilig(l.soort)}</span>` : ""}</li>`).join("") + "</ul>";
}
function telling(set, id) {
  const t = {}; set.forEach(x => { if (x !== id && knoop[x]) t[knoop[x].group] = (t[knoop[x].group] || 0) + 1; });
  const delen = D.groepen.filter(g => t[g.group]).map(g => `<span><span class="bol" style="display:inline-block;background:${g.kleur}"></span> ${t[g.group]} ${veilig(g.label.replace(/ \(.*\)$/, "").toLowerCase())}</span>`);
  return delen.length ? `<div class="impact">${delen.join("")}</div>` : "<span class='meta'>niets</span>";
}
function toon(id) {
  const n = knoop[id]; if (!n) return;
  let opnieuw = false;
  if (verborgen.has(n.group)) { verborgen.delete(n.group); legenda(); opnieuw = true; }
  if (alleenProb && !probSet.has(id)) { alleenProb = false; document.getElementById("alleenProblemen").checked = false; opnieuw = true; }
  gekozen = id;
  if (opnieuw) opbouw(); else markeer();
  const k = keten(id), r = document.getElementById("rechts");
  r.style.display = "block";
  r.innerHTML = `<button id="sluit" style="float:right;margin:0">Sluiten</button><h1>${veilig(titel(n))}</h1>
    <div class="meta">${veilig(ondertitel(n))}</div>
    ${(n.flags || []).map(f => `<span class="label">${veilig(f)}</span> `).join("")}
    <h2>Raakt bij een wijziging</h2>${telling(k.omhoog, id)}
    <h2>Hangt af van</h2>${telling(k.omlaag, id)}
    <dl>${n.owner ? `<dt>Eigenaar</dt><dd>${veilig(n.owner)}</dd>` : ""}${n.access ? `<dt>Toegang</dt><dd>${veilig(n.access)}</dd>` : ""}
    ${n.item ? `<dt>Item-ID</dt><dd>${veilig(n.id)}</dd><dd><a href="${veilig(m.portal)}/home/item.html?id=${encodeURIComponent(n.id)}" target="_blank" rel="noopener">Openen in de portal</a></dd>` : ""}
    ${n.group === "ontbrekend" ? `<dt>Gezocht item-ID</dt><dd>${veilig(String(n.id).replace(/^.*:/, ""))}</dd>` : ""}
    ${n.url ? `<dt>URL</dt><dd>${veilig(n.url)}</dd>` : ""}</dl>
    <h2>Direct gebruikt door · ${(inn[id] || []).length}</h2>${lijst(inn[id], "in")}
    <h2>Gebruikt direct · ${(uit[id] || []).length}</h2>${lijst(uit[id], "uit")}`;
  koppelNamen(r);
  document.getElementById("sluit").onclick = () => { r.style.display = "none"; gekozen = null; markeer(); };
  if (Graph3D && document.getElementById("graph3d").style.display === "block") return;
  centreer(id);
}

document.getElementById("alleenProblemen").onchange = e => { alleenProb = e.target.checked; opbouw(); passend(true); ververs3d(); };
document.getElementById("alles").onclick = () => { verborgen.clear(); alleenProb = false; gekozen = null;
  document.getElementById("alleenProblemen").checked = false; document.getElementById("rechts").style.display = "none"; legenda(); opbouw(); passend(true); ververs3d(); };
document.getElementById("passend").onclick = () => passend(true);
addEventListener("resize", () => passend(false));

// ---------- optioneel: 3D (laadt pas bij klikken, van cdn.jsdelivr.net) ----------
function ververs3d() { if (Graph3D) Graph3D.nodeVisibility(n => zichtbaar(n.id)).linkVisibility(l => zichtbaar(l.s) && zichtbaar(l.t)); }
document.getElementById("wissel3d").onclick = e => {
  const vak = document.getElementById("graph3d"), aan = vak.style.display !== "block";
  vak.style.display = aan ? "block" : "none"; svg.style.display = aan ? "none" : "block";
  document.getElementById("hint").style.display = aan ? "none" : "block";
  e.target.textContent = aan ? "2D-weergave" : "3D-weergave";
  if (!aan || Graph3D) return;
  const s = document.createElement("script");
  s.src = "https://cdn.jsdelivr.net/npm/3d-force-graph@1.80.3/dist/3d-force-graph.min.js";
  s.onload = () => {
    Graph3D = new ForceGraph3D(vak).backgroundColor("#ffffff")
      .graphData({nodes: D.nodes.map(n => ({...n})), links: D.links.map(l => ({source: l.s, target: l.t, soort: l.soort, s: l.s, t: l.t}))})
      .nodeId("id").nodeVal(n => n.group === "ontbrekend" ? 1 : Math.min(8, n.val || 1))
      .nodeColor(n => kleur[n.group] || "#999").nodeLabel(n => veilig(titel(n)))
      .linkColor(l => l.soort === "normaal" ? "#8c959f" : "#cf222e").linkOpacity(0.6)
      .linkDirectionalArrowLength(3).linkDirectionalArrowRelPos(1)
      .dagMode("lr").dagLevelDistance(70).onDagError(() => {}).onNodeClick(n => toon(n.id));
    ververs3d();
  };
  s.onerror = () => { vak.innerHTML = "<p style='padding:40px 340px'>De 3D-weergave kon niet laden (cdn.jsdelivr.net niet bereikbaar). De 2D-weergave werkt zonder internet.</p>"; };
  document.head.appendChild(s);
};

opbouw(); passend(false);
</script></body></html>
"""

nu = datetime.now()
gegevens = {
    "meta": {"omgeving": OMGEVING, "portal": PORTAL_URL, "datum": f"{nu:%d-%m-%Y}", "tijd": f"{nu:%H:%M}",
             "focus": FOCUS, "met_data": MET_DATA, "basiskaarten": BASISKAARTEN, "versie": "relaties 4"},
    "groepen": GROEPEN,
    "nodes": list(nodes.values()),
    "links": [{"source": s, "target": t, "soort": v} for (s, t), v in links.items()],
    "problemen": problemen,
}
naam = f"relaties_{OMGEVING}_{nu:%Y%m%d_%H%M}" + (f"_{re.sub(r'[^A-Za-z0-9_-]+', '_', FOCUS)}" if FOCUS else "")
(UITVOERMAP / f"{naam}.json").write_text(json.dumps(gegevens, ensure_ascii=False, indent=1), encoding="utf-8")
titel = OMGEVING + (f" · {FOCUS}" if FOCUS else "")
pagina = (HTML.replace("__DATA__", json.dumps(gegevens, ensure_ascii=False).replace("</", "<\\/"))
              .replace("__TITEL__", titel.replace("<", "&lt;")))
(UITVOERMAP / f"{naam}.html").write_text(pagina, encoding="utf-8")
print("Opgeslagen in", UITVOERMAP)
print(" ", naam + ".html  (dubbelklik om te openen)")
print(" ", naam + ".json")
```
