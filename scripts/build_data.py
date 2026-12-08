#!/usr/bin/env python3
"""
Saverr data-build
-----------------
Leest de open prijsdata van Checkjebon.nl (MIT-licentie) en maakt daar de
bestanden van die de app gebruikt:

  data/meta.json         datum van de prijzen, aantallen
  data/products.json     ~40 veelgekochte producten, per supermarkt gekoppeld
  data/drops.json        de grootste echte prijsdalingen van dit moment
  data/catalog.json.gz   het hele assortiment (±107.000 producten), gecomprimeerd

Een "prijsdaling" = de prijs van nu ligt minstens 10% (en €0,15) onder de
hoogste prijs van hetzelfde product in de afgelopen 4 weken. Die geschiedenis
halen we uit de git-historie van de Checkjebon-repository.

Gebruik:  python3 scripts/build_data.py <pad-naar-checkjebon-clone>
"""
import datetime, gzip, json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(__file__))
from specs import SPECS  # noqa: E402

REPO = sys.argv[1] if len(sys.argv) > 1 else 'checkjebon'
OUT = os.path.join(os.path.dirname(__file__), '..', 'data')
STORES = ['ah', 'jumbo', 'lidl', 'plus', 'dirk', 'hoogvliet', 'dekamarkt', 'spar', 'poiesz', 'vomar']
DROP_PCT, DROP_EUR, HISTORY_DAYS = 0.10, 0.15, 28

# ---------------------------------------------------------------- data laden
def git(*a):
    return subprocess.run(['git', '-C', REPO, *a], capture_output=True, check=True).stdout

def load_at(commit):
    return json.loads(git('show', f'{commit}:data/supermarkets.json'))

log = [l.split() for l in git('log', '--format=%H %cd', '--date=short', '--', 'data/supermarkets.json').decode().split('\n') if l]
by_date = {}
for h, d in log:
    by_date.setdefault(d, h)          # nieuwste commit per dag
dates = sorted(by_date)
latest_date = dates[-1]
current = {s['n']: s for s in load_at(by_date[latest_date]) if s['d']}

# hoogste prijs per product in de afgelopen 4 weken (elke ~3 dagen een momentopname)
cutoff = (datetime.date.fromisoformat(latest_date) - datetime.timedelta(days=HISTORY_DAYS)).isoformat()
hist_dates = [d for d in dates if cutoff <= d < latest_date][::3]
max_price = {}
for d in hist_dates:
    try:
        snap = load_at(by_date[d])
    except Exception as e:  # kapotte momentopname overslaan
        print('skip', d, e); continue
    for s in snap:
        for it in s['d']:
            if it.get('p'):
                k = s['n'] + '|' + it['l']
                if it['p'] > max_price.get(k, 0):
                    max_price[k] = it['p']
print(f'prijzen van {latest_date}, geschiedenis: {len(hist_dates)} momentopnames vanaf {cutoff}')

def was_price(store, item):
    """Oude (hogere) prijs als er sprake is van een prijsdaling, anders 0."""
    m = max_price.get(store + '|' + item['l'], 0)
    p = item['p']
    # >70% daling is bijna altijd een datafout bij de bron; die negeren we
    return round(m, 2) if (m and m * 0.3 <= p <= m * (1 - DROP_PCT) and m - p >= DROP_EUR) else 0

# ---------------------------------------------------------------- aanbiedingen (AH bonus, Jumbo)
PROMOS, ALDI_OFFERS = {}, []
_pf = os.path.join(OUT, 'promos.json')
if os.path.exists(_pf):
    _p = json.load(open(_pf, encoding='utf-8'))
    if _p.get('updated', '') >= (datetime.date.today() - datetime.timedelta(days=8)).isoformat():
        PROMOS, ALDI_OFFERS = _p['items'], _p.get('aldi', [])
