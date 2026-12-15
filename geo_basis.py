"""
geo_basis.py - algemene bouwstenen voor ArcGIS Pro-notebooks.

Bevat geen organisatie-specifieke namen: alle waarden (portal, account,
server, mappen) komen uit een instellingenbestand dat lokaal blijft.

Getest tegen: ArcGIS Pro 3.3, ArcGIS API for Python 2.3, Python 3.11.
Alles in dit bestand leest, behalve backup_bestand() en registreer(),
die alleen lokale bestanden in de projectmap schrijven.
"""

import csv
import json
import shutil
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

VERPLICHTE_SLEUTELS = (
    "omgeving", "portal_host", "account",
    "naam", "kaart", "server", "servermap", "portalmap",
)


# ---------------------------------------------------------------------------
# Instellingen
# ---------------------------------------------------------------------------

def laad_instellingen(pad):
    """Leest een JSON-instellingenbestand en controleert de verplichte sleutels."""
    pad = Path(pad)
    if not pad.is_file():
        raise FileNotFoundError(f"STOP: instellingenbestand ontbreekt: {pad}")
    with pad.open(encoding="utf-8") as f:
        inst = json.load(f)
    ontbrekend = [k for k in VERPLICHTE_SLEUTELS if not inst.get(k)]
    if ontbrekend:
        raise ValueError(f"STOP: ontbrekende instellingen: {', '.join(ontbrekend)}")
    inst.setdefault("tabellen", {})
    inst.setdefault("samenvatting", "")
    inst.setdefault("tags", "")
    inst.setdefault("item_id", "")
    print(f"Instellingen geladen: {pad.name} | omgeving {inst['omgeving']} | {inst['naam']}")
    return inst


def projectmap():
    """Map van het huidige ArcGIS Pro-project (de werkmap van een notebook is dat niet)."""
    import arcpy
    return Path(arcpy.mp.ArcGISProject("CURRENT").homeFolder)


def werkmap(submap="publiceren"):
    """Submap in de projectmap; wordt aangemaakt als hij nog niet bestaat."""
    map_ = projectmap() / submap
    map_.mkdir(parents=True, exist_ok=True)
    return map_


# ---------------------------------------------------------------------------
# Verbinding
# ---------------------------------------------------------------------------

def verbind(portal_host, account=None):
    """
    Verbindt met de portal waar ArcGIS Pro op is aangemeld en controleert
    host, aanmelding en (optioneel) account. Stopt bij elke afwijking.
    """
    from arcgis.gis import GIS
    gis = GIS("home")
    host = (urlparse(str(gis.url)).hostname or "").lower()
    if host != portal_host.lower():
        raise RuntimeError(f"STOP: verbonden met {host}, verwacht {portal_host}")
    me = gis.users.me
    if me is None:
        raise RuntimeError("STOP: anonieme verbinding - eerst aanmelden in ArcGIS Pro")
    if account and me.username != account:
        raise RuntimeError(f"STOP: aangemeld als {me.username}, verwacht {account}")
    print(f"Verbonden: {host} | {me.username} | {me.role}")
    return gis


def toon_rechten(gis, filter_tekst="publish"):
    """Print rol en rechten die het filter bevatten (alleen lezen)."""
    me = gis.users.me
    rechten = [p for p in (me.privileges or []) if filter_tekst in p]
    print(f"Rol: {me.role}")
    for r in rechten:
        print(f"  {r}")
    return rechten


# ---------------------------------------------------------------------------
# Items zoeken
# ---------------------------------------------------------------------------

def zoek_op_titel(gis, titel, eigenaar=None):
    """Items met exact deze titel (alle itemtypes); zoekresultaat wordt nagefilterd."""
    query = f'title:"{titel}"'
    if eigenaar:
        query += f" AND owner:{eigenaar}"
    gevonden = gis.content.search(query=query, max_items=1000)
    return [i for i in gevonden
            if i.title == titel and (eigenaar is None or i.owner == eigenaar)]


def haal_item(gis, item_id, eigenaar=None):
    """Item op ID; stopt als het niet bestaat of een andere eigenaar heeft."""
    item = gis.content.get(item_id)
    if item is None:
        raise RuntimeError(f"STOP: item {item_id} bestaat niet")
    if eigenaar and item.owner != eigenaar:
        raise RuntimeError(f"STOP: eigenaar is {item.owner}, verwacht {eigenaar}")
    return item


def portalmap_naam(gis, item):
    """Naam van de portalmap waarin het item staat ('Hoofdmap' als geen map)."""
    map_id = getattr(item, "ownerFolder", None)
    if not map_id:
        return "Hoofdmap"
    for f in gis.users.me.folders:
        if _veld(f, "id") == map_id:
            return _veld(f, "title")
    return "Onbekend"


def mapnamen(gis):
    """Namen van de eigen portalmappen."""
    return [_veld(f, "title") for f in gis.users.me.folders]


def _veld(obj, naam):
    """Werkt voor zowel dict (oudere API) als object (nieuwere API)."""
    if isinstance(obj, dict):
        return obj.get(naam)
    return getattr(obj, naam, None)


# ---------------------------------------------------------------------------
# Lokale bestanden
# ---------------------------------------------------------------------------

def tijdstempel():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def backup_bestand(pad, archiefmap=None):
    """Kopieert een bestand met tijdstempel in de naam; geeft het nieuwe pad terug."""
    pad = Path(pad)
    if not pad.is_file():
        return None
    archiefmap = Path(archiefmap) if archiefmap else pad.parent / "archief"
    archiefmap.mkdir(parents=True, exist_ok=True)
    doel = archiefmap / f"{pad.stem}_backup_{tijdstempel()}{pad.suffix}"
    shutil.copy2(pad, doel)
    print(f"Backup: {doel.name}")
    return doel


def tel_lokaal(pad):
    """Aantal rijen of features in een lokale tabel of featureclass."""
    import arcpy
    return int(arcpy.management.GetCount(str(pad))[0])


REGISTRATIE_KOLOMMEN = ["Datum", "Tijd", "Omgeving", "Account", "Actie",
                        "Titel", "ItemID", "Opmerking"]


def registreer(csv_pad, omgeving, account, actie, titel, item_id="", opmerking=""):
    """Voegt één regel toe aan een registratie-CSV (puntkomma, opent in Excel)."""
    csv_pad = Path(csv_pad)
    nieuw = not csv_pad.is_file() or csv_pad.stat().st_size == 0
    nu = datetime.now()
    with csv_pad.open("a", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        if nieuw:
            w.writerow(REGISTRATIE_KOLOMMEN)
        w.writerow([nu.strftime("%d-%m-%Y"), nu.strftime("%H:%M"), omgeving,
                    account, actie, titel, item_id, opmerking])
    print(f"Geregistreerd in {csv_pad.name}: {actie} {titel}")
