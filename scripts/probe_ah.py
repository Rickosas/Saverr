import requests, json
H = {'x-application': 'AHWEBSHOP', 'user-agent': 'Appie/8.22.3 Model/phone Android/13', 'content-type': 'application/json; charset=UTF-8'}
r = requests.post('https://api.ah.nl/mobile-auth/v1/auth/token/anonymous', headers=H, json={'clientId': 'appie'}, timeout=20)
print('token', r.status_code, r.text[:200])
H['Authorization'] = 'Bearer ' + r.json()['access_token']
c = requests.get('https://api.ah.nl/mobile-services/v1/product-shelves/categories', headers=H, timeout=30)
print('cats', c.status_code, c.text[:800])
s = requests.get('https://api.ah.nl/mobile-services/product/search/v2', params={'query': 'fitmeals', 'size': 100, 'page': 0}, headers=H, timeout=30)
print('search', s.status_code)
j = s.json(); print(list(j.keys()), j.get('page'))
for p in j.get('products', [])[:60]:
    print(json.dumps({k: p.get(k) for k in ('webshopId','title','brand','currentPrice','priceBeforeBonus','bonusMechanism','bonusStartDate','bonusEndDate','salesUnitSize','isBonus')}, ensure_ascii=False))
s = requests.get('https://api.ah.nl/mobile-services/product/search/v2', params={'bonus': 'true', 'size': 5, 'page': 0}, headers=H, timeout=30)
print('bonus all', s.status_code, json.dumps(s.json().get('page')), s.text[:300])
