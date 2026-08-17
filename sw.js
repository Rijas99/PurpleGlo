const CACHE = "purpleglo-booth-v7";
const PRECACHE = [
  "./",
  "./index.html",
  "./game.html",
  "./events.html",
  "./css/booth.css",
  "./js/storage.js",
  "./js/ws.js",
  "./js/game.js",
  "./js/layout.js",
  "./js/dev-unlock.js",
  "./js/tablet-app.js",
  "./manifest.webmanifest",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) => cache.addAll(PRECACHE)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  event.respondWith(
    caches.match(event.request).then((hit) => hit || fetch(event.request))
  );
});
