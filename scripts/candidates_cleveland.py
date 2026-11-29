"""Cleveland CC0 landscape paintings ranked by citation count -> curation/candidates_cle.json"""
import json, requests
S = requests.Session()
out, skip = [], 0
while True:
    r = S.get("https://openaccess-api.clevelandart.org/api/artworks/", params=dict(type="Painting", cc0=1, has_image=1,
              limit=100, skip=skip), timeout=60).json()
    for d in r["data"]:
        p = d["images"].get("print") or {}
        if not p or not str(p.get("width")).isdigit() or not str(p.get("height")).isdigit() or int(p["width"]) < 2000: continue
        a = int(p["width"]) / int(p["height"])
        if not 1.25 <= a <= 2.3: continue
        c = (d.get("creators") or [{}])[0]
        out.append(dict(source="cleveland", id=d["id"], title=d["title"], artist=(c.get("description") or "").split(" (")[0],
                        date=d.get("creation_date"), begin=d.get("creation_date_earliest"), culture=", ".join(d.get("culture") or []),
                        aspect=round(a, 2), fame=len(d.get("citations") or []), highlight=d.get("is_highlight")))
    skip += 100
    if skip >= r["info"]["total"]: break
out.sort(key=lambda x: -x["fame"])
json.dump(out, open("curation/candidates_cle.json", "w"), ensure_ascii=False, indent=1)
print(r["info"]["total"], "->", len(out))
