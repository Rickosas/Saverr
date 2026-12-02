import requests, json, re, html, time
UA = {'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36', 'accept-language': 'nl-NL,nl;q=0.9'}
t = requests.get('https://www.lidl.nl/c/aanbiedingen/a10008785', headers=UA, timeout=40).text
links = sorted(set(re.findall(r'href="(?:https://www\.lidl\.nl)?(/c/[^"?#]+/[as]\d+)', t)))
print('LidlLINKS', len(links), links)
def grids(u):
    x = requests.get('https://www.lidl.nl' + u, headers=UA, timeout=40).text
    out = []
    for g in re.findall(r'data-grid-data="([^"]+)"', x):
        try: out.append(json.loads(html.unescape(g)))
        except Exception: pass
    return out
for u in links:
    if any(s in u for s in ('voorwaarden', 'privacy', 'cookie', 'assets', 'impressum', 'herroeping')): continue
    gs = grids(u)
    disc = 0; food = 0
    for d in gs:
        cp = ((d.get('regionsPrices') or {}).get('1') or {}).get('currentPrice') or {}
        if cp.get('oldPrice') or (d.get('lidlPlus') or []): disc += 1
        if d.get('category') == 'Food': food += 1
    print('LidlPAGE', u, 'tegels', len(gs), 'korting', disc, 'food', food)
    time.sleep(0.3)
