import requests, re, json
UA = {'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36',
      'accept-language': 'nl-NL,nl;q=0.9', 'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'}
PAGES = {
    'plus': ['https://www.plus.nl/aanbiedingen', 'https://www.plus.nl/api/aanbiedingen'],
    'hoogvliet': ['https://www.hoogvliet.com/aanbiedingen', 'https://www.hoogvliet.com/acties'],
    'vomar': ['https://www.vomar.nl/aanbiedingen', 'https://api.vomar.nl/api/v1/offers'],
    'spar': ['https://www.spar.nl/aanbiedingen/', 'https://www.spar.nl/acties/'],
}
for store, urls in PAGES.items():
    for u in urls:
        try:
            r = requests.get(u, headers=UA, timeout=40, allow_redirects=True)
            t = r.text
            print(f'P {store} {u} -> {r.status_code} {r.url} len={len(t)} type={r.headers.get("content-type")}')
            print(f'P {store} markers', {k: t.count(k) for k in ('__NEXT_DATA__', '__NUXT', 'application/ld+json', 'data-product', 'price', 'aanbieding', 'cf-chl', 'captcha', 'Just a moment', 'OutSystems', 'graphql', '/api/')})
            print(f'P {store} apis', sorted(set(re.findall(r'https?://[a-z0-9.-]+/(?:api|rest|graphql|v\d)[a-zA-Z0-9_/.-]*', t)))[:20])
            print(f'P {store} title', re.findall(r'<title>(.*?)</title>', t, re.S)[:1])
            m = re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>', t, re.S)
            if m:
                j = json.loads(m.group(1)); print(f'P {store} nextkeys', list((j.get('props') or {}).get('pageProps', {}).keys())[:30])
            prices = re.findall(r'(?:€|&euro;)\s?\d+[.,]\d{2}', t)
            print(f'P {store} prices', len(prices), prices[:8])
            i = t.find('1+1')
            print(f'P {store} ctx', re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', t[max(0, i - 600):i + 400]))[:500] if i > 0 else '-')
        except Exception as e:
            print(f'P {store} {u} ERR {e}')
