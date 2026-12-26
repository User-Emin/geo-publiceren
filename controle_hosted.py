# controle_hosted - versie 27-12-2026, 00:30 - LEEST ALLEEN, verandert niets
# Plak dit in een nieuwe cel onderaan publiceren_hosted en draai alleen die cel.
from arcgis.gis import GIS

def lees(naam, f):
    try:
        print(" ", naam, f())
    except Exception as e:
        print(" ", naam, "FOUT:", e)

def status(i):
    map_ = f"/{i.ownerFolder}" if i.ownerFolder else ""
    return gis._con.post(f"content/users/{i.owner}{map_}/items/{i.id}/status", {"f": "json"})

if "gis" not in globals():                             # los gebruikt, dus niet in publiceren_hosted
    gis = GIS("pro")
ik = gis.users.me.username
print("Portal:", gis.url, "| account:", ik)

lagen = [i for i in gis.content.search(f'owner:"{ik}" AND type:"Feature Service"', max_items=500)
         if i.title.endswith("_hosted")]
print(len(lagen), "eigen laag/lagen met _hosted in de titel")
for laag in lagen:
    print(f"\n{laag.title} | {laag.id} | {laag.access}")
    lees("status laag   :", lambda: status(laag))
    for bron in laag.related_items("Service2Data", "forward"):
        lees(f"status bestand: {bron.name}", lambda: status(bron))
    for t in list(laag.layers or []) + list(laag.tables or []):
        lees(f"rijen {t.properties.name}:", lambda: t.query(where="1=1", return_count_only=True))
        lees("rechten       :", lambda: t.properties.capabilities)
