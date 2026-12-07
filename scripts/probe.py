"""Controle van de echte beta + foto's verzamelen voor het voorbeeld (tijdelijk)."""
import asyncio, json, os, hashlib, requests, io
from playwright.async_api import async_playwright
UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        page = await (await b.new_context(user_agent=UA, viewport={'width': 390, 'height': 844})).new_page()
        await page.goto('https://rickosas.github.io/Saverr/', wait_until='networkidle', timeout=90000)
        await page.wait_for_timeout(3000)
        await page.evaluate("document.querySelector('[data-tab=browse]').click()")
        await page.wait_for_timeout(1500)
        await page.evaluate("document.querySelector('#main [data-bmode=drops]').click()")
        await page.wait_for_timeout(6000)
        st = await page.evaluate("""() => { const im=[...document.querySelectorAll('#main img')];
            return {total: im.length, loaded: im.filter(i=>i.complete && i.naturalWidth>0).length,
                    broken: im.filter(i=>i.complete && i.naturalWidth===0).map(i=>i.src).slice(0,8)} }""")
        print('P live aanbiedingen', json.dumps(st))
        await page.screenshot(path='/tmp/live.png')
        urls = await page.evaluate("""() => { const s=new Set();
            for(const r of DROPS){ const u=rowImg(r); if(u) s.add(u); }
            for(const p of PRODUCTS) for(const sid of Object.keys(p.st)){ const u=storeImg(p,sid); if(u) s.add(u); }
            return [...s]; }""")
        print('P urls', len(urls))
        await b.close()
    from PIL import Image
    os.makedirs('pimg', exist_ok=True)
    mp, ok = {}, 0
    for u in urls:
        try:
            r = requests.get(u, headers={'user-agent': UA}, timeout=20)
            if r.status_code != 200 or len(r.content) < 200: continue
            im = Image.open(io.BytesIO(r.content)).convert('RGB'); im.thumbnail((160, 160))
            name = hashlib.md5(u.encode()).hexdigest()[:12] + '.jpg'
            im.save('pimg/' + name, 'JPEG', quality=72); mp[u] = name; ok += 1
        except Exception:
            pass
    json.dump(mp, open('pimg/map.json', 'w'))
    print('P fotos', ok, 'van', len(urls))
asyncio.run(main())
