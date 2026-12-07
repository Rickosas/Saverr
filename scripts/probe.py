import re, json, asyncio, requests
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'
def short(o, n=1500): return json.dumps(o, ensure_ascii=False, default=str)[:n]
from playwright.async_api import async_playwright

async def hoogvliet():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        page = await (await b.new_context(locale='nl-NL', user_agent=UA)).new_page()
        await page.goto('https://www.hoogvliet.com/aanbiedingen', wait_until='networkidle', timeout=60000)
        await page.wait_for_timeout(3000)
        h = await page.content()
        print('P hoog html', len(h), 'child_skus', h.count('child_skus'), 'scripts', re.findall(r'<script[^>]*id="([^"]+)"', h)[:10])
        print('P hoog statevars', re.findall(r'window\.(__[A-Z_]+__)', h)[:10])
        i = h.find('Koggelandse')
        print('P hoog ctx', re.sub(r'\s+', ' ', h[max(0, i - 2500):i + 800])[:3300])
        # probeer de catalogus-API vanuit de pagina met andere types
        for body in [{'type': 'productsByCategoryUrl', 'args': {'url': 'aanbiedingen'}},
                     {'type': 'productsByCategory', 'args': {'url_path': 'aanbiedingen'}},
                     {'type': 'promotions', 'args': {}},
                     {'type': 'productsBySearch', 'args': {'search': 'aanbieding'}}]:
            body['context'] = {'calculationDate': '2026-12-07'}
            r = await page.evaluate("""async (b) => { const r = await fetch('/api/catalog', {method:'POST', headers:{'content-type':'application/json'}, body: JSON.stringify(b)}); return r.status + ' ' + (await r.text()).slice(0, 400); }""", body)
            print('P hoog try', body['type'], r)
        js = re.findall(r'src="([^"]+\.js)"', h)
        print('P hoog js', js[:15])
        for u in js:
            if not u.startswith('http'): u = 'https://hoogvliet.nl' + u
            try:
                s = await page.evaluate("async (u) => (await fetch(u)).text()", u)
            except Exception: continue
            types = sorted(set(re.findall(r'type:\s*"([a-zA-Z]+)"', s)) | set(re.findall(r'"type":\s*"([a-zA-Z]+(?:By|For)[a-zA-Z]+)"', s)))
            if types: print('P hoog jstypes', u[-60:], types[:60])
        await b.close()

def vomar():
    t = requests.get('https://www.vomar.nl/acties', headers={'user-agent': UA}, timeout=40).text
    u = re.findall(r'https://view\.publitas\.com/[^"\']+', t)[:5]
    print('P vomar publitas', u)
    s = requests.get('https://view.publitas.com/folder-deze-week/online-weekfolder-week-50/spreads.json', headers={'user-agent': UA}, timeout=40)
    print('P vomar spreads', s.status_code, len(s.text))
    try:
        j = s.json(); sp = j[0] if isinstance(j, list) else j
        print('P vomar keys', list(sp.keys()), 'pagekeys', list(sp['pages'][0].keys()))
        hs = [h for x in j for h in (x.get('hotspots') or [])]
        print('P vomar hotspots', len(hs)); print('P vomar hs', short(hs[:3], 2500))
    except Exception as e: print('P vomar err', e)

def spar():
    t = requests.get('https://www.spar.nl/aanbiedingen/', headers={'user-agent': UA}, timeout=40).text
    body = t[t.find('<main'):]
    txt = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' | ', body))
    print('P spar text', txt[:2500])
    i = body.find('aanbieding-1')
    print('P spar tile', re.sub(r'\s+', ' ', body[max(0, i - 1500):i + 1500])[:3000])

vomar(); spar(); asyncio.run(hoogvliet())
