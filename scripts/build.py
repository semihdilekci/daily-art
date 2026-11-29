"""Build artworks.json + 1920x1080 images from curation/selection.json.

Usage: .venv/bin/python scripts/build.py [--force]
Each selection entry: {"source": "cleveland"|"met", "id": <int>, "wikipedia": <en title|null>}
Already-built entries are skipped unless --force.
"""
import io, json, re, sys, unicodedata
from pathlib import Path
import requests
from PIL import Image, ImageFilter, ImageStat

ROOT = Path(__file__).resolve().parent.parent
W, H = 1920, 1080
MIN_SRC = 1900          # reject sources whose long edge is smaller than this
# Rule: no cropping. Only works whose shape fits 16:9 (1.78) within ±5%; launcher fits them uncropped.
MIN_ASPECT, MAX_ASPECT = 1.68, 1.88
UA = {"User-Agent": "daily-art-builder/1.0"}
S = requests.Session(); S.headers.update(UA)

def slugify(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]

def cleveland(i):
    d = S.get(f"https://openaccess-api.clevelandart.org/api/artworks/{i}", timeout=30).json()["data"]
    if d.get("share_license_status") != "CC0": raise ValueError("not CC0")
    c = (d.get("creators") or [{}])[0]
    img = d["images"].get("print") or d["images"]["web"]
    return dict(title=d["title"], artist=re.sub(r"\s*\(.*\)$", "", c.get("description") or "Unknown"),
                artist_life=f'{c.get("birth_year") or "?"}–{c.get("death_year") or "?"}',
                date=d.get("creation_date"), medium=d.get("technique"),
                culture=", ".join(d.get("culture") or []),
                museum="Cleveland Museum of Art", url=d.get("url"),
                story_en=" ".join(x for x in [d.get("description"), d.get("did_you_know")] if x),
                image_url=img["url"], license="CC0")