# PLUS en Hoogvliet: uit de browser-ophaler (scripts/fetch_browser.py)
BROWSER = {}
_bf = os.path.join(OUT, 'promos_browser.json')
if os.path.exists(_bf):
    BROWSER = json.load(open(_bf, encoding='utf-8'))
    if BROWSER.get('updated', '') < (datetime.date.today() - datetime.timedelta(days=8)).isoformat(): BROWSER = {}
    PROMOS.update(BROWSER.get('plus_items') or {})
# AH-producten die Checkjebon (nog) niet kent, maar wel in de bonus of in onze extra zoeklijst staan (bijv. XXL Nutrition Fitmeals)
AH_PRODUCTS = _p.get('ah_products', {}) if PROMOS else {}
if 'ah' in current and AH_PRODUCTS:
    _known = {it['l'].split('/')[0]: it for it in current['ah']['d']}
    _added = 0
    for wi, (title, reg, size) in AH_PRODUCTS.items():
        if not reg: continue
        if 'wi' + wi in _known:
            # Checkjebon kent het product al: naam en normale prijs van AH zelf zijn actueler (bijv. Fitshake heet nu Fitdrink)
            k = _known['wi' + wi]
            k['n'] = title; k['p'] = float(reg)
            if size: k['s'] = size
            continue
        slug = re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')
        current['ah']['d'].append({'n': title, 'p': float(reg), 's': size, 'l': f'wi{wi}/{slug}'})
        _added += 1
    print(f'AH: {_added} extra producten toegevoegd die niet in Checkjebon staan')
TODAY = datetime.date.today().isoformat()
try:
    IMAGES = json.load(open(os.path.join(OUT, 'images.json'), encoding='utf-8'))
except Exception:
    IMAGES = {}

def image_for(store, item):
    """Foto-URL (of AH-code 'AHI_…') voor een product, of '' als we er geen hebben."""
    link = item['l']
    pg = IMAGES.get('url', {}).get(current[store]['u'] + link) if store in current else None
    if pg and pg != '-': return pg            # foto van de eigen productpagina van deze winkel
    if store == 'ah': return IMAGES.get('ah', {}).get(link.split('/')[0], '')
    if store == 'jumbo': return IMAGES.get('jumbo', {}).get(link.rstrip('/').rsplit('-', 1)[-1], '')
    if store in ('dirk', 'dekamarkt'):
        return IMAGES.get(store, {}).get(link.rstrip('/').rsplit('/', 1)[-1]) or IMAGES.get(store + 'name', {}).get(lidl_norm(item['n']), '')
    if store == 'lidl': return IMAGES.get('lidlname', {}).get(lidl_norm(item['n']), '')
    if store == 'poiesz': return 'P'   # app maakt de URL zelf op basis van het productnummer
    return ''

def lidl_norm(s):
    s = re.sub(r'^[-\s]+', '', (s or '').lower())
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9%+ ]', ' ', s)).strip()

def promo_key(store, item):
    link = item['l']
    if store == 'ah': return 'ah|' + link.split('/')[0]
    if store == 'jumbo': return 'jumbo|' + link.rstrip('/').rsplit('-', 1)[-1]
    if store in ('dirk', 'dekamarkt', 'poiesz'):
        k = store + '|' + link.rstrip('/').rsplit('/', 1)[-1]
        if k in PROMOS: return k
        k = store + 'name|' + lidl_norm(item['n'])          # anders op exacte productnaam
        return k if k in PROMOS else None
    if store == 'plus':
        k = 'plus|' + link.rstrip('/').rsplit('-', 1)[-1]          # de link eindigt op het PLUS-artikelnummer
        return k if k in PROMOS else None
    if store == 'lidl':
        k = 'lidlname|' + lidl_norm(item['n'])   # alleen een exact gelijke productnaam
        return k if k in PROMOS else None
    return None
PROMO_STORES = ('ah', 'jumbo', 'dirk', 'dekamarkt', 'poiesz', 'lidl', 'plus')

