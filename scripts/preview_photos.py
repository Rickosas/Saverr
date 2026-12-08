"""Kleine productfoto's voor het voorbeeld in Claude (dat mag geen foto's van andere websites laden).

Leest data/drops.json en data/products.json, haalt de foto's op die de app daar zou tonen,
verkleint ze en zet ze in pimg/ met pimg/map.json (foto-adres zoals de app het maakt → bestandsnaam).
"""
import hashlib, io, json, os, re
import requests
from PIL import Image

UA = {'user-agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'}


def img_src(sid, v, link):
    """Zelfde regels als imgSrc() in app.js."""
    v = '' if v is None else str(v)
    if sid == 'poiesz' and (v == 'P' or v.isdigit()):
        pid = v if v.isdigit() else str(link or '').split('/')[-1]
        return f'https://images.poiesz-supermarkten.nl/artikelen/{pid}.png?width=200'
    if not v or v == 'P': return ''
    if v.startswith('~'): return v[1:] + '#voorbeeldfoto'
    if v.startswith('AHI_'): return f'https://static.ah.nl/dam/product/{v}?revLabel=1&rendition=200x200_JPG&fileType=binary'
    if re.search(r'web-fileserver\.(dirk|dekamarkt)\.nl', v): return v.split('?')[0] + '?width=200'
    return v


d = json.load(open('data/drops.json', encoding='utf-8'))
p = json.load(open('data/products.json', encoding='utf-8'))
urls = []
for r in d['rows']:
    u = img_src(d['stores'][r[0]], r[7] if len(r) > 7 else '', r[4])
    if u: urls.append(u)
for x in p['products']:
    for sid, v in x['st'].items():
        u = img_src(sid, v[6] if len(v) > 6 else '', v[3])
        if u: urls.append(u)
# ook alle actuele aanbiedingen uit het hele assortiment
import gzip
c = json.load(gzip.open('data/catalog.json.gz', 'rt', encoding='utf-8'))
for r in c['rows']:
    if len(r) > 6 and r[6]:
        u = img_src(c['stores'][r[0]], r[7] if len(r) > 7 else '', r[4])
        if u: urls.append(u)
urls = list(dict.fromkeys(urls))
os.makedirs('pimg', exist_ok=True)
mp, cache = {}, {}
for u in urls:
    fetch = u.split('#')[0]
    try:
        if fetch not in cache:
            r = requests.get(fetch, headers=UA, timeout=20)
            if r.status_code != 200 or len(r.content) < 200: cache[fetch] = None; continue
            im = Image.open(io.BytesIO(r.content)).convert('RGB'); im.thumbnail((96, 96))
            name = hashlib.md5(fetch.encode()).hexdigest()[:12] + '.jpg'
            im.save('pimg/' + name, 'JPEG', quality=62); cache[fetch] = name
        if cache[fetch]: mp[u] = cache[fetch]
    except Exception:
        cache[fetch] = None
json.dump(mp, open('pimg/map.json', 'w'))
print('Foto\'s voor het voorbeeld:', len(mp), 'van', len(urls))
