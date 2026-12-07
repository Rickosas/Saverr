import requests, re, json, html, asyncio, collections
UA = {'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36', 'accept-language': 'nl-NL,nl;q=0.9'}
def short(o, n=1200): return json.dumps(o, ensure_ascii=False, default=str)[:n]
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


# ---------- VOMAR
t = requests.get('https://www.vomar.nl/acties', headers=UA, timeout=40).text
root = nuxt_payload(t)
keys = collections.Counter()
def allk(o, d=0):
    if d > 40: return
    if isinstance(o, dict):
        for k, v in o.items(): keys[k] += 1; allk(v, d + 1)
    elif isinstance(o, list):
        for v in o: allk(v, d + 1)
allk(root)
print('P vomar keys', keys.most_common(80))
cands = walk(root, lambda d: any(k in d for k in ('price', 'offerPrice', 'discountPrice', 'promotionPrice')) and any(k in d for k in ('title', 'name', 'description')), [])
print('P vomar cands', len(cands))
for c in cands[:3]: print('P vomar ex', short(c, 1500))
# ---------- SPAR
t = requests.get('https://www.spar.nl/aanbiedingen/', headers=UA, timeout=40).text
i = t.find('aanbieding', t.find('<main'))
for m in list(re.finditer(r'aanbieding', t))[5:8]:
    print('P spar ctx', re.sub(r'\s+', ' ', t[max(0, m.start() - 700):m.start() + 500])[:1200])
print('P spar links', sorted(set(re.findall(r'href="(/[^"]*aanbieding[^"]*)"', t)))[:30])
for s in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S): print('P spar ld', s[:600].replace('\n', ' '))
# ---------- PLUS en Hoogvliet met een echte browser
from playwright.async_api import async_playwright
async def grab(store, url):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(locale='nl-NL', user_agent=UA['user-agent'])
        page = await ctx.new_page()
        seen = []
        async def on_resp(r):
            ct = r.headers.get('content-type', '')
            if 'json' in ct:
                try:
                    body = await r.text()
                    seen.append((r.url, len(body), body[:500].replace('\n', ' ')))
                except Exception: pass
        page.on('response', on_resp)
        try:
            await page.goto(url, wait_until='networkidle', timeout=60000)
        except Exception as e: print('P', store, 'goto', e)
        await page.wait_for_timeout(5000)
        for _ in range(4):
            await page.mouse.wheel(0, 3000); await page.wait_for_timeout(1500)
        txt = await page.inner_text('body')
        print('P', store, 'title', await page.title(), 'bodylen', len(txt))
        print('P', store, 'body', re.sub(r'\s+', ' ', txt)[:1500])
        big = sorted(seen, key=lambda x: -x[1])[:12]
        for u, n, s in big: print('P', store, 'json', n, u[:200], '|', s[:400])
        await b.close()
asyncio.run(grab('plus', 'https://www.plus.nl/aanbiedingen'))
asyncio.run(grab('hoogvliet', 'https://www.hoogvliet.com/aanbiedingen'))