def _num(x): return float(x.replace(',', '.'))
def promo_model(label, reg, now=None):
    """Zet '1+1 gratis', '2 voor 3,49', '25% korting' ... om in (min. aantal, prijs per stuk)."""
    l = label.lower().replace('€', ' ').replace('  ', ' ')
    m = re.search(r'(\d+)\s*\+\s*(\d+)\s*gratis', l)
    if m: a, b = int(m.group(1)), int(m.group(2)); return a + b, reg * a / (a + b)
    if '2e halve prijs' in l or '50% korting op de 2e' in l: return 2, reg * 0.75
    if '2e gratis' in l: return 2, reg / 2
    m = re.search(r'(\d+)\s*voor\s*(\d+(?:[.,]\d{1,2})?)\b', l)
    if m: n = int(m.group(1)); return n, _num(m.group(2)) / n
    m = re.search(r'(\d+)\s*%\s*korting', l)
    if m: return 1, round(now, 2) if now else reg * (1 - int(m.group(1)) / 100)
    m = re.search(r'(\d+(?:[.,]\d{1,2})?)\s*(?:euro\s*)?korting', l)
    if m: return 1, reg - _num(m.group(1))
    m = re.search(r'^(?:nu\s*)?voor\s*(\d+(?:[.,]\d{1,2})?)\b', l)
    if m: return 1, _num(m.group(1))
    if now and now < reg: return 1, now
    return None

def promo_for(store, item):
    k = promo_key(store, item)
    pr = PROMOS.get(k) if k else None
    if not pr or (pr.get('t') and pr['t'] < TODAY): return 0
    reg = item['p']
    # controle: de normale prijs bij de bron moet ongeveer kloppen met onze prijs (anders is het een ander product/formaat)
    if pr.get('reg') and abs(reg - pr['reg']) > 0.2 * pr['reg']: return 0
    mod = (1, pr['unit']) if pr.get('unit') else promo_model(pr['l'], reg, pr.get('now'))
    if not mod: return 0
    mn, unit = mod
    if not (0.2 * reg <= unit <= reg * 0.98): return 0
    return [pr['l'], mn, round(unit, 2), pr.get('t') or '']

# ---------------------------------------------------------------- matching
U = {'g': 1, 'gr': 1, 'gram': 1, 'kg': 1000, 'kilo': 1000, 'ml': 1, 'milliliter': 1, 'cl': 10, 'l': 1000, 'liter': 1000, 'lt': 1000,
     'st': 1, 'stuks': 1, 'stuk': 1, 'rol': 1, 'rollen': 1, 'wasbeurten': 1, 'stk': 1}
KIND = {'g': 'g', 'gr': 'g', 'gram': 'g', 'kg': 'g', 'kilo': 'g', 'ml': 'ml', 'milliliter': 'ml', 'cl': 'ml', 'l': 'ml', 'liter': 'ml', 'lt': 'ml',
        'st': 'st', 'stuks': 'st', 'stuk': 'st', 'stk': 'st', 'rol': 'st', 'rollen': 'st', 'wasbeurten': 'st'}
SIZE_RX = re.compile(r'(?:(\d+)\s*[x×]\s*)?(\d+(?:[.,]\d+)?)\s*(kg|kilo|gram|gr|g|milliliter|ml|cl|liter|lt|l|stuks|stuk|stk|st|rollen|rol|wasbeurten)\b', re.I)
GLOBAL_EXC = ['bonb', 'olvarit', 'maanden', 'mnd', 'biomenu', 'lidlmini', 'bio ', 'bio+', 'biologisch', 'biologische', 'snijder',
              'hond', 'kat ', 'kitten', 'puppy', '4m', '6m', '8m', '12m']
