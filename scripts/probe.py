import requests, json, re, html
UA = {'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36', 'accept-language': 'nl-NL,nl;q=0.9'}
t = requests.get('https://www.lidl.nl/c/aanbiedingen/a10008785', headers=UA, timeout=40).text
print('LidlLEN', len(t))
for k in ('q/api', 'fetchsize', 'campaign', 'Campaign', 'offerCampaign', 'category.id', 'categoryId', 'numFound', 'productIds', 'loadMore', 'showMore', 'Meer laden', 'Toon meer', 'offset'):
    print('LidlKEY', k, t.count(k), [t[max(0, m.start()-120):m.start()+160].replace('\n', ' ') for m in re.finditer(re.escape(k), t)][:2])
print('LidlPAGES', sorted(set(re.findall(r'/c/[a-z0-9-]+/a\d{8}', t)))[:40])
print('LidlH2', [re.sub(r'<[^>]+>', '', x).strip()[:80] for x in re.findall(r'<h2[^>]*>(.*?)</h2>', t, re.S)][:30])
