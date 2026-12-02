import requests, json
UA = {'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36', 'accept-language': 'nl-NL,nl;q=0.9'}
j = requests.get('https://www.lidl.nl/q/api/search?assortment=NL&locale=nl_NL&version=v2.0.0&fetchsize=48&category.id=10068374&offset=0', headers=UA, timeout=30).json()
for it in j['items'][:48]:
    d = it['gridbox']['data']
    if 'regionsPrices' in d or 'price' in d:
        print('KEYS', sorted(d.keys()))
        print('PRICE', json.dumps({k: d.get(k) for k in ('price', 'regionsPrices', 'lidlPlus', 'ribbons', 'stockAvailability')}, ensure_ascii=False)[:1500])
        break
disc = [it['gridbox']['data'] for it in j['items'] if json.dumps(it['gridbox']['data'].get('price') or it['gridbox']['data'].get('regionsPrices') or {}).find('oldPrice') > 0]
print('met oldPrice op pagina 1:', len(disc))
if disc: print('VOORBEELD', json.dumps({k: disc[0].get(k) for k in ('fullTitle', 'price', 'regionsPrices', 'lidlPlus', 'ribbons')}, ensure_ascii=False)[:1500])