BRANDS = set("""ah jumbo plus g woon gwoon 1 de beste zuivelmeester melkan dekavers deka hoogvliet spar budget neutraal huismerk poiesz vomar
dirk lidl pcd excellent basic euroshopper markant altijd goed handig van der hollandse holland verse vers los per stuk stuks st kg g gram
liter l ml cl tros 100% fairtrade nederlandse heel zaanse hoeve extra voordeel voordeelverpakking pak kilo verpakt maat m xl s ca 5 4 3 2
6 10 bakkershart bakker wit bruin grand italia primoro smaakt vleeschmeesters boerentrots vis marine dole chiquita schoof gilse fruity
juice uniekaas melkunie calve calv natives farchioni naturel original taste regular sugar tradizionali trad durum tarwe gelderse asc msc
fyffes red bull coca cola heineken lotus page edet zewa prodent zendium colgate elmex douwe egberts perla lavazza segafredo intermezzo
pringles lays lay croky smiths duyvis tilda verkade dr oetker aviko mccain becel lipton spa haribo unox""".split())
DROP = {'roomboter', 'brood', 'croissants', 'stroopwafels', 'pizza', 'boter', 'chocolade', 'wasmiddel', 'shampoo'}
EXTRA = {
    'melk': dict(ban=['yoghurt', 'vanille']),
    'bananen': dict(ban=['haribo', 'chips', 'fyffes', 'brood', 'soes', 'cake', 'vla', 'smaak', 'bak', 'plant']),
    'appels': dict(ban=['elstar appel |'], skip=['spar']), 'tomaten': dict(skip=['spar']),
    'avocado': dict(ban=['stukjes']), 'broccoli': dict(ban=['fish', 'iglo']),
    'kipfilet': dict(ban=['americanos']), 'redbull': dict(ban=['7+1']),
    'chips': dict(ban=['nacho', 'lay', 'banan']),
    'kaas-geraspt': dict(ban=['kokos']),
    'wraps': dict(skip=['lidl'], ban=['wecare', 'mini', 'volkoren', 'chips', 'salsa', 'kit', 'saus', 'taco', 'kruiden', 'spinazie', 'tomaat', 'meergranen', 'glutenvrij', 'kip', 'vega', 'groente'], kind=None),
    'mais': dict(ban=['snack', 'ham']),
    'boerenkool': dict(ban=['stamppot', 'rookworst', 'worst']),
    'spekjes': dict(ban=['plant', 'vivera', 'vega']),
    'stroop': dict(ban=['wafel', 'koek', 'stift', 'bungel']),
    'nasigroente': dict(ban=['schijven', 'speciaal', 'padifood', 'ah nasi |']),
    'sperziebonen': dict(ban=['gebroken', 'hak ', 'pot', 'glas']),
    'courgette': dict(ban=['spaghetti', 'linten', 'spiraal']),
    'spinazie': dict(ban=['hak ', 'pot', 'glas']),
    'knoflook': dict(ban=['saus', 'poeder', 'kruiden', 'pasta', 'olie', 'granulaat', 'boter']),
    'zoete-aardappel': dict(ban=['blokjes', 'friet', 'frites', 'partjes', 'gratin']),
    'volkoren-pasta': dict(ban=['havermout', 'muesli', 'granola', 'brinta', 'graanontbijt', 'ontbijt']),
    'cheddar': dict(ban=['lay', 'chips', 'smeltkaas', 'jalapeno', 'jalapeño']),
    'tortillachips': dict(ban=['wecare', 'wraps']),
    'citroen': dict(ban=['schuur', 'sap', 'rasp', 'drank', 'reiniger', 'cleaner', 'gras', 'clear', 'radler', 'limonade', 'water']),
}
NAMES = {'aardappelen': 'Aardappelen 3 kg', 'kipfilet': 'Kipfilet ±500g', 'spa': 'Bruisend mineraalwater 1,5L', 'zalm': 'Zalmfilet ±250g',
         'paprika': 'Paprika mix 3 st', 'hagelslag': 'Hagelslag puur', 'griekse': 'Yoghurt Griekse stijl 1kg', 'kaas': 'Jong belegen kaasplakken',
         'eieren': 'Scharreleieren 10 st', 'olijfolie': 'Olijfolie 500ml'}

