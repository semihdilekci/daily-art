"""SMK (Statens Museum for Kunst) public-domain paintings fitting 16:9 -> curation/candidates_smk.json"""
import json, requests
S = requests.Session(); out = []; off = 0
while True:
    d = S.get("https://api.smk.dk/api/v1/art/search/", params=dict(keys="painting", filters="[has_image:true],[public_domain:true]",
              offset=off, rows=1000, lang="en"), timeout=120).json()
    items = d.get("items") or []
    for i in items:
        names = " ".join(n.get("name", "") for n in i.get("object_names") or []).lower()
        if "paint" not in names and "maleri" not in names: continue
        w, h = i.get("image_width") or 0, i.get("image_height") or 0
        if not h or max(w, h) < 1900 or not 1.66 <= w / h <= 1.90: continue
        p = (i.get("production") or [{}])[0]
        t = next((x["title"] for x in i.get("titles") or [] if x.get("language") == "en"), (i.get("titles") or [{}])[0].get("title"))
        out.append(dict(source="smk", id=i["object_number"], title=t, artist=p.get("creator"),
                        date=((i.get("production_date") or [{}])[0]).get("period"), image=i.get("image_native"),
                        px=[w, h], aspect=round(w / h, 2), on_display=bool(i.get("on_display")), fame=1 if i.get("on_display") else 0))
    off += len(items)
    if not items or off >= d.get("found", 0): break
out.sort(key=lambda o: -o["fame"])
json.dump(out, open("curation/candidates_smk.json", "w"), ensure_ascii=False, indent=1)
print(off, "scanned ->", len(out), "fitting;", sum(o["on_display"] for o in out), "on display")
for o in out[:8]: print(o["artist"], "|", o["title"], o["aspect"], o["px"])
