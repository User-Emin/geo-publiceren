"""
geo_publiceren.py - een kaart uit ArcGIS Pro publiceren als map image-service
op een federated ArcGIS Server, en veilig overschrijven of terugzetten.

Werkwijze (zie publiceren_sjabloon.ipynb):
    advies()      -> leest: bestaat de titel al, nieuw of overschrijven?
    publiceer()   -> maakt altijd eerst een pakket (.sd); uploadt alleen bij uitvoeren=True
    nacontrole()  -> leest: item, url, toegang, aantallen online tegen lokaal
    terugzetten() -> uploadt een eerder gearchiveerd pakket; alleen bij uitvoeren=True

Elk pakket wordt met tijdstempel bewaard in publiceren/archief, zodat je kunt
terugzetten. Er wordt nooit iets verwijderd.

Getest tegen: ArcGIS Pro 3.3, ArcGIS API for Python 2.3, Python 3.11.
"""

import os
import time
from pathlib import Path

import geo_basis as gb

TYPE_VERVANGING = "esriServiceDefinitionType_Replacement"
TYPE_NIEUW = "esriServiceDefinitionType_New"


# ---------------------------------------------------------------------------
# Hulpfuncties
# ---------------------------------------------------------------------------

def _mapimagelayer(url, gis):
    try:                                   # API 2.3
        from arcgis.mapping import MapImageLayer
    except ImportError:                    # API 2.4 en later
        from arcgis.layers import MapImageLayer
    return MapImageLayer(url, gis=gis)


def _archiefmap():
    map_ = gb.werkmap("publiceren") / "archief"
    map_.mkdir(parents=True, exist_ok=True)
    return map_


def _registratie_csv():
    return gb.werkmap("publiceren") / "registratie.csv"


def lees_pakkettype(sddraft):
    """'vervanging', 'nieuw' of 'onbekend', gelezen uit het .sddraft-bestand."""
    sddraft = Path(sddraft)
    if not sddraft.is_file():
        return "onbekend"
    tekst = sddraft.read_text(encoding="utf-8", errors="ignore")
    if TYPE_VERVANGING in tekst:
        return "vervanging"
    if TYPE_NIEUW in tekst:
        return "nieuw"
    return "onbekend"


def _lokaal_pad(waarde, naam):
    """Volledig pad, of alleen een naam in de standaard-geodatabase van het project."""
    import arcpy
    waarde = waarde or naam
    if os.path.isabs(waarde) or "\\" in waarde or "/" in waarde:
        return waarde
    gdb = arcpy.mp.ArcGISProject("CURRENT").defaultGeodatabase
    return os.path.join(gdb, waarde)


# ---------------------------------------------------------------------------
# Advies (leest alleen)
# ---------------------------------------------------------------------------

def advies(gis, inst):
    """Bepaalt of het om een nieuwe publicatie of een overschrijving gaat."""
    naam, account = inst["naam"], inst["account"]
    eigen = gb.zoek_op_titel(gis, naam, account)
    alle = gb.zoek_op_titel(gis, naam)
    anderen = [i for i in alle if i.owner != account]

    print(f"Titel: {naam}")
    if anderen:
        print("LET OP: dezelfde titel bestaat bij een andere eigenaar:")
        for i in anderen:
            print(f"  {i.id} | {i.type} | {i.owner}")
    if not eigen:
        modus = "nieuw" if not anderen else "stop"
        print("Advies: NIEUW publiceren." if modus == "nieuw"
              else "Advies: STOP - kies een andere naam of overleg met de eigenaar.")
        return {"modus": modus, "item_id": None}

    if len(eigen) > 1:
        print("Advies: STOP - meerdere eigen items met deze titel:")
        for i in eigen:
            print(f"  {i.id} | {i.type}")
        return {"modus": "stop", "item_id": None}

    item = eigen[0]
    print(f"Bestaat al: {item.id} | {item.type} | {item.url}")
    if inst.get("item_id") and inst["item_id"] != item.id:
        print("LET OP: item_id in de instellingen wijkt af - controleer welke bedoeld is.")
    print("Advies: OVERSCHRIJVEN (zet item_id in de instellingen als dat nog niet zo is).")
    return {"modus": "overschrijven", "item_id": item.id}


# ---------------------------------------------------------------------------
# Pakket maken (lokaal)
# ---------------------------------------------------------------------------

