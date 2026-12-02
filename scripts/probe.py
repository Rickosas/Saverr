import requests, json, re, html, sys
UA = {'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36', 'accept-language': 'nl-NL,nl;q=0.9'}
def sec(t): print('\n=====', t)
def short(o, n=1500): return json.dumps(o, ensure_ascii=False, default=str)[:n]
def nuxt_payload(t):
    arr = json.loads(re.search(r'id="__NUXT_DATA__"[^>]*>(.*?)</script>', t, re.S).group(1))
    memo, busy = {}, set()
    def res(i):
        # Nuxt-payload: getallen verwijzen naar andere plekken in de lijst; elk item maar één keer uitpakken
        if not isinstance(i, int) or isinstance(i, bool): return i
        if i in memo: return memo[i]
        if i in busy or i < 0 or i >= len(arr): return None
        busy.add(i); v = arr[i]
        if isinstance(v, list):
            out = res(v[1]) if (v and v[0] in ('ShallowReactive', 'Reactive', 'Ref', 'ShallowRef')) else [res(x) for x in v]
        elif isinstance(v, dict):
            out = {k: res(x) for k, x in v.items()}
        else:
            out = v
        busy.discard(i); memo[i] = out
        return out
    return res(0)

def walk(o, pred, out):
    if isinstance(o, dict):
        if pred(o): out.append(o)
        for v in o.values(): walk(v, pred, out)
    elif isinstance(o, list):
        for v in o: walk(v, pred, out)
    return out


# ---------- DIRK
sec('DIRK')
t = requests.get('https://www.dirk.nl/aanbiedingen', headers=UA, timeout=40).text
root = nuxt_payload(t)
offers = walk(root, lambda d: 'offerId' in d, [])
print('offers', len(offers))
for o in offers[:3]: print('OFFER', short(o, 2500))
prods = walk(root, lambda d: 'offerPrice' in d and 'productId' in d, [])
print('prods', len(prods)); print('PROD', short(prods[0], 1200) if prods else '')
# ---------- JUMBO
sec('JUMBO')
t = requests.get('https://www.jumbo.com/aanbiedingen/nu', headers=UA, timeout=40).text
print('graphql urls', set(re.findall(r'https://[^"\']*graphql[^"\']*', t)))
for k in ('totalCount', 'total', 'promotionId', 'offSet', 'pageSize', '"count"'):
    print(k, t.count(k))
i = t.find('totalCount'); print(t[i-300:i+200] if i > 0 else '')
m = re.search(r'id="__NUXT_DATA__"[^>]*>(.*?)</script>', t, re.S)
if m:
    root = nuxt_payload(t)
    ps = walk(root, lambda d: 'promotionId' in d or ('tags' in d and 'title' in d and 'url' in d), [])
    print('nuxt promo-like', len(ps)); print(short(ps[:2], 2000))
    keys = {}
    for v in json.loads(m.group(1)):
        if isinstance(v, dict):
            for k in v: keys[k] = keys.get(k, 0) + 1
    print(sorted(keys.items(), key=lambda x: -x[1])[:70])
for u in ['https://www.jumbo.com/aanbiedingen/nu?offSet=48', 'https://www.jumbo.com/aanbiedingen/nu?pageSize=200', 'https://www.jumbo.com/aanbiedingen/nu?offset=48&limit=48']:
    x = requests.get(u, headers=UA, timeout=40).text
    print('URL', u, sorted(set(re.findall(r'/aanbiedingen/[^"#?]+/(\d+)', x)))[:8], len(set(re.findall(r'/aanbiedingen/[^"#?]+/\d+', x))))
# ---------- LIDL
sec('LIDL')
base = 'https://www.lidl.nl/q/api/search?assortment=NL&locale=nl_NL&version=v2.0.0&fetchsize=48&offset=0'
for cid in ('10068374', '10008785', 'a10008785'):
    x = requests.get(base + '&category.id=' + cid, headers=UA, timeout=30)
    try:
        j = x.json(); print('CAT', cid, j.get('numFound'), (j.get('xPayload') or {}).get('keywordResults'), len(j.get('items', [])))
        if j.get('items'):
            it = j['items'][0]; print('ITEM', short(it, 3000))
    except Exception as e: print('CAT', cid, x.status_code, e, x.text[:200])
t = requests.get('https://www.lidl.nl/c/aanbiedingen/a10008785', headers=UA, timeout=40).text
print('aanb page', len(t), t.count('data-grid-data'), sorted(set(re.findall(r'href="(?:https://www\.lidl\.nl)?(/c/[^"]+)"', t)))[:60])
