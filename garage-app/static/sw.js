// Service worker: lets phones install the Garage as an app and shows notifications.
// Always asks the Garage first; only falls back to the saved page when offline.
const CACHE = "garage-v4";
self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(["/", "/medals.js", "/icon.svg", "/logo-beside.svg", "/logo-under.svg"])));
  self.skipWaiting();
});
self.addEventListener("activate", (e) => e.waitUntil(caches.keys()
  .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.pathname.startsWith("/api/") || u.pathname.startsWith("/photos/") || u.pathname.startsWith("/pi-files")) return;
  e.respondWith(fetch(e.request).catch(() => caches.match(e.request).then((r) => r || caches.match("/"))));
});
// A push only says "wake up". What to show comes from the Garage itself.
self.addEventListener("push", (e) => e.waitUntil(fetch("/api/push-text", { credentials: "same-origin" })
  .then((r) => (r.ok ? r.json() : Promise.reject())).catch(() => ({ text: "Something new in the Garage", link: "#feed" }))
  .then((d) => self.registration.showNotification("Pit Brain Garage", { body: d.text, icon: "/icon-192.png", tag: d.link, data: d.link }))));
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const url = "/" + (e.notification.data || "#feed");
  e.waitUntil(self.clients.matchAll({ type: "window" }).then((list) => {
    const open = list.find((c) => "navigate" in c);
    return open ? open.focus().then((c) => c.navigate(url)) : self.clients.openWindow(url);
  }));
});
