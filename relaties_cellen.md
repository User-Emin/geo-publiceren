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
Schrijft relaties_<omgeving>_<datum>.html en .json in de uitvoermap uit stap 0 (Documenten\geo-uitvoer\relaties, buiten git). Open de HTML met een dubbelklik. Bevat interne namen: niet openbaar delen.
```

## Stap 4 – code

```python
HTML = r"""<!DOCTYPE html>
<html lang="nl"><head><meta charset="utf-8"><title>Relaties __TITEL__</title>
<style>
body{margin:0;font-family:"Segoe UI",Arial,sans-serif;font-size:13px;color:#1f2328;background:#fff;overflow:hidden}
.paneel{position:absolute;top:10px;max-height:calc(100vh - 22px);overflow:auto;background:rgba(255,255,255,.97);
border:1px solid #d0d7de;border-radius:8px;padding:10px 12px;z-index:2;box-shadow:0 1px 4px rgba(0,0,0,.08)}
#links{left:10px;width:310px}#rechts{right:10px;width:330px;display:none}
h1{font-size:16px;margin:0 0 2px}h2{font-size:13px;margin:12px 0 4px}.meta{color:#57606a}
.rij{display:flex;align-items:center;gap:6px;margin:2px 0;cursor:pointer;user-select:none}.rij.uit{opacity:.35}
.bol{width:11px;height:11px;border-radius:50%;flex:none;border:1px solid rgba(0,0,0,.25)}
input[type=search]{width:100%;box-sizing:border-box;padding:5px 7px;border:1px solid #d0d7de;border-radius:5px}
button{font-size:12px;margin:4px 4px 0 0;padding:3px 9px;border:1px solid #d0d7de;background:#f6f8fa;border-radius:5px;cursor:pointer}
.rood{color:#b3261e}.naam{color:#0969da;cursor:pointer;overflow-wrap:anywhere}.naam:hover{text-decoration:underline}
ul{margin:2px 0 6px 16px;padding:0}li{margin:1px 0}
table{border-collapse:collapse;width:100%;font-size:12px;table-layout:fixed}td{border-bottom:1px solid #eee;padding:3px 4px;vertical-align:top;overflow-wrap:anywhere}td:first-child{width:92px}
.label{display:inline-block;padding:0 5px;border-radius:8px;background:#ffebe9;color:#b3261e;font-size:11px;margin-right:3px}
#fout{display:none;position:absolute;left:340px;right:360px;top:10px;padding:12px;background:#fff4f4;border:1px solid #f5c2c7;border-radius:8px;z-index:2}
dd{margin:0 0 6px 0;word-break:break-all}dt{color:#57606a;font-size:11px}
</style>
<script src="https://cdn.jsdelivr.net/npm/3d-force-graph@1.80.3/dist/3d-force-graph.min.js"></script>
</head><body>
<div class="paneel" id="links">
<h1>Relaties __TITEL__</h1><div class="meta" id="meta"></div>
<h2>Zoeken</h2><input type="search" id="zoek" list="namen" placeholder="Naam van een item ..."><datalist id="namen"></datalist>
<h2>Legenda <span class="meta">(klik = aan/uit)</span></h2><div id="legenda"></div>
<h2>Weergave</h2>
<label><input type="checkbox" id="alleenProblemen"> Alleen problemen en wat ermee samenhangt</label><br>
<button id="opbouw">Opbouw uit</button><button id="alles">Alles tonen</button>
<h2 class="rood" id="probKop"></h2><div id="problemen"></div>
<p class="meta">Pijl: bron gebruikt doel. Rood: verwijzing naar een item dat niet gevonden wordt, of naar een andere omgeving. Klik op een bol of naam voor details.</p>
</div>
<div class="paneel" id="rechts"></div>
<div id="fout"><b>De 3D-weergave kon niet laden.</b> Waarschijnlijk is cdn.jsdelivr.net niet bereikbaar. Zoeken, legenda, details en de lijst met problemen werken wel; alle gegevens staan ook in het JSON-bestand.</div>
<div id="graph"></div>
<script>
const D = __DATA__;
const veilig = t => String(t ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const kleur = Object.fromEntries(D.groepen.map(g => [g.group, g.kleur]));
const groepLabel = Object.fromEntries(D.groepen.map(g => [g.group, g.label]));
const knoop = Object.fromEntries(D.nodes.map(n => [n.id, n]));
const uit = {}, inn = {};
D.links.forEach(l => { l.s = l.source; l.t = l.target; (uit[l.s] ??= []).push(l); (inn[l.t] ??= []).push(l); });
const verborgen = new Set();
let alleenProb = false, Graph = null, opbouw = true;

const probSet = new Set();
D.links.filter(l => l.soort !== "normaal").forEach(l => { probSet.add(l.s); probSet.add(l.t); });
D.nodes.filter(n => n.flags.length).forEach(n => probSet.add(n.id));
const wachtrij = [...probSet];
while (wachtrij.length) { const id = wachtrij.pop(); (inn[id] || []).forEach(l => { if (!probSet.has(l.s)) { probSet.add(l.s); wachtrij.push(l.s); } }); }
const zichtbaar = id => { const n = knoop[id]; return n && !verborgen.has(n.group) && (!alleenProb || probSet.has(id)); };

const m = D.meta;
document.getElementById("meta").innerHTML = `${veilig(m.omgeving)} · ${veilig(m.datum)} ${veilig(m.tijd)}<br>${D.nodes.length} items · ${D.links.length} relaties`
  + (m.focus ? `<br>Focus: ${veilig(m.focus)}` : "") + `<br>${veilig(m.portal)}`;

const aantal = {}; D.nodes.forEach(n => aantal[n.group] = (aantal[n.group] || 0) + 1);
function legenda() {
  document.getElementById("legenda").innerHTML = D.groepen.filter(g => aantal[g.group]).map(g =>
    `<div class="rij ${verborgen.has(g.group) ? "uit" : ""}" data-g="${g.group}"><span class="bol" style="background:${g.kleur}"></span>${veilig(g.label)} (${aantal[g.group]})</div>`).join("");
  document.querySelectorAll("#legenda .rij").forEach(r => r.onclick = () => {
    const g = r.dataset.g; verborgen.has(g) ? verborgen.delete(g) : verborgen.add(g); legenda(); ververs(); });
}
legenda();

document.getElementById("namen").innerHTML = [...new Set(D.nodes.map(n => n.name))].sort().map(n => `<option value="${veilig(n)}">`).join("");
document.getElementById("zoek").addEventListener("change", e => {
  const q = e.target.value.trim().toLowerCase(); if (!q) return;
  const n = D.nodes.find(n => n.name.toLowerCase() === q) || D.nodes.find(n => n.name.toLowerCase().includes(q));
  if (n) toon(n.id);
});

const naam = id => `<span class="naam" data-id="${veilig(id)}">${veilig(knoop[id] ? knoop[id].name : id)}</span>`;
function koppelNamen(el) { el.querySelectorAll(".naam").forEach(s => s.onclick = () => toon(s.dataset.id)); }

document.getElementById("probKop").textContent = D.problemen.length ? `Problemen (${D.problemen.length})` : "Geen problemen gevonden";
const pl = document.getElementById("problemen");
pl.innerHTML = D.problemen.length ? "<table>" + D.problemen.map(p =>
  `<tr><td><span class="label">${veilig(p.reden)}</span></td><td>${naam(p.bron)}<br>&rarr; ${naam(p.doel)}${p.laag ? `<br><span class="meta">laag: ${veilig(p.laag)}</span>` : ""}</td></tr>`).join("") + "</table>" : "";
koppelNamen(pl);

function lijst(arr, kant) {
  if (!arr || !arr.length) return "<span class='meta'>geen</span>";
  return "<ul>" + arr.map(l => `<li>${naam(kant === "in" ? l.s : l.t)}${l.soort !== "normaal" ? ` <span class="label">${veilig(l.soort)}</span>` : ""}</li>`).join("") + "</ul>";
}
function toon(id) {
  const n = knoop[id]; if (!n) return;
  if (verborgen.has(n.group)) { verborgen.delete(n.group); legenda(); }
  if (alleenProb && !probSet.has(id)) { alleenProb = false; document.getElementById("alleenProblemen").checked = false; }
  ververs();
  const r = document.getElementById("rechts");
  r.style.display = "block";
  r.innerHTML = `<button id="sluit" style="float:right">Sluiten</button><h1>${veilig(n.name)}</h1>
    ${n.flags.map(f => `<span class="label">${veilig(f)}</span>`).join("")}
    <dl><dt>Soort</dt><dd><span class="bol" style="display:inline-block;background:${kleur[n.group] || "#999"}"></span> ${veilig(groepLabel[n.group] || n.group)} · ${veilig(n.type)}</dd>
    ${n.owner ? `<dt>Eigenaar</dt><dd>${veilig(n.owner)}</dd>` : ""}${n.access ? `<dt>Toegang</dt><dd>${veilig(n.access)}</dd>` : ""}
    ${n.item ? `<dt>Item-ID</dt><dd>${veilig(n.id)}</dd><dd><a href="${veilig(m.portal)}/home/item.html?id=${encodeURIComponent(n.id)}" target="_blank" rel="noopener">Openen in de portal</a></dd>` : ""}
    ${n.url ? `<dt>URL</dt><dd>${veilig(n.url)}</dd>` : ""}</dl>
    <h2>Gebruikt door (${(inn[id] || []).length})</h2>${lijst(inn[id], "in")}
    <h2>Gebruikt (${(uit[id] || []).length})</h2>${lijst(uit[id], "uit")}`;
  koppelNamen(r);
  document.getElementById("sluit").onclick = () => r.style.display = "none";
  if (Graph && n.x !== undefined) {
    const f = 1 + 160 / (Math.hypot(n.x, n.y, n.z) || 1);
    Graph.cameraPosition({x: n.x * f, y: n.y * f, z: n.z * f}, n, 1200);
  }
}
function ververs() {
  if (Graph) Graph.nodeVisibility(n => zichtbaar(n.id)).linkVisibility(l => zichtbaar(l.s) && zichtbaar(l.t));
}
document.getElementById("alleenProblemen").onchange = e => { alleenProb = e.target.checked; ververs(); };
document.getElementById("alles").onclick = () => { verborgen.clear(); alleenProb = false; document.getElementById("alleenProblemen").checked = false; legenda(); ververs(); if (Graph) Graph.zoomToFit(800); };

if (typeof ForceGraph3D === "undefined") {
  document.getElementById("fout").style.display = "block";
  document.getElementById("opbouw").style.display = "none";
} else {
  Graph = new ForceGraph3D(document.getElementById("graph"))
    .backgroundColor("#ffffff")
    .graphData({nodes: D.nodes, links: D.links})
    .nodeId("id").nodeVal("val")
    .nodeColor(n => kleur[n.group] || "#999999")
    .nodeLabel(n => `<div style="background:#fff;color:#1f2328;padding:3px 6px;border:1px solid #d0d7de;border-radius:4px">${veilig(n.name)}<br><small>${veilig(groepLabel[n.group] || n.group)}</small></div>`)
    .linkColor(l => l.soort === "normaal" ? "#8c959f" : "#c62828")
    .linkWidth(l => l.soort === "normaal" ? 0 : 1.6).linkOpacity(0.6)
    .linkDirectionalArrowLength(3).linkDirectionalArrowRelPos(1)
    .linkDirectionalArrowColor(l => l.soort === "normaal" ? "#57606a" : "#c62828")
    .dagMode("td").dagLevelDistance(60).onDagError(() => {})
    .onNodeClick(n => toon(n.id));
  ververs();
  document.getElementById("opbouw").onclick = e => {
    opbouw = !opbouw; Graph.dagMode(opbouw ? "td" : null);
    e.target.textContent = opbouw ? "Opbouw uit" : "Opbouw aan";
  };
}
</script></body></html>
"""

nu = datetime.now()
gegevens = {
    "meta": {"omgeving": OMGEVING, "portal": PORTAL_URL, "datum": f"{nu:%d-%m-%Y}", "tijd": f"{nu:%H:%M}",
             "focus": FOCUS, "met_data": MET_DATA, "basiskaarten": BASISKAARTEN, "versie": "relaties 3"},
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
