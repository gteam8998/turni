/* Service worker: tiene in memoria l'app per aprirla subito, anche con rete scarsa.
   I dati (Firebase) passano sempre da internet; il lettore dei PDF (lib/pdfjs) resta sul telefono dopo il primo uso. */
const CACHE = "turni-2026.12.27-127";
const LIBS = "turni-libs-1";              // non cambia a ogni versione: le librerie restano
const SHELL = ["./", "firebase-config.js", "manifest.webmanifest", "icons/logo-192.png", "icons/logo-512.png"];
/* «reload»: all'installazione di una versione nuova prendo la pagina fresca da GitHub, mai una copia vecchia */
self.addEventListener("install", e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL.map(u => new Request(u, {cache: "reload"})))).then(() => self.skipWaiting())); });
self.addEventListener("activate", e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE && k !== LIBS).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET") return;
  /* librerie di Firebase (versione fissa nell'indirizzo) e font: le tengo sul telefono, così l'app si apre senza riscaricarle */
  if (u.origin !== location.origin){
    const keep = (u.hostname === "www.gstatic.com" && u.pathname.startsWith("/firebasejs/")) || u.hostname === "fonts.gstatic.com" || u.hostname === "fonts.googleapis.com";
    if (!keep) return;                                                                  // dati di Firebase, notifiche: sempre rete
    const net = c => fetch(e.request).then(r => { if (r.ok || r.type === "opaque") c.put(e.request, r.clone()); return r; });
    e.respondWith(caches.open(LIBS).then(c => c.match(e.request).then(hit => {
      if (!hit) return net(c);
      if (u.hostname === "fonts.googleapis.com") net(c).catch(() => {});                // il foglio dei font lo aggiorno dietro le quinte
      return hit;
    })));
    return;
  }
  /* solo la pagina dell'app usa la copia sul telefono: le altre pagine del sito (per esempio sorgente/) arrivano dalla rete
     e non possono mai prendere il posto dell'app */
  const home = new URL(self.registration.scope).pathname;
  if (e.request.mode === "navigate" && u.pathname !== home && u.pathname !== home + "index.html") return;
  if (e.request.mode === "navigate" || u.pathname.endsWith("firebase-config.js") || u.pathname.endsWith("manifest.webmanifest")){
    /* apro subito la copia sul telefono e intanto chiedo a GitHub quella nuova (la uso dalla volta dopo).
       Le versioni nuove arrivano comunque subito: il service worker nuovo si installa e l'app si ricarica da sola una volta. */
    const key = e.request.mode === "navigate" ? "./" : e.request;
    const net = fetch(e.request, {cache: "no-cache"}).then(r => { if (r.ok){ const c = r.clone(); return caches.open(CACHE).then(x => x.put(key, c)).then(() => r, () => r); } return r; });
    e.waitUntil(net.catch(() => {}));
    e.respondWith(caches.match(key, {ignoreSearch: true}).then(hit => hit || net).catch(() => net));
    return;
  }
  e.respondWith(caches.match(e.request).then(hit => hit || fetch(e.request).then(r => { if (r.ok){ const c = r.clone(); caches.open(CACHE).then(x => x.put(e.request, c)); } return r; })));
});

/* notifiche: «Nuovi turni caricati» e messaggi del responsabile */
self.addEventListener("push", e => {
  let d = {}; try { d = e.data ? e.data.json() : {}; } catch { d = {body: e.data ? e.data.text() : ""}; }
  e.waitUntil(Promise.all([
    self.registration.showNotification(d.title || "Turni Arese", {body: d.body || "Ci sono turni nuovi", icon: "icons/logo-192.png", badge: "icons/logo-badge-96.png", tag: d.tag || "turni-nuovi", renotify: true, data: {url: d.url || "./#me"}}),
    self.navigator && self.navigator.setAppBadge ? self.navigator.setAppBadge(1).catch(() => {}) : null
  ]));
});
self.addEventListener("notificationclick", e => {
  e.notification.close();
  const url = new URL((e.notification.data && e.notification.data.url) || "./#me", self.registration.scope).href;
  e.waitUntil(self.clients.matchAll({type: "window", includeUncontrolled: true}).then(list => {
    for (const c of list){ if (c.url.startsWith(self.registration.scope)){ c.focus(); return c.navigate ? c.navigate(url).catch(() => {}) : null; } }
    return self.clients.openWindow(url);
  }));
});
