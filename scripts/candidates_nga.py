"""NGA open-access paintings that fit 16:9 (±~6%), ranked by Wikidata sitelinks.
Usage: candidates_nga.py <dir with objects.csv, published_images.csv> -> curation/candidates_nga.json"""
import csv, json, sys, requests
csv.field_size_limit(10**9)
d = sys.argv[1]
imgs = {}
for r in csv.DictReader(open(f"{d}/published_images.csv", encoding="utf-8")):
    if r["viewtype"] != "primary" or r["openaccess"] != "1" or not r["width"]: continue
    w, h = int(r["width"]), int(r["height"])
    if max(w, h) >= 1900 and 1.66 <= w / h <= 1.90: imgs[r["depictstmsobjectid"]] = (r["iiifurl"], w, h)
out = []
for r in csv.DictReader(open(f"{d}/objects.csv", encoding="utf-8")):
    if r["classification"] != "Painting" or r["objectid"] not in imgs: continue
    url, w, h = imgs[r["objectid"]]
    out.append(dict(source="nga", id=int(r["objectid"]), title=r["title"], artist=r["attribution"], date=r["displaydate"],
                    medium=r["medium"], iiif=url, px=[w, h], aspect=round(w / h, 2), wikidata=r["wikidataid"] or None, fame=0))
S = requests.Session(); S.headers["User-Agent"] = "daily-art-builder/1.0"
q = [o for o in out if o["wikidata"]]
for i in range(0, len(q), 50):
    ids = "|".join(o["wikidata"] for o in q[i:i + 50])
    e = S.get("https://www.wikidata.org/w/api.php", params=dict(action="wbgetentities", ids=ids, props="sitelinks", format="json"), timeout=60).json().get("entities", {})
    for o in q[i:i + 50]: o["fame"] = len(e.get(o["wikidata"], {}).get("sitelinks", {}))
out.sort(key=lambda o: -o["fame"])
json.dump(out, open("curation/candidates_nga.json", "w"), ensure_ascii=False, indent=1)
print(len(imgs), "fitting images ->", len(out), "paintings;", sum(o["fame"] > 0 for o in out), "with fame")
for o in out[:8]: print(o["fame"], o["artist"], "|", o["title"][:50], o["aspect"])
