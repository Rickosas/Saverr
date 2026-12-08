"""Aanbiedingen van winkels die hun website afschermen of pas in de browser laden (PLUS, Hoogvliet).

We openen de aanbiedingenpagina in een echte (onzichtbare) browser en lezen de gegevens die de pagina
zelf ophaalt. Resultaat: data/promos_browser.json, dat build_data.py meeneemt.
Lukt een winkel niet, dan houden we de gegevens van de vorige keer (tot ze verlopen).
"""
import asyncio, datetime, json, os, re, sys

OUT = os.path.join(os.path.dirname(__file__), '..', 'data', 'promos_browser.json')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'
MECH = re.compile(r'gratis|halve prijs|\d+\s*voor\b|%|korting', re.I)
TODAY = datetime.date.today().isoformat()


def num(x):
    try: return round(float(str(x).replace(',', '.')), 2)
    except Exception: return 0.0


def euro(v): return f'{v:.2f}'.replace('.', ',')


def nice(label):
    label = re.sub(r'\s+', ' ', label or '').strip()
    label = re.sub(r'(\d)\s*\+\s*(\d)', r'\1+\2', label)          # '1 + 1' → '1+1'
    label = re.sub(r'\bGratis\b', 'gratis', label)
    label = re.sub(r'(\d)\s+%', r'\1%', label)
    return label[:1].upper() + label[1:].lower() if label.isupper() else label


async def capture(url, want, scrolls=6, extra=None):
    """Open url in een browser en geef de JSON-antwoorden waarvan de URL 'want' bevat."""
    from playwright.async_api import async_playwright
    got = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        page = await (await b.new_context(locale='nl-NL', user_agent=UA)).new_page()

        async def on_resp(r):
            if want in r.url and 'json' in r.headers.get('content-type', ''):
                try: got.append((r.url, r.request.post_data, await r.text()))
                except Exception: pass
        page.on('response', on_resp)
        await page.goto(url, wait_until='networkidle', timeout=90000)
        await page.wait_for_timeout(4000)
        for _ in range(scrolls):
            await page.mouse.wheel(0, 4000); await page.wait_for_timeout(1200)
        if extra: await extra(page, got)
        await b.close()
    return got


# ---------------------------------------------------------------- PLUS
async def fetch_plus():
    got = await capture('https://www.plus.nl/aanbiedingen', 'GetPromotionList')
    items, offers, seen = {}, [], set()
    for _, _, body in got:
        lst = json.loads(body)['data']['PromotionOfferList']['List']
        for cat in lst:
            for o in ((cat.get('Category') or {}).get('Offers') or {}).get('List') or []:
                if o.get('IsFreeDeliveryOffer'): continue
                end = (o.get('EndDate') or '')[:10]
                if end and end < TODAY: continue
                if (o.get('StartDate') or '')[:10] > TODAY: continue      # acties van volgende week nog niet tonen
                oid = (o.get('PromotionID'), o.get('Offer_Id'), o.get('Slug'))
                if oid in seen: continue
                seen.add(oid)
                new = num(o.get('NewPrice'))
                reg = num(o.get('PriceOriginal_Product'))
                hi, lo = num(o.get('PriceOriginal_Highest')), num(o.get('PriceOriginal_Lowest'))
                lab = nice(o.get('DisplayInfo_PromotionBasedLabel') or '') or nice(o.get('DisplayInfo_Label') or '')
                name = ' '.join(x for x in (o.get('Brand'), o.get('Name')) if x).strip()
                size = (o.get('Example') or o.get('Package') or '').replace('Per ', '')
                if size.lower().startswith('bijv'): size = ''
                sku = str(o.get('Product_SKU') or '')
                single = o.get('IsSingleProduct') and sku
                if not MECH.search(lab or ''):
                    if not new or not (reg or lo): continue
                    lab = 'Actie €' + euro(new)
                if single:
                    items['plus|' + sku] = dict(l=lab, t=end or None, unit=new if (reg and new < reg and 'Actie' in lab) else None,
                                                reg=reg or None, name=name, slug=o.get('Slug') or '', size=size, img=o.get('ImageURL') or '')
                # ook als losse aanbieding (voor groepsacties als 'Alle Ariel', en producten die Checkjebon niet kent)
                strike = reg or lo or hi
                if new and strike and new < strike:
                    offers.append(dict(sku=sku if single else '', name=(name + (' ' + o['Variant'] if o.get('Variant') else '')).strip(),
                                       price=new, strike=strike, size=size, link='https://www.plus.nl/product/' + o['Slug'] if single and o.get('Slug') else 'https://www.plus.nl/aanbiedingen',
                                       label=lab, until=end, img=o.get('ImageURL') or ''))
                elif MECH.search(lab) and not single:
                    offers.append(dict(sku='', name=(name + (' ' + o['Variant'] if o.get('Variant') else '')).strip(), price=0, strike=0, size=size,
                                       link='https://www.plus.nl/aanbiedingen', label=lab, until=end, img=o.get('ImageURL') or '', example=o.get('Example') or ''))
    print('PLUS:', len(items), 'producten,', len(offers), 'aanbiedingen')
    return items, offers


