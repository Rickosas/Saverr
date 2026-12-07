import re, json, asyncio
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'
def short(o, n=1500): return json.dumps(o, ensure_ascii=False, default=str)[:n]
from playwright.async_api import async_playwright

async def grab(store, url, scrolls=6, clicks=()):
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(locale='nl-NL', user_agent=UA)
        page = await ctx.new_page()
        seen = []
        async def on_resp(r):
            if 'json' in r.headers.get('content-type', ''):
                try: seen.append((r.url, r.request.method, r.request.post_data, await r.text()))
                except Exception: pass
        page.on('response', on_resp)
        try: await page.goto(url, wait_until='networkidle', timeout=60000)
        except Exception as e: print('P', store, 'goto', e)
        await page.wait_for_timeout(4000)
        for _ in range(scrolls):
            await page.mouse.wheel(0, 4000); await page.wait_for_timeout(1500)
        for sel in clicks:
            try: await page.click(sel, timeout=5000); await page.wait_for_timeout(4000)
            except Exception as e: print('P', store, 'click', sel, str(e)[:100])
        print('P', store, 'title', await page.title())
        txt = re.sub(r'\s+', ' ', await page.inner_text('body'))
        print('P', store, 'body', txt[:700])
        await b.close()
        return seen

def plus(seen):
    for u, m, pd, body in seen:
        if 'GetPromotionList' in u:
            j = json.loads(body)
            lst = j['data']['PromotionOfferList']['List']
            print('P plus listlen', len(lst), 'post', (pd or '')[:600])
            types = {}
            for it in lst:
                for k, v in it.items():
                    if isinstance(v, dict) and any(v.values()): types[k] = types.get(k, 0) + 1
            print('P plus types', types)
            n = 0
            for it in lst:
                for k, v in it.items():
                    if k != 'ProductPromotionBanner' and isinstance(v, dict) and any(v.values()) and n < 3:
                        print('P plus item', k, short(v, 2500)); n += 1

def hoog(seen):
    cats = [(u, pd, body) for u, m, pd, body in seen if '/api/catalog' in u]
    print('P hoog catalog calls', len(cats))
    for u, pd, body in cats[:6]:
        j = json.loads(body); print('P hoog call', u[:200], 'post', (pd or '')[:400], 'n', len(j.get('data') or []))
    for u, pd, body in cats[:1]:
        j = json.loads(body)
        for it in (j.get('data') or [])[:2]: print('P hoog item', short(it, 2500))

def generic(store, seen):
    for u, m, pd, body in sorted(seen, key=lambda x: -len(x[3]))[:10]:
        print('P', store, 'json', len(body), m, u[:220], '| post', (pd or '')[:200], '|', body[:600].replace('\n', ' '))

async def main():
    plus(await grab('plus', 'https://www.plus.nl/aanbiedingen'))
    hoog(await grab('hoogvliet', 'https://www.hoogvliet.com/aanbiedingen', scrolls=10))
    generic('vomar', await grab('vomar', 'https://www.vomar.nl/acties'))
    generic('spar', await grab('spar', 'https://www.spar.nl/aanbiedingen/'))
    generic('sparfolder', await grab('sparfolder', 'https://www.spar.nl/aanbiedingen/folder/'))
asyncio.run(main())
