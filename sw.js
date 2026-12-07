// Saverr service worker: laat de app offline openen en houdt de prijsdata vers.
const VERSION = 'saverr-v19';
const SHELL = ['./', 'index.html', 'app.js', 'planner.js', 'manifest.webmanifest', 'icons/icon-192.png', 'icons/icon-512.png', 'icons/apple-touch-icon.png', 'icons/favicon.png', 'fonts/archivo.woff'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== VERSION).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  // Prijsdata en de app zelf: eerst netwerk (vers), anders de bewaarde versie (offline).
  e.respondWith(
    fetch(e.request).then(res => {
      if (res.ok) { const copy = res.clone(); caches.open(VERSION).then(c => c.put(e.request, copy)); }
      return res;
    }).catch(() => caches.match(e.request, { ignoreSearch: true }).then(r => r || caches.match('index.html')))
  );
});

// Tik op een melding: open (of focus) de app.
self.addEventListener('notificationclick', e => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: 'window' }).then(list => {
    for (const c of list) { if ('focus' in c) return c.focus(); }
    return self.clients.openWindow('./#alerts');
  }));
});

// Maandag: overzicht van je favorieten in de aanbieding, ook als de app dicht is.
// Werkt op Android (Chrome) als Saverr op het beginscherm staat; iPhone ondersteunt dit (nog) niet.
function isoWeek(d) { const t = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate())); const day = t.getUTCDay() || 7;
  t.setUTCDate(t.getUTCDate() + 4 - day); const y = new Date(Date.UTC(t.getUTCFullYear(), 0, 1));
  return t.getUTCFullYear() + '-W' + String(Math.ceil(((t - y) / 864e5 + 1) / 7)).padStart(2, '0'); }
const NAMES = { ah: 'AH', jumbo: 'Jumbo', lidl: 'Lidl', plus: 'PLUS', dirk: 'Dirk', hoogvliet: 'Hoogvliet', dekamarkt: 'DekaMarkt', spar: 'Spar', poiesz: 'Poiesz', vomar: 'Vomar', aldi: 'Aldi' };
async function weeklyCheck() {
  const c = await caches.open('saverr-state');
  const r = await c.match('state.json'); if (!r) return;
  const s = await r.json(); const wk = isoWeek(new Date());
  if (!s.notif || s.weekShown === wk || s.bgNotified === wk) return;
  const today = new Date().toISOString().slice(0, 10);
  const ok = pr => pr && (!pr[3] || pr[3] >= today);
  const hits = [];
  try {
    const p = await (await fetch('data/products.json', { cache: 'no-store' })).json();
    for (const x of p.products) if (s.favs.includes(x.id)) for (const sid of s.myStores) {
      const v = x.st[sid]; if (v && (ok(v[5]) || v[4] > v[0])) { hits.push(x.name.replace(/ \d.*$/, '') + ' bij ' + (NAMES[sid] || sid)); break; }
    }
    if (s.cfavs.length) {
      const d = await (await fetch('data/drops.json', { cache: 'no-store' })).json();
      for (const f of s.cfavs) { const si = d.stores.indexOf(f.sid); if (s.myStores.includes(f.sid) && d.rows.some(row => row[0] === si && row[4] === f.link)) hits.push(f.name); }
    }
  } catch (e) { return; }
  s.bgNotified = wk; await c.put('state.json', new Response(JSON.stringify(s), { headers: { 'content-type': 'application/json' } }));
  if (!hits.length) return;
  await self.registration.showNotification('Saverr: jouw aanbiedingen van deze week', {
    body: `${hits.length} van je favorieten ${hits.length === 1 ? 'is' : 'zijn'} in de aanbieding: ${hits.slice(0, 3).join(', ')}${hits.length > 3 ? ' en meer' : ''}.`,
    icon: 'icons/icon-192.png', badge: 'icons/icon-192.png', tag: 'saverr-week' });
}
self.addEventListener('periodicsync', e => { if (e.tag === 'saverr-week') e.waitUntil(weeklyCheck()); });