def size(it):
    for t in (it.get('s'), it['n']):
        m = SIZE_RX.search(t or '')
        if m:
            return float(m.group(2).replace(',', '.')) * U[m.group(3).lower()] * int(m.group(1) or 1), KIND[m.group(3).lower()]
    if re.search(r'per stuk|per 1 st|1 stuks', (it.get('s') or '').lower()):
        return 1, 'st'
    return None, None

def norm(s): return re.sub(r'[^a-z0-9%+ ]', ' ', s.lower())
def tokens(s): return [t for t in re.split(r'[^a-z0-9]+', s.lower()) if t]

def best_match(spec, store):
    qt = {t for alt in spec['inc'] for w in alt.split('|') for t in tokens(w)}
    cands = []
    for it in current[store]['d']:
        n = ' ' + norm(it['n']) + ' '
        if not all(any(w in n for w in alt.split('|')) for alt in spec['inc']): continue
        if any((' ' + w) in n for w in spec['exc'] + GLOBAL_EXC): continue
        if not it.get('p') or it['p'] < 0.2: continue
        if any(b in (it['n'] + ' |').lower() for b in spec['ban']): continue
        if spec['kind']:
            q, k = size(it)
            if k != spec['kind'] or not (spec['lo'] <= q <= spec['hi']): continue
        extra = [t for t in tokens(it['n']) if t not in qt and t not in BRANDS
                 and not any(t.startswith(x) or x.startswith(t) for x in qt)
                 and not re.fullmatch(r'\d+([,.]\d+)?|\d+(g|kg|ml|l|st)', t)]
        pr = promo_for(store, it) if store in PROMO_STORES else 0
        cands.append((len(extra), pr[2] if pr else it['p'], it, pr))
    if not cands: return None
    m = min(c[0] for c in cands)
    if m > 2: return None
    # kies de goedkoopste, mét aanbiedingen; een product in de aanbieding mag één extra woord in de naam hebben (ander merk/variant)
    pool = [c for c in cands if c[0] == m or (c[3] and c[0] <= min(m + 1, 2))]
    return min(pool, key=lambda c: c[1])[2]

products = []
for sp in SPECS:
    pid = sp[0]
    if pid in DROP: continue
    e = EXTRA.get(pid, {})
    spec = dict(inc=sp[4], exc=sp[5], kind=e.get('kind', sp[6]), lo=sp[7], hi=sp[8], ban=e.get('ban', []))
    st = {}
    for s in STORES:
        if s not in current or s in e.get('skip', []): continue
        b = best_match(spec, s)
        if b:
            # index 6 = foto van precies dít product bij déze winkel ('' als we er geen hebben)
            st[s] = [round(b['p'], 2), b['n'], b.get('s') or '', current[s]['u'] + b['l'], was_price(s, b), promo_for(s, b), image_for(s, b)]
    if len(st) >= 3:
        products.append(dict(id=pid, name=NAMES.get(pid, sp[1]), emoji=sp[2], cat=sp[3], st=st))

# ---------------------------------------------------------------- catalogus + dalingen
stores_present = [s for s in STORES if s in current]
rows, drops = [], []
for i, s in enumerate(stores_present):
    for it in current[s]['d']:
        if not it.get('p') or it['p'] < 0.2 or 'lidlmini' in it['n'].lower(): continue
        w = was_price(s, it)
        pr = promo_for(s, it) if s in PROMO_STORES else 0
        row = [i, it['n'], round(it['p'], 2), it.get('s') or '', it['l'], w, pr, image_for(s, it)]
        rows.append(row)
        if w or pr: drops.append(row)
