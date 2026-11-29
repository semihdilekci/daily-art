"""Collect landscape, public-domain highlight paintings from Met + Cleveland -> curation/candidates.json"""
import json, time, requests
from concurrent.futures import ThreadPoolExecutor
S = requests.Session(); S.headers["User-Agent"] = "daily-art-builder/1.0"
MET = "https://collectionapi.metmuseum.org/public/collection/v1"
out = []

ids, off = [], 0
while True:
    r = S.get(f"{MET}.1/search", params=dict(isHighlight="true", hasImages="true", q="painting", limit=100, offset=off), timeout=30).json()
    ids += r.get("objectIDs") or []; off += 100
    if off >= r["total"]: break

def met(i):
    for _ in range(3):
        try:
            r = S.get(f"{MET}/objects/{i}", timeout=30)
            if r.ok: return r.json()
        except Exception: pass
        time.sleep(2)
    print("miss", i)
with ThreadPoolExecutor(3) as ex:
    for d in ex.map(met, ids):
        if not d or not d.get("isPublicDomain") or not d.get("primaryImage"): continue
        if "Painting" not in (d.get("classification") or ""): continue
        m = {x["elementName"]: x["elementMeasurements"] for x in d.get("measurements") or []}
        dims = next((v for v in m.values() if "Height" in v and "Width" in v), None)
        if not dims or dims["Width"] / dims["Height"] < 1.25: continue
        out.append(dict(source="met", id=d["objectID"], title=d["title"], artist=d.get("artistDisplayName"),
                        date=d.get("objectDate"), aspect=round(dims["Width"] / dims["Height"], 2)))

r = S.get("https://openaccess-api.clevelandart.org/api/artworks/", params=dict(type="Painting", cc0=1, has_image=1,
          highlight=1, limit=200), timeout=60).json()
for d in r["data"]:
    p = d["images"].get("print") or {}
    if not p or int(p["width"]) < 2000 or int(p["width"]) / int(p["height"]) < 1.25: continue
    out.append(dict(source="cleveland", id=d["id"], title=d["title"],
                    artist=((d.get("creators") or [{}])[0].get("description") or "").split(" (")[0],
                    date=d.get("creation_date"), aspect=round(int(p["width"]) / int(p["height"]), 2)))
json.dump(out, open("curation/candidates.json", "w"), ensure_ascii=False, indent=1)
print(len(ids), "met ids ->", len(out), "candidates")
