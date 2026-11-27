/* RexLex: service worker (generat automat de unelte/actualizeaza.py, nu se editează manual) */
const VERSIUNE = "3e683a08d4";
const CACHE = "rexlex-" + VERSIUNE;
const FISIERE = [
  "./",
  "app.js",
  "date/catalog.json",
  "date/dec-pesc-512-2014.json",
  "date/legea-590-2003.json",
  "date/opanaf-405-2025.json",
  "date/oug-135-2024.json",
  "date/oug-202-2008.json",
  "date/reg-ue-269-2014.json",
  "date/reg-ue-833-2014.json",
  "date/statutul-roma.json",
  "date/viena-1961.json",
  "date/viena-1963.json",
  "date/viena-1969.json",
  "img/apple-touch-icon.png",
  "img/favicon.png",
  "img/icon-192.png",
  "img/icon-maskable-512.png",
  "img/logo-512.png",
  "img/logo-antet.png",
  "index.html",
  "manifest.webmanifest",
  "style.css"
];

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