# Aanbiedingen van Dirk, DekaMarkt en Lidl voor producten die Checkjebon niet kent: als losse producten toevoegen
def _slug(s): return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')
for _st in ('dirk', 'dekamarkt', 'lidl'):
    if _st not in current: continue
    _si = stores_present.index(_st)
    _ids = {it['l'].rstrip('/').rsplit('/', 1)[-1] for it in current[_st]['d']}
    _names = {lidl_norm(it['n']) for it in current[_st]['d']}
    _pre = 'lidlname|' if _st == 'lidl' else _st + '|'
    _seen, _n = set(), 0
    for k, pr in PROMOS.items():
        if not k.startswith(_pre) or (pr.get('t') and pr['t'] < TODAY): continue
        name = pr.get('pname') if _st != 'lidl' else pr.get('name')
        reg = pr.get('reg')
        if not name or not reg: continue
        nn = lidl_norm(name)
        pid = k.split('|', 1)[1]
        if nn in _names or nn in _seen or (_st != 'lidl' and pid in _ids): continue
        mod = (1, pr['unit']) if pr.get('unit') else promo_model(pr['l'], reg, pr.get('now'))
        if not mod or not (0.2 * reg <= mod[1] <= reg * 0.98): continue
        link = pr.get('url') if _st == 'lidl' else f'{_slug(name)}/{pid}'
        if not link: continue
        im = (IMAGES.get('lidlname', {}).get(nn) if _st == 'lidl' else (IMAGES.get(_st, {}).get(pid) or IMAGES.get(_st + 'name', {}).get(nn))) or ''
        row = [_si, name, round(float(reg), 2), pr.get('size') or '', link, 0, [pr['l'], mod[0], round(mod[1], 2), pr.get('t') or ''], im]
        rows.append(row); drops.append(row); _seen.add(nn); _n += 1
    print(f'{_st}: {_n} aanbiedingen toegevoegd die niet in Checkjebon staan')

# PLUS- en Hoogvliet-aanbiedingen die niet aan een bekend product gekoppeld zijn (groepsacties zoals 'Alle Ariel',
# of producten die Checkjebon niet kent): als losse aanbieding tonen
for _st, _key in (('plus', 'plus_offers'), ('hoogvliet', 'hoogvliet_offers')):
    if _st not in current or not BROWSER.get(_key): continue
    _si = stores_present.index(_st)
    _skus = {it['l'].rstrip('/').rsplit('-', 1)[-1] for it in current[_st]['d']} if _st == 'plus' else set()
    _n = 0
    for o in BROWSER[_key]:
        if (o.get('until') and o['until'] < TODAY) or not o.get('price') or not o.get('strike'): continue
        if o.get('sku') and o['sku'] in _skus: continue          # zit al bij het gewone product
        price, strike = float(o['price']), float(o['strike'])
        mod = promo_model(o['label'], strike, price) or (1, price)
        if not (0.2 * strike <= mod[1] <= strike * 0.98): mod = (1, price)
        if not (0.2 * strike <= mod[1] <= strike * 0.98): continue
        row = [_si, o['name'], round(strike, 2), o.get('size') or '', o['link'], 0, [o['label'], mod[0], round(mod[1], 2), o.get('until') or ''], o.get('img') or '']
        rows.append(row); drops.append(row); _n += 1
    print(f'{_st}: {_n} losse aanbiedingen toegevoegd')

# Aldi zit niet in de Checkjebon-data: de aanbiedingen voegen we als losse producten toe
TODAY_ = datetime.date.today().isoformat()
aldi_offers = [a for a in ALDI_OFFERS if not a[6] or a[6] >= TODAY_]
if aldi_offers:
    ai = len(stores_present)
    stores_present.append('aldi')
    current['aldi'] = {'u': 'https://www.aldi.nl/product/', 'd': []}
    for a in aldi_offers:
        name, price, strike, unit, slug, lab, until = a[:7]
        row = [ai, name, strike, unit, slug, 0, [lab, 1, price, until or ''], a[7] if len(a) > 7 else '']
        rows.append(row); drops.append(row)
