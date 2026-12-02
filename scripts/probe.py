import requests, json, re, html, time, collections
UA = {'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36', 'accept-language': 'nl-NL,nl;q=0.9'}
items = []
for off in range(0, 600, 48):
    j = requests.get('https://www.lidl.nl/q/api/search?assortment=NL&locale=nl_NL&version=v2.0.0&fetchsize=48&category.id=10068374&offset=' + str(off), headers=UA, timeout=30).json()
    its = j.get('items') or []
    if not its: break
    items += [it['gridbox']['data'] for it in its if it.get('gridbox')]
    time.sleep(0.3)
t = requests.get('https://www.lidl.nl/c/aanbiedingen/a10008785', headers=UA, timeout=40).text
page = [json.loads(html.unescape(g)) for g in re.findall(r'data-grid-data="([^"]+)"', t)]
print('LidlN', len(items), len(page), 'pagina-ids in zoek:', sum(1 for p in page if p.get('itemId') in {i.get('itemId') for i in items}))
c = collections.Counter()
for d in items + page:
    cp = ((d.get('regionsPrices') or {}).get('1') or {}).get('currentPrice') or {}
    c['oldPrice'] += bool(cp.get('oldPrice'))
    c['discount'] += bool(cp.get('discount'))
    c['lidlPlus'] += bool(d.get('lidlPlus'))
    c['ribbons'] += bool(d.get('ribbons'))
    c['future'] += bool(((d.get('regionsPrices') or {}).get('1') or {}).get('futurePrices') or ((d.get('regionsPrices') or {}).get('1') or {}).get('futureLidlPlusPrices'))
    c['startFuture'] += (cp.get('startDate') or '') > '2026-12-03'
print('LidlCOUNT', dict(c))
ex = [d for d in page if d.get('ribbons') or ((d.get('regionsPrices') or {}).get('1') or {}).get('futurePrices')][:3]
for d in ex: print('LidlEX', json.dumps({k: d.get(k) for k in ('fullTitle', 'ribbons', 'regionsPrices', 'lidlPlus')}, ensure_ascii=False)[:1400])
nod = [d for d in page if not (((d.get('regionsPrices') or {}).get('1') or {}).get('currentPrice') or {}).get('oldPrice') and not d.get('lidlPlus')][:3]
for d in nod: print('LidlNOD', json.dumps({k: d.get(k) for k in ('fullTitle', 'ribbons', 'regionsPrices', 'price')}, ensure_ascii=False)[:1400])
