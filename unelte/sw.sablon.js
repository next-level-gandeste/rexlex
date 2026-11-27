/* RexLex: service worker (generat automat de unelte/actualizeaza.py, nu se editează manual) */
const VERSIUNE = "__VERSIUNE__";
const CACHE = "rexlex-" + VERSIUNE;
const FISIERE = __FISIERE__;

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FISIERE)));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((chei) => Promise.all(chei.filter((k) => k.startsWith("rexlex-") && k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("message", (e) => {
  if (e.data === "activeaza") self.skipWaiting();
});

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== self.location.origin) return;
  e.respondWith(
    caches.match(req, { ignoreSearch: true }).then((r) => r || fetch(req).catch(() => caches.match("./")))
  );
});