# ---------------------------------------------------------------- voorbeeldfoto's
# Producten zonder eigen foto krijgen de foto van een vergelijkbaar product (bijv. 'beschuit', 'griekse yoghurt'),
# bij voorkeur uit dezelfde winkel. In de app staat er dan 'voorbeeldfoto' bij. De waarde begint met '~'.
def full_img(store, v, link):
    v = str(v or '')
    if store == 'poiesz' and (v == 'P' or v.isdigit()):
        pid = v if v.isdigit() else str(link or '').rstrip('/').rsplit('/', 1)[-1]
        return f'https://images.poiesz-supermarkten.nl/artikelen/{pid}.png?width=200' if pid else ''
    if not v or v == 'P': return ''
    if v.startswith('AHI_'): return f'https://static.ah.nl/dam/product/{v}?revLabel=1&rendition=200x200_JPG&fileType=binary'
    if re.search(r'web-fileserver\.(dirk|dekamarkt)\.nl', v): return v.split('?')[0] + '?width=200'
    return v if v.startswith('http') else ''

GSTOP = {'met', 'van', 'voor', 'zonder', 'stuks', 'stuk', 'pack', 'fles', 'pakje', 'zak', 'blik', 'pot', 'gram', 'liter', 'extra', 'mini',
         'maxi', 'groot', 'klein', 'family', 'familie', 'bak', 'dubbelpak', 'voordeelpak', 'multipack', 'per', 'kilo', 'plus', 'jumbo', 'lidl',
         'dirk', 'hoogvliet', 'spar', 'vomar', 'poiesz', 'deka', 'dekamarkt', 'beste', 'biologisch', 'bio', 'nieuw', 'actie', 'aanbieding'}
GADJ = {'naturel', 'rood', 'rode', 'donker', 'licht', 'mager', 'halfvol', 'halfvolle', 'volle', 'zero', 'original', 'origineel', 'fijn', 'grof',
        'zoet', 'zout', 'pittig', 'mild', 'vers', 'verse', 'romig', 'heel', 'hele', 'half', 'bruin', 'bruine', 'witte', 'wit', 'zwart', 'groen',
        'groene', 'gele', 'geel', 'klassiek', 'vloeibaar', 'lekker', 'krokant', 'gezouten', 'ongezouten', 'hollandse', 'hollands', 'italiaanse',
        'franse', 'griekse', 'turkse', 'belgische', 'gerookte', 'gegrilde', 'gebakken', 'gekookte', 'vegan', 'vegetarisch', 'light', 'smaak'}
GFLAV = {'aardbei', 'aardbeien', 'banaan', 'perzik', 'abrikoos', 'kers', 'kersen', 'framboos', 'frambozen', 'citroen', 'limoen', 'sinaasappel',
         'mango', 'vanille', 'chocolade', 'karamel', 'munt', 'appel', 'peer', 'bosvruchten', 'kokos', 'hazelnoot', 'premium', 'intense', 'classic',
         'blauw', 'blauwe', 'roze', 'oranje', 'paars', 'grijs', 'zilver', 'goud', 'meter', 'stuks', 'pakket', 'deluxe', 'limited', 'edition',
         'strawberry', 'cherry', 'lemon', 'orange', 'peach', 'mint', 'sugar', 'free'}
def gwords(name):
    ws = re.sub(r'[^a-zà-ÿ ]', ' ', (name or '').lower()).split()
    return [w for w in ws if len(w) >= 4 and w not in GSTOP]

_pool = {}          # woord -> lijst van (winkel, foto, woorden)
_df = {}
_cands = []
for r in rows:
    s = stores_present[r[0]]
    u = full_img(s, r[7] if len(r) > 7 else '', r[4])
    if not u: continue
    ws = set(gwords(r[1]))
    if not ws: continue
    _cands.append((s, u, ws))
for i, (s, u, ws) in enumerate(_cands):
    for w in ws:
        _df[w] = _df.get(w, 0) + 1
        lst = _pool.setdefault(w, [])
        if len(lst) < 400: lst.append(i)