def maak_pakket(inst, overschrijven):
    """Maakt .sddraft en .sd in publiceren/archief. Publiceert niets."""
    import arcpy
    aprx = arcpy.mp.ArcGISProject("CURRENT")
    kaarten = [m for m in aprx.listMaps() if m.name == inst["kaart"]]
    if len(kaarten) != 1:
        raise RuntimeError(f"STOP: verwacht precies één kaart '{inst['kaart']}', "
                           f"gevonden: {len(kaarten)}")
    m = kaarten[0]
    lagen = [l.name for l in m.listLayers() if not l.isBasemapLayer]
    tabellen = [t.name for t in m.listTables()]
    print(f"Kaart '{m.name}': {len(lagen)} lagen, {len(tabellen)} tabellen")
    if not lagen and not tabellen:
        raise RuntimeError("STOP: de kaart bevat geen lagen of tabellen om te publiceren")

    draft = m.getWebLayerSharingDraft("FEDERATED_SERVER", "MAP_IMAGE", inst["naam"])
    draft.federatedServerUrl = inst["server"]
    draft.copyDataToServer = False          # geregistreerde data verwijzen, de rest kopiëren
    draft.overwriteExistingService = bool(overschrijven)
    draft.checkUniqueIDAssignment = True    # stabiele laagnummers
    draft.serverFolder = inst["servermap"]
    draft.portalFolder = inst["portalmap"]
    if inst.get("samenvatting"):
        draft.summary = inst["samenvatting"]
    if inst.get("tags"):
        draft.tags = inst["tags"]

    archief = _archiefmap()
    basis = f"{inst['naam']}_{gb.tijdstempel()}"
    stam, volgnr = basis, 2
    while (archief / f"{stam}.sd").exists() or (archief / f"{stam}.sddraft").exists():
        stam, volgnr = f"{basis}_{volgnr}", volgnr + 1   # nooit een bestaand pakket overschrijven
    sddraft = archief / f"{stam}.sddraft"
    sd = archief / f"{stam}.sd"
    draft.exportToSDDraft(str(sddraft))
    arcpy.server.StageService(str(sddraft), str(sd))
    print(f"Pakket gemaakt: {sd.name} ({sd.stat().st_size:,} bytes) "
          f"| type: {lees_pakkettype(sddraft)}")
    return sd


# ---------------------------------------------------------------------------
# Publiceren en overschrijven
# ---------------------------------------------------------------------------

def _wacht_op_item(gis, naam, account, pogingen=5, pauze=3):
    for _ in range(pogingen):
        items = gb.zoek_op_titel(gis, naam, account)
        if items:
            return items[0]
        time.sleep(pauze)
    return None


def verplaats_naar_portalmap(gis, item, mapnaam):
    """Zet het item in de portalmap; maakt die map aan als hij niet bestaat."""
    if not mapnaam or gb.portalmap_naam(gis, item) == mapnaam:
        return
    try:
        if mapnaam not in gb.mapnamen(gis):
            if hasattr(gis.content, "folders"):      # API 2.3 en later
                gis.content.folders.create(mapnaam)
            else:
                gis.content.create_folder(mapnaam)
            print(f"Portalmap aangemaakt: {mapnaam}")
        item.move(mapnaam)
        print(f"Item verplaatst naar portalmap: {mapnaam}")
    except Exception as fout:
        print(f"LET OP: verplaatsen naar '{mapnaam}' niet gelukt ({fout}). "
              "Het item staat in de hoofdmap; verplaats het eventueel in de portal.")


def publiceer(gis, inst, modus, uitvoeren=False):
    """
    modus 'nieuw': stopt als de titel al bestaat (bij welke eigenaar dan ook).
    modus 'overschrijven': vereist item_id in de instellingen; item-ID blijft gelijk.
    Maakt altijd een pakket; uploadt alleen als uitvoeren=True.
    """
    import arcpy
    if modus not in ("nieuw", "overschrijven"):
        raise ValueError("STOP: modus moet 'nieuw' of 'overschrijven' zijn")
    naam, account = inst["naam"], inst["account"]

    if modus == "nieuw":
        bestaand = gb.zoek_op_titel(gis, naam)
        if bestaand:
            for i in bestaand:
                print(f"  bestaat al: {i.id} | {i.owner}")
            raise RuntimeError("STOP: titel bestaat al - gebruik modus 'overschrijven' "
                               "of een andere naam")
        item_oud = None
    else:
        if not inst.get("item_id"):
            raise RuntimeError("STOP: item_id ontbreekt in de instellingen")
        item_oud = gb.haal_item(gis, inst["item_id"], account)
        if item_oud.title != naam:
            raise RuntimeError(f"STOP: item heet '{item_oud.title}', instellingen zeggen '{naam}'")

    print(f"\nPLAN ({modus}): {naam} -> {inst['server']} | servermap {inst['servermap']} "
          f"| portalmap {inst['portalmap']} | privé")
    sd = maak_pakket(inst, overschrijven=(modus == "overschrijven"))

    if not uitvoeren:
        print("PROEF: pakket gemaakt, niets geüpload.")
        return {"uitgevoerd": False, "sd": sd}

    print("Uploaden...")
    try:
        arcpy.server.UploadServiceDefinition(str(sd), inst["server"])
    except arcpy.ExecuteError:
        print(arcpy.GetMessages(2))
        raise

    if modus == "overschrijven":
        item = gb.haal_item(gis, item_oud.id, account)
        print(f"Zelfde item-ID: {item.id == item_oud.id}")
    else:
        item = _wacht_op_item(gis, naam, account)
        if item is None:
            print("WAARSCHUWING: item nog niet gevonden (zoekindex loopt soms achter). "
                  "Zoek het later op met advies().")
            gb.registreer(_registratie_csv(), inst["omgeving"], account,
                          "nieuw gepubliceerd", naam, "", f"pakket {sd.name}")
            return {"uitgevoerd": True, "sd": sd, "item": None}
        print(f"Nieuw item-ID: {item.id}  <- zet dit als item_id in de instellingen")

    verplaats_naar_portalmap(gis, item, inst["portalmap"])
    print(f"URL: {item.url}\nToegang: {item.access}")
    actie = "overschreven" if modus == "overschrijven" else "nieuw gepubliceerd"
    gb.registreer(_registratie_csv(), inst["omgeving"], account, actie, naam,
                  item.id, f"pakket {sd.name}")
    return {"uitgevoerd": True, "sd": sd, "item": item}