# ---------------------------------------------------------------- Hoogvliet
def walk(o, out=None, depth=0):
    """Alle productachtige objecten (met prijs én actiegegevens) uit een geneste structuur."""
    out = [] if out is None else out
    if depth > 60: return out
    if isinstance(o, dict):
        if 'price_range' in o and 'promotion_meta_data' in o: out.append(o)
        for v in o.values(): walk(v, out, depth + 1)
    elif isinstance(o, list):
        for v in o: walk(v, out, depth + 1)
    return out

async def fetch_hoogvliet():
    async def more(page, got):
        # alle tegels laden: de pagina laadt groepen per 'featuredRec'; klik op eventuele 'meer'-knoppen
        for _ in range(8):
            btn = page.locator('button:has-text("Meer"), button:has-text("Toon meer"), a:has-text("Bekijk alles")')
            if await btn.count() == 0: break
            try: await btn.first.click(timeout=3000); await page.wait_for_timeout(2500)
            except Exception: break
    pages = []

    async def grab_html(page, got):
        await more(page, got)
        pages.append(await page.content())
    got = await capture('https://www.hoogvliet.com/aanbiedingen', '/api/catalog', scrolls=12, extra=grab_html)
    # de aanbiedingen staan in de paginagegevens (__NEXT_DATA__), plus wat de pagina later nog ophaalt
    pools = []
    for h in pages:
        m = re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
        if m: pools.append(walk(json.loads(m.group(1))))
    for _, _, body in got:
        try: pools.append(json.loads(body).get('data') or [])
        except Exception: pass
    offers, seen = [], set()
    for data in pools:
        for p in data:
            if not isinstance(p, dict) or p.get('sku') in seen: continue
            seen.add(p.get('sku'))
            meta = p.get('promotion_meta_data') or {}
            mp = (p.get('price_range') or {}).get('minimum_price') or {}
            reg = num((mp.get('regular_price') or {}).get('value'))
            fin = num((mp.get('final_price') or {}).get('value'))
            raw = meta.get('raw_discount_label') or {}
            lab = nice(raw.get('full_label') or meta.get('korting_label') or '')
            if raw.get('price') and re.search(r'voor$', lab, re.I): lab += ' €' + euro(num(raw['price']))
            end = (meta.get('valid_to') or '')[:10]
            if p.get('is_promotion_online_only') or (end and end < TODAY): continue
            if not (fin and reg and fin < reg) and not re.search(r'gratis|halve', lab, re.I): continue
            if not MECH.search(lab or ''): lab = 'Actie €' + euro(fin)     # 'per fles', 'per doos' e.d. is geen actie-uitleg
            offers.append(dict(sku=p.get('sku'), name=p.get('display_name') or p.get('name') or '', price=fin, strike=reg if reg > fin else 0,
                               size='', link='https://www.hoogvliet.com/aanbiedingen', label=lab, until=end,
                               img=(p.get('thumbnail') or {}).get('url') or ''))
    print('Hoogvliet:', len(offers), 'aanbiedingen')
    return offers


async def main():
    prev = {}
    if os.path.exists(OUT):
        try: prev = json.load(open(OUT, encoding='utf-8'))
        except Exception: prev = {}
    out = dict(updated=TODAY, plus_items={}, plus_offers=[], hoogvliet_offers=[])
    try:
        out['plus_items'], out['plus_offers'] = await asyncio.wait_for(fetch_plus(), 300)     # max 5 minuten per winkel
    except Exception as e:
        print('PLUS mislukt:', repr(e))
    try:
        out['hoogvliet_offers'] = await asyncio.wait_for(fetch_hoogvliet(), 300)
    except Exception as e:
        print('Hoogvliet mislukt:', repr(e))
    # terugvallen op gisteren als een winkel vandaag niets gaf
    for k in ('plus_items', 'plus_offers', 'hoogvliet_offers'):
        if not out[k] and prev.get(k):
            print('Vorige gegevens gebruikt voor', k)
            out[k] = {a: b for a, b in prev[k].items() if not b.get('t') or b['t'] >= TODAY} if isinstance(prev[k], dict) \
                else [o for o in prev[k] if not o.get('until') or o['until'] >= TODAY]
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    print('Opgeslagen:', {k: len(v) for k, v in out.items() if k != 'updated'})

if __name__ == '__main__':
    asyncio.run(main())
