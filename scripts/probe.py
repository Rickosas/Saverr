"""Waarom laden de productfoto's niet in de browser? (tijdelijk)"""
import asyncio, json, collections
from playwright.async_api import async_playwright
UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'

async def main():
    async with async_playwright() as p:
        for engine in ('chromium', 'webkit'):
            b = await getattr(p, engine).launch()
            page = await (await b.new_context(user_agent=UA, viewport={'width': 390, 'height': 844})).new_page()
            res = collections.defaultdict(list)
            def host(u): return u.split('/')[2]
            page.on('response', lambda r: res[host(r.url)].append(r.status) if r.request.resource_type == 'image' else None)
            page.on('requestfailed', lambda r: res[host(r.url)].append('FAIL ' + (r.failure or '')[:60]) if r.request.resource_type == 'image' else None)
            await page.goto('https://rickosas.github.io/Saverr/', wait_until='networkidle', timeout=90000)
            await page.wait_for_timeout(2500)
            await page.evaluate("document.querySelector('[data-tab=browse]').click()")
            await page.wait_for_timeout(1000)
            await page.evaluate("document.querySelector('#main [data-bmode=drops]').click()")
            await page.wait_for_timeout(5000)
            for sid in ('jumbo', 'dirk', 'plus', 'hoogvliet', 'dekamarkt', 'poiesz'):
                await page.evaluate(f"dropFilter='{sid}'; render()")
                await page.wait_for_timeout(6000)
            for h, v in res.items(): print('P', engine, h, collections.Counter(map(str, v)).most_common(4))
            one = await page.evaluate("(() => { const r=DROPS.find(x=>DROPS_SRC.stores[x[0]]==='ah' && x[7]); return rowImg(r); })()")
            print('P', engine, 'voorbeeld', one)
            await b.close()

asyncio.run(main())