# ---------------------------------------------------------------------------
# Nacontrole (leest alleen)
# ---------------------------------------------------------------------------

def nacontrole(gis, inst):
    """Controleert item, toegang en aantallen per laag/tabel tegen de lokale bron."""
    item = gb.haal_item(gis, inst["item_id"])
    print(f"Item: {item.title} ({item.id}) | {item.type} | eigenaar {item.owner}")
    print(f"Portalmap: {gb.portalmap_naam(gis, item)}")
    print(f"URL: {item.url}\nToegang: {item.access}")

    mil = _mapimagelayer(item.url, gis)
    onderdelen = list(mil.layers or []) + list(mil.tables or [])
    print(f"\nLagen/tabellen in de service: {len(onderdelen)}")

    bronnen = inst.get("tabellen") or {}
    alles_gelijk = True
    resultaten = []
    for o in onderdelen:
        naam = o.properties.name
        try:
            online = o.query(where="1=1", return_count_only=True)
        except Exception as fout:
            print(f"  {naam}: telling niet mogelijk ({fout})")
            resultaten.append((naam, None, None, "niet te tellen"))
            continue
        if naam in bronnen:
            lokaal = gb.tel_lokaal(_lokaal_pad(bronnen[naam], naam))
            status = "GELIJK" if online == lokaal else "VERSCHIL"
            alles_gelijk &= status == "GELIJK"
        else:
            lokaal, status = None, "geen lokale bron opgegeven"
        print(f"  {naam}: online={online}, lokaal={lokaal}, {status}")
        resultaten.append((naam, online, lokaal, status))

    print("\nNACONTROLE:", "OK" if alles_gelijk else "AFWIJKING - controleer")
    return resultaten


# ---------------------------------------------------------------------------
# Terugzetten
# ---------------------------------------------------------------------------

def toon_archief(inst):
    """Lijst van bewaarde pakketten voor deze naam, nieuwste eerst."""
    pakketten = sorted(_archiefmap().glob(f"{inst['naam']}_*.sd"), reverse=True)
    for sd in pakketten:
        print(f"  {sd.name} | {lees_pakkettype(sd.with_suffix('.sddraft'))}")
    return pakketten


def terugzetten(gis, inst, sd_pad, uitvoeren=False):
    """
    Zet de service terug naar een eerder pakket uit het archief.
    Alleen pakketten van het type 'vervanging' kunnen een bestaande service vervangen.
    """
    import arcpy
    sd_pad = Path(sd_pad)
    if not sd_pad.is_file():
        raise FileNotFoundError(f"STOP: pakket bestaat niet: {sd_pad}")
    soort = lees_pakkettype(sd_pad.with_suffix(".sddraft"))
    if soort != "vervanging":
        raise RuntimeError(f"STOP: pakket is van type '{soort}' en kan de bestaande "
                           "service niet vervangen. Kies een pakket van type 'vervanging'.")
    item_oud = gb.haal_item(gis, inst["item_id"], inst["account"])

    print(f"PLAN terugzetten: {item_oud.title} ({item_oud.id}) <- {sd_pad.name}")
    if not uitvoeren:
        print("PROEF: niets geüpload.")
        return {"uitgevoerd": False}

    try:
        arcpy.server.UploadServiceDefinition(str(sd_pad), inst["server"])
    except arcpy.ExecuteError:
        print(arcpy.GetMessages(2))
        raise
    item = gb.haal_item(gis, item_oud.id)
    print(f"Teruggezet. Zelfde item-ID: {item.id == item_oud.id}")
    gb.registreer(_registratie_csv(), inst["omgeving"], inst["account"],
                  "teruggezet", item.title, item.id, f"pakket {sd_pad.name}")
    return {"uitgevoerd": True, "item": item}
