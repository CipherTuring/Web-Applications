// Service worker: guarda la "cáscara" estática para abrir la app sin conexión.
// La API (/api) va siempre a la red: los datos de bienestar no se cachean.
const CACHE = "bienestar-yt-v1";
const SHELL = [
  "/", "/index.html", "/app.html", "/intake.html", "/checkin.html", "/game.html",
  "/cards.html", "/crisis.html", "/profile.html", "/professional.html", "/admin.html",
  "/css/styles.css", "/vendor/chart.umd.min.js", "/icons/icon.svg", "/manifest.webmanifest",
  "/js/api.js", "/js/login.js", "/js/home.js", "/js/charts.js", "/js/dashboard-view.js",
  "/js/intake.js", "/js/checkin.js", "/js/game.js", "/js/cards.js", "/js/crisis.js",
  "/js/profile.js", "/js/professional.js", "/js/admin.js",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== location.origin) return;
  if (url.pathname.startsWith("/api/")) return; // red directa, sin caché

  // Red primero (así se ven los cambios al instante); caché si no hay conexión.
  event.respondWith(
    fetch(event.request)
      .then((res) => {
        const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(event.request, copy));
        return res;
      })
      .catch(() => caches.match(event.request).then((r) => r || caches.match("/crisis.html"))),
  );
});
