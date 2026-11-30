import requests, json
H = {'x-application': 'AHWEBSHOP', 'user-agent': 'Appie/8.22.3 Model/phone Android/13', 'content-type': 'application/json; charset=UTF-8'}
r = requests.post('https://api.ah.nl/mobile-auth/v1/auth/token/anonymous', headers=H, json={'clientId': 'appie'}, timeout=20)
H['Authorization'] = 'Bearer ' + r.json()['access_token']
for u in ['https://api.ah.nl/mobile-services/v2/product-shelves/categories','https://api.ah.nl/mobile-services/product-shelves/v1/categories',
          'https://api.ah.nl/mobile-services/v1/product-shelves/categories/','https://api.ah.nl/mobile-services/product-shelves/categories',
          'https://api.ah.nl/mobile-services/v1/taxonomy','https://api.ah.nl/mobile-services/v2/taxonomy']:
    c = requests.get(u, headers=H, timeout=30); print('URL', u, c.status_code, c.text[:300].replace('\n',' '))
s = requests.get('https://api.ah.nl/mobile-services/product/search/v2', params={'bonus': 'true', 'size': 1, 'page': 0}, headers=H, timeout=30).json()
print('TAXNODES', json.dumps(s.get('taxonomyNodes'))[:1500])
for f in s.get('filters', []):
    print('FILTER', f.get('id'), f.get('label'), f.get('type'), json.dumps(f.get('options', [])[:40])[:2500])
s = requests.get('https://api.ah.nl/mobile-services/product/search/v2', params={'query': 'xxl nutrition', 'size': 100, 'page': 0}, headers=H, timeout=30).json()
print('XXL', s['page'])
for p in s['products']: print(p['webshopId'], p['title'], p.get('priceBeforeBonus'), p.get('currentPrice'), p.get('bonusMechanism'))
