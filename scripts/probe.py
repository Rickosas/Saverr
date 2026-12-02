import requests, json, re, html
UA = {'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36', 'accept-language': 'nl-NL,nl;q=0.9'}
t = requests.get('https://www.lidl.nl/c/aanbiedingen/a10008785', headers=UA, timeout=40).text
js = sorted(set(re.findall(r'src="(/c/js/hashed/[^"]+\.js)"', t)))
print('LidlJS', len(js), [j.split('/')[-1][:40] for j in js])
for j in js:
    if not re.search(r'Campaign|Grid|Product|Load|More|Search|Offer', j): continue
    s = requests.get('https://www.lidl.nl' + j, headers=UA, timeout=40).text
    urls = sorted(set(re.findall(r'["\'`](/[a-z]/[a-zA-Z0-9_/.-]*(?:api|search|grid|campaign|fragment|product)[a-zA-Z0-9_/.-]*)', s)))
    print('LidlJSURL', j.split('/')[-1][:40], len(s), urls[:30])
    for k in ('fetch(', 'offset', 'pageSize', 'fetchsize', 'Toon meer', 'showMore', 'loadMore'):
        i = s.find(k)
        if i >= 0: print('LidlJSCTX', k, s[max(0, i - 200):i + 250].replace('\n', ' '))
# toon-meer knop: data-attributen rond de knop
i = t.find('Toon meer')
print('LidlBTN', t[max(0, i - 3000):i].replace('\n', ' ')[-3000:])