def met(i):
    d = S.get(f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{i}", timeout=30).json()
    if not d.get("isPublicDomain"): raise ValueError("not public domain")
    return dict(title=d["title"], artist=d.get("artistDisplayName") or "Unknown",
                artist_life=f'{d.get("artistBeginDate") or "?"}–{d.get("artistEndDate") or "?"}',
                date=d.get("objectDate"), medium=d.get("medium"), culture=d.get("culture") or d.get("artistNationality"),
                museum="The Metropolitan Museum of Art", url=d.get("objectURL"),
                story_en="", image_url=d["primaryImage"], license="CC0",
                _wikidata=(d.get("objectWikidata_URL") or "").rsplit("/", 1)[-1] or None)

_POOLS = {}
def pooled(source, i):
    """Sources without a live metadata API: metadata comes from curation/candidates_<source>.json"""
    if source not in _POOLS:
        _POOLS[source] = {str(x["id"]): x for x in json.loads((ROOT / f"curation/candidates_{source}.json").read_text())}
    x = _POOLS[source][str(i)]
    museum = {"nga": "National Gallery of Art, Washington", "smk": "Statens Museum for Kunst, Kopenhag",
              "rijks": "Rijksmuseum, Amsterdam"}[source]
    url = {"nga": lambda: x["iiif"] + "/full/max/0/default.jpg", "smk": lambda: x["image"],
           "rijks": lambda: x["image"]}[source]()
    return dict(title=x["title"], artist=x.get("artist") or "Unknown", artist_life="", date=x.get("date"),
                medium=x.get("medium"), culture="", museum=museum, url=None, story_en="",
                image_url=url, license="CC0", _wikidata=x.get("wikidata"))

def wikidata_from_title(title):
    r = S.get("https://en.wikipedia.org/w/api.php", params=dict(action="query", prop="pageprops",
              titles=title, format="json", redirects=1), timeout=30).json()
    for p in r["query"]["pages"].values():
        return p.get("pageprops", {}).get("wikibase_item")

def wikidata_info(qid):
    e = S.get(f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json", timeout=30).json()["entities"][qid]
    ids = lambda ent, p: [c["mainsnak"]["datavalue"]["value"]["id"] for c in ent["claims"].get(p, []) if "datavalue" in c["mainsnak"]]
    movs = ids(e, "P135")
    if not movs:  # fall back to the artist's movement
        for cr in ids(e, "P170")[:1]:
            movs = ids(S.get(f"https://www.wikidata.org/wiki/Special:EntityData/{cr}.json", timeout=30).json()["entities"][cr], "P135")[:2]
    names = []
    for m in movs:
        me = S.get(f"https://www.wikidata.org/wiki/Special:EntityData/{m}.json", timeout=30).json()["entities"][m]
        names.append({"en": me["labels"].get("en", {}).get("value"), "tr": me["labels"].get("tr", {}).get("value")})
    links = e.get("sitelinks", {})
    return names, links.get("enwiki", {}).get("title"), links.get("trwiki", {}).get("title")

def wiki_summary(lang, title):
    if not title: return None
    r = S.get(f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{requests.utils.quote(title)}", timeout=30)
    return r.json().get("extract") if r.ok else None

def render(url, out):
    raw = Image.open(io.BytesIO(S.get(url, timeout=120).content)).convert("RGB")
    if max(raw.size) < MIN_SRC: raise ValueError(f"source too small {raw.size}")
    if not MIN_ASPECT <= raw.width / raw.height <= MAX_ASPECT: raise ValueError(f"not 16:9 {raw.size}")
    # fit-scale: whole artwork inside 1920x1080, never cropped
    scale = min(W / raw.width, H / raw.height)
    art = raw.resize((round(raw.width * scale), round(raw.height * scale)), Image.LANCZOS)
    art.save(out, "JPEG", quality=94, subsampling=0, optimize=True, progressive=True)
    return raw.size

def main():
    force = "--force" in sys.argv
    sel = json.loads((ROOT / "curation/selection.json").read_text())
    out_path = ROOT / "artworks.json"
    existing = {(a["source"], a["source_id"]): a for a in json.loads(out_path.read_text())["artworks"]} if out_path.exists() else {}
    result = []
    for e in sel:
        key = (e["source"], e["id"])
        if key in existing and not force:
            result.append(existing[key]); continue
        try:
            a = cleveland(e["id"]) if e["source"] == "cleveland" else met(e["id"]) if e["source"] == "met" else pooled(e["source"], e["id"])
            met_qid = a.pop("_wikidata", None)
            qid = (wikidata_from_title(e["wikipedia"]) if e.get("wikipedia") else None) or met_qid
            movements, en_t, tr_t = wikidata_info(qid) if qid else ([], e.get("wikipedia"), None)
            a["movement"] = movements
            a["wikidata"] = qid
            a["wiki_en"] = wiki_summary("en", en_t)
            a["wiki_tr"] = wiki_summary("tr", tr_t)
            a["tr"] = existing.get(key, {}).get("tr") or {}  # curated Turkish text, kept across builds
            slug = slugify(f'{a["artist"]}-{a["title"]}')
            src = render(a.pop("image_url"), ROOT / "images" / f"{slug}.jpg")
            a.update(source=e["source"], source_id=e["id"], slug=slug, image=f"images/{slug}.jpg", source_px=list(src))
            result.append(a)
            print("ok  ", slug, src)
        except Exception as ex:
            print("FAIL", key, ex)
    tr_file = ROOT / "curation/tr.json"
    trs = json.loads(tr_file.read_text()) if tr_file.exists() else {}
    longs = {}
    for f in sorted((ROOT / "curation/long").glob("*.json")):
        longs.update(json.loads(f.read_text()))
    # curation/new/*.json: {key: {title, year, movement, story, long}}
    for f in sorted((ROOT / "curation/new").glob("*.json")):
        for k, v in json.loads(f.read_text()).items():
            trs.setdefault(k, v); longs.setdefault(k, v.get("long", ""))
    for a in result:
        t = trs.get(f"{a['source']}:{a['source_id']}", {})
        mv = (a["movement"] or [{}])[0]
        a["tv"] = {"title": t.get("title") or a["title"], "artist": "" if a["artist"] in ("Unknown", "") else a["artist"],
                   "year": t.get("year") or a["date"] or "",
                   "movement": t.get("movement") or mv.get("tr") or mv.get("en") or "",
                   "story": t.get("story") or a.get("wiki_tr") or "",
                   "long": longs.get(f"{a['source']}:{a['source_id']}", "")}
        a.pop("tr", None)
    out_path.write_text(json.dumps({"version": 1, "width": W, "height": H, "artworks": result}, ensure_ascii=False, indent=2))
    print(f"{len(result)}/{len(sel)} built")

if __name__ == "__main__":
    main()
