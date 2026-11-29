"""Wide candidate pool from Met departments, ranked by Wikidata fame (sitelink count).
Output: curation/candidates2.json"""
import json, time, requests
from concurrent.futures import ThreadPoolExecutor
S = requests.Session(); S.headers["User-Agent"] = "daily-art-builder/1.0"
MET = "https://collectionapi.metmuseum.org/public/collection/v1"
QUERIES = [(11, "*"), (15, "painting"), (1, "painting"), (21, "painting"), (6, "screen")]

def get(url):
    for i in range(4):
        try:
            r = S.get(url, timeout=30)
            if r.ok: return r.json()
        except Exception: pass
        time.sleep(2 * (i + 1))

def search(dept, q):
    ids, off = [], 0
    while True:
        r = get(f"{MET}.1/search?departmentId={dept}&hasImages=true&q={q}&limit=100&offset={off}") or {"total": 0}
        ids += r.get("objectIDs") or []; off += 100
        if off >= r["total"]: return ids

def sitelinks(qid):
    d = get(f"https://www.wikidata.org/w/api.php?action=wbgetentities&ids={qid}&props=sitelinks&format=json")
    try: return len(d["entities"][qid]["sitelinks"])
    except Exception: return 0

def check(i):
    d = get(f"{MET}/objects/{i}")
    if not d or not d.get("isPublicDomain") or not d.get("primaryImage"): return None
    cls = (d.get("classification") or "") + " " + (d.get("objectName") or "")
    if "Painting" not in cls and "creen" not in cls: return None
    m = [x["elementMeasurements"] for x in d.get("measurements") or []]
    dims = next((v for v in m if "Height" in v and "Width" in v), None)
    if not dims or not (1.25 <= dims["Width"] / dims["Height"] <= 2.3): return None
    qid = (d.get("objectWikidata_URL") or "").rsplit("/", 1)[-1] or None
    return dict(source="met", id=i, title=d["title"], artist=d.get("artistDisplayName"), date=d.get("objectDate"),
                begin=d.get("objectBeginDate"), culture=d.get("culture") or d.get("artistNationality"),
                dept=d.get("department"), highlight=d.get("isHighlight"), aspect=round(dims["Width"] / dims["Height"], 2),
                wikidata=qid, fame=sitelinks(qid) if qid else 0)

ids = []
for dept, q in QUERIES:
    got = search(dept, q); print(dept, q, len(got), flush=True); ids += got
ids = list(dict.fromkeys(ids))
out = []
with ThreadPoolExecutor(4) as ex:
    for n, r in enumerate(ex.map(check, ids)):
        if r: out.append(r)
        if n % 500 == 0: print(n, len(out), flush=True)
out.sort(key=lambda x: -x["fame"])
json.dump(out, open("curation/candidates2.json", "w"), ensure_ascii=False, indent=1)
print("done", len(ids), "->", len(out))