import math
_N = max(1, len(_cands))
_cache = {}
def generic_photo(store, name):
    ws = gwords(name)
    first = ws[0] if ws else ''
    # het eerste woord is vaak het merk: er moet minstens één ander zelfstandig woord overeenkomen
    nouns = [w for w in ws[1:] if w not in GADJ and w in _pool] if len(ws) > 1 else [w for w in ws if w not in GADJ and w in _pool]
    if not nouns: return ''
    total = sum(math.log(_N / _df.get(w, 1)) for w in set(ws))    # onbekende woorden tellen zwaar mee
    key = (store, ' '.join(sorted(set(ws))))
    if key in _cache: return _cache[key]
    score = {}
    for w in set(ws):
        if w not in _pool: continue
        idf = math.log(_N / _df[w])
        for i in _pool[w]: score[i] = score.get(i, 0) + idf
    best, bs = '', 0
    for i, sc in score.items():
        s, u, cws = _cands[i]
        if not any(n in cws for n in nouns): continue          # het hoofdwoord (zoals 'beschuit', 'yoghurt') moet overeenkomen
        if sc < 0.6 * total: continue                          # het grootste deel van de naam moet kloppen
        sc = sc - 0.15 * len(cws - set(ws)) + (0.5 if s == store else 0)
        if sc > bs: best, bs = u, sc
    _cache[key] = '~' + best if best else ''
    return _cache[key]

# tweede, ruimere ronde: alleen het hoofdwoord (meestal het laatste woord: 'Golden Fresh Spaghetti' → spaghetti)
_head_cache = {}
def head_photo(store, name):
    # van achter naar voren het eerste woord dat een soort product is (geen smaak, kleur of 'premium')
    ws = [w for w in gwords(name) if w not in GADJ and w not in GFLAV and w in _pool]
    if not ws: return ''
    h = ws[-1]
    k = (store, h)
    if k in _head_cache: return _head_cache[k]
    best, bs = '', -1e9
    for i in _pool[h]:
        s, u, cws = _cands[i]
        sc = -len(cws) + (2 if s == store else 0)      # zo 'kaal' mogelijk product: 'AH Spaghetti' boven 'AH Spaghetti bolognese kant-en-klaar'
        if sc > bs: best, bs = u, sc
    _head_cache[k] = '~' + best if best else ''
    return _head_cache[k]
def any_photo(store, name): return generic_photo(store, name) or head_photo(store, name)

_filled = 0
for r in rows:
    if len(r) > 7 and r[7]: continue
    g = any_photo(stores_present[r[0]], r[1])
    if g:
        while len(r) < 8: r.append('')
        r[7] = g; _filled += 1
for p_ in products:
    for s, v in p_['st'].items():
        if len(v) > 6 and v[6]: continue
        g = any_photo(s, v[1])
        if g:
            while len(v) < 7: v.append('')
            v[6] = g
print(f'Voorbeeldfoto\'s toegevoegd: {_filled} van {len(rows)} producten (eigen foto: {len(_cands)})')

def deal_ratio(r):  # lager = betere deal
    return min(r[6][2] / r[2] if r[6] else 1, r[2] / r[5] if r[5] else 1)
drops.sort(key=deal_ratio)

os.makedirs(OUT, exist_ok=True)
meta = dict(promos=sum(1 for r in rows if r[6]), promos_updated=(json.load(open(_pf)).get('updated') if os.path.exists(_pf) else None), updated=latest_date, built=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), stores=stores_present,
            urls=[current[s]['u'] for s in stores_present], products=len(products), catalog=len(rows), drops=len(drops),
            source='Checkjebon.nl open data (MIT)')
def dump(name, obj):
    with open(os.path.join(OUT, name), 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, separators=(',', ':'))
dump('meta.json', meta)
dump('products.json', dict(updated=latest_date, products=products))
dump('drops.json', dict(updated=latest_date, stores=stores_present, urls=meta['urls'], rows=drops[:1000]))
with gzip.open(os.path.join(OUT, 'catalog.json.gz'), 'wt', encoding='utf-8', compresslevel=9) as f:
    json.dump(dict(stores=stores_present, urls=meta['urls'], rows=rows), f, ensure_ascii=False, separators=(',', ':'))
print(f"{len(products)} producten gekoppeld, {len(rows)} in catalogus, {len(drops)} deals ({meta['promos']} actuele aanbiedingen)")
