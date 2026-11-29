"""Rijksmuseum paintings (Linked Art API) whose image fits 16:9 -> curation/candidates_rijks.json"""
import json, time, requests
from concurrent.futures import ThreadPoolExecutor
S = requests.Session(); S.headers["Accept"] = "application/ld+json"

def get(url):
    for i in range(4):
        try:
            r = S.get(url, timeout=60)
            if r.ok: return r.json()
        except Exception: pass
        time.sleep(2 * (i + 1))

ids, url = [], "https://data.rijksmuseum.nl/search/collection?type=painting&imageAvailable=true"
while url:
    d = get(url) or {}
    ids += [x["id"] for x in d.get("orderedItems", [])]
    url = (d.get("next") or {}).get("id")
print("ids", len(ids), flush=True)

def label(c): return [n["@value"] for t in c.get("classified_as", []) for n in t.get("notation", []) if n.get("@language") == "en"]

def check(oid):
    try: return _check(oid)
    except Exception: return None

def _check(oid):
    d = get(oid)
    if not d: return None
    hs = [x["value"] for x in d.get("dimension", []) if "height" in label(x)]
    ws = [x["value"] for x in d.get("dimension", []) if "width" in label(x)]
    def num(v):
        try: return float(str(v).replace(",", "."))
        except ValueError: return 0
    if not any(num(h) and 1.55 <= num(w) / num(h) <= 2.05 for h, w in zip(hs, ws)): return None
    try:
        vi = get(d["shows"][0]["id"]); do = get(vi["digitally_shown_by"][0]["id"])
        img = do["access_point"][0]["id"]
        info = get(img.split("/full/")[0] + "/info.json")
        w, h = info["width"], info["height"]
    except Exception: return None
    if max(w, h) < 1900 or not 1.66 <= w / h <= 1.90: return None
    names = [n["content"] for n in d.get("identified_by", []) if n.get("type") == "Name"]
    who, date = "", ""
    try:
        prod = d.get("produced_by") or {}
        for p in prod.get("part", [prod]):
            for c in p.get("carried_out_by", []):
                who = who or c.get("_label", "")
        ts = prod.get("timespan")
        ts = ts[0] if isinstance(ts, list) else (ts or {})
        date = (ts.get("identified_by") or [{}])[0].get("content", "")
    except Exception: pass
    return dict(source="rijks", id=oid.rsplit("/", 1)[-1], title=names[0] if names else "", artist=who, date=date,
                image=img, px=[w, h], aspect=round(w / h, 2), fame=0)

out = []
with ThreadPoolExecutor(6) as ex:
    for n, r in enumerate(ex.map(check, ids)):
        if r: out.append(r)
        if n % 500 == 0: print(n, len(out), flush=True)
json.dump(out, open("curation/candidates_rijks.json", "w"), ensure_ascii=False, indent=1)
print("done", len(out))
