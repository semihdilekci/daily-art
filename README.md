# daily-art

Android TV'de her gün bir sanat eseri göstermek için içerik deposu. Yalnızca kamu malı (CC0 / public domain) eserler.

## Yapı
- `curation/selection.json` — elle seçilen eser listesi (`source`, `id`, `wikipedia` başlığı). Sıra = gösterim sırası.
- `scripts/build.py` — müze API'lerinden (Cleveland, Met) künyeyi, Wikidata'dan akımı, Wikipedia'dan özeti çeker; görseli 1920×1080'e (Lanczos, JPEG q94, kırpmasız, koyu passe-partout) hazırlar.
- `artworks.json` — TV'nin okuduğu manifest.
- `images/` — hazır 1920×1080 görseller.

## TV'nin kullanımı
`https://raw.githubusercontent.com/semihdilekci/daily-art/main/artworks.json`
Günün eseri: `artworks[(gün_sayısı_epoch'tan) % artworks.length]`, görsel: aynı tabandan `image` yolu.

## Yeni eser ekleme
```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/build.py          # yalnızca yenileri işler
.venv/bin/python scripts/build.py --force  # hepsini yeniden üretir
```
`story_tr` (TV'de gösterilen Türkçe hikaye) küratörlük adımında doldurulur; build bunu korur.
