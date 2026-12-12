// 离线缓存（PWA）。
// - 页面（index.html）：网络优先。有网时每次都向服务器确认最新版本（内容没变时服务器只回 304，很省流量），
//   网络慢（超过 4 秒）或没网时才用本机缓存。这样发布新版后，重新打开即是新版本。
// - 其他资源（图标、manifest）：缓存优先，后台更新。
// - 所有网络请求都跳过浏览器 HTTP 缓存（GitHub Pages 默认缓存 10 分钟，会让“新缓存”里存进旧页面）。
// 修改了页面或缓存清单时把 VERSION 加一（与页面上显示的版本号保持一致）。
const VERSION = 'posture-v8';
const ASSETS = [
  './',
  './index.html',
  './manifest.webmanifest',
  './icons/icon-180.png',
  './icons/icon-192.png',
  './icons/icon-512.png',
  './icons/icon-maskable-512.png',
];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION)
    .then(c => c.addAll(ASSETS.map(u => new Request(u, {cache: 'reload'}))))
    .then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== VERSION).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

const isPage = req => req.mode === 'navigate' || /\/(index\.html)?$/.test(new URL(req.url).pathname);

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET' || new URL(req.url).origin !== location.origin) return;
  e.respondWith(caches.open(VERSION).then(async cache => {
    const fresh = fetch(req.url, {cache: 'no-cache', credentials: 'same-origin'})
      .then(res => { if (res.ok) cache.put(req, res.clone()); return res; }).catch(() => null);
    const hit = await cache.match(req, {ignoreSearch: true});
    if (isPage(req)) {
      // 网络优先：4 秒内拿到就用最新的，否则先用缓存（后台继续更新，下次打开生效）
      const res = await Promise.race([fresh, new Promise(r => setTimeout(() => r(null), 4000))]);
      if (res && res.ok) return res;
      e.waitUntil(fresh);
      return hit || (await cache.match('./index.html')) || res || new Response('离线且未缓存', {status: 503});
    }
    if (hit) { e.waitUntil(fresh); return hit; }
    return (await fresh) || new Response('离线且未缓存', {status: 503});
  }));
});
