import requests, json, re, html, sys
sys.path.insert(0, 'scripts')
UA = {'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36', 'accept-language': 'nl-NL,nl;q=0.9'}
def sec(t): print('\n=====', t)
# ---------- DIRK
sec('DIRK')
r = requests.get('https://www.dirk.nl/aanbiedingen', headers=UA, timeout=40); t = r.text
print(r.status_code, len(t), 'NUXT_DATA' in t, '__NUXT__' in t, '__NEXT_DATA__' in t)
for k in ('offerPrice', 'textPriceSign', 'normalPrice', 'productId', 'offerId', 'endDate', 'api.dirk', 'graphql', 'web-gateway'):
    print(k, t.count(k))
print(re.findall(r'https://[a-z0-9.-]*dirk[a-z0-9.-]*\.nl/[^"\' ]{0,80}', t)[:20])
m = re.search(r'id="__NUXT_DATA__"[^>]*>(.*?)</script>', t, re.S)
if m:
    arr = json.loads(m.group(1)); print('nuxt len', len(arr))
    keys = {}
    for v in arr:
        if isinstance(v, dict):
            for k in v: keys[k] = keys.get(k, 0) + 1
    print(sorted(keys.items(), key=lambda x: -x[1])[:80])
# ---------- JUMBO
sec('JUMBO')
r = requests.get('https://www.jumbo.com/aanbiedingen/nu', headers=UA, timeout=40); t = r.text
print(r.status_code, len(t), t.count('class="title-link"'), len(set(re.findall(r'/aanbiedingen/[^"#?]+/\d+', t))))
print(re.findall(r'(?:totaal|total|aantal)[^<]{0,80}', t, re.I)[:8])
print(re.findall(r'href="(/aanbiedingen/[^"]+)"', t)[:5], re.findall(r'[?&](?:offSet|offset|page|pageSize)=\d+', t)[:10])
for u in ['https://www.jumbo.com/aanbiedingen/nu?offSet=24', 'https://www.jumbo.com/aanbiedingen/nu?page=2',
          'https://mobileapi.jumbo.com/v17/promotion-overview', 'https://mobileapi.jumbo.com/v17/promotions?count=100&offset=0',
          'https://mobileapi.jumbo.com/v17/search?offset=0&limit=30&filters=promotion']:
    try:
        x = requests.get(u, headers=UA, timeout=30); print('URL', u, x.status_code, len(x.text), x.text[:300].replace('\n', ' '))
        if 'aanbiedingen/nu' in u: print('  promos', len(set(re.findall(r'/aanbiedingen/[^"#?]+/\d+', x.text))))
    except Exception as e: print('URL', u, e)
# ---------- LIDL
sec('LIDL')
r = requests.get('https://www.lidl.nl/c/eten-en-drinken/s10068374', headers=UA, timeout=40); t = r.text
print(r.status_code, len(t), t.count('data-grid-data'))
print(sorted(set(re.findall(r'href="(/c/[^"]+)"', t)))[:60])
h = requests.get('https://www.lidl.nl/', headers=UA, timeout=40).text
print('home', len(h), sorted(set(re.findall(r'href="(?:https://www\.lidl\.nl)?(/c/[^"]+)"', h)))[:80])
for u in ['https://www.lidl.nl/q/api/search?assortment=NL&locale=nl_NL&version=v2.0.0&fetchsize=48&offset=0&category.id=10068374',
          'https://www.lidl.nl/q/api/search?assortment=NL&locale=nl_NL&version=v2.0.0&fetchsize=48&offset=0&q=aanbieding']:
    x = requests.get(u, headers=UA, timeout=30); print('URL', u, x.status_code, x.text[:400].replace('\n', ' '))
