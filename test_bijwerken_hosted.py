# test_bijwerken_hosted - versie 27-12-2026, 00:35 - LET OP: SCHRIJFT, alleen op de testportal
# Plak dit in een nieuwe cel onderaan publiceren_hosted en draai alleen die cel (geen Restart, geen Run All).
# Probeert twee andere manieren om dezelfde laag bij te werken en stopt zodra er een lukt.
if not {"gis", "bestaand", "bronitem", "registreer", "IS_TEST"} <= set(globals()):
    raise RuntimeError("STOP: draai eerst stap 1 tot en met 4 van publiceren_hosted")
if not IS_TEST:
    raise RuntimeError("STOP: dit is een proef en mag alleen op de testportal")
if not bestaand or not bronitem:
    raise RuntimeError("STOP: er is nog geen laag om bij te werken")

kort = {"name": bestaand.url.rstrip("/").split("/")[-2], "hasStaticData": True,
        "maxRecordCount": 2000, "layerInfo": {"capabilities": "Query"}}
for manier, instelling in (("Enterprise", None), ("als eerste keer", kort)):
    try:
        nieuw = bronitem.publish(instelling, overwrite=True)
        print(manier, "GELUKT | zelfde ID:", nieuw.id == bestaand.id)
        registreer("hosted laag overschreven", nieuw.id)
        break
    except Exception as e:
        print(manier, "MISLUKT:", e)
else:
    registreer("MISLUKT hosted laag")

laag = gis.content.get(bestaand.id)                    # is de laag nog heel?
print("Laag:", laag.title, laag.id, laag.access)
for t in list(laag.layers or []) + list(laag.tables or []):
    try:
        print("  rijen", t.properties.name, t.query(where="1=1", return_count_only=True))
    except Exception as e:
        print("  niet te lezen:", e)
