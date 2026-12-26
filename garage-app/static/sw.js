// Service worker: opens the app from the phone, so it starts fast on a slow line, and shows notifications.
// Only the app itself is kept (page, logos, medal art, fonts). Runs, posts, messages and photos always come from the Garage.
const CACHE = "garage-v5"; // change this number only when sw.js itself changes how it stores things
const FILES = ["/medals.js", "/icon.svg", "/logo-beside.svg", "/logo-under.svg"];
const OURS = "<title>Pit Brain Garage</title>";
const get = (url) => fetch(url, { headers: { "ngrok-skip-browser-warning": "1" }, credentials: "same-origin", cache: "no-cache" });

// Keeps the newest page. Never keeps a tunnel's warning or error page in its place.
async function newest(c, old) {
  const r = await get("/");
  const text = await r.clone().text();
  if (!r.ok || !text.includes(OURS)) throw new Error("not the Garage");
  let changed = !old || (await old.text()) !== text;
  for (const f of changed ? FILES : ["/medals.js"]) {
    const a = await get(f);
    if (!a.ok || /html/.test(a.headers.get("Content-Type"))) throw new Error("not the Garage");
    const had = await c.match(f), body = await a.clone().text();
    if (had && (await had.text()) !== body) changed = true;
    await c.put(f, a);
  }
  await c.put("/", r.clone());
  if (old && changed) {
    await new Promise((done) => setTimeout(done, 1000)); // give the page time to start listening
    for (const w of await self.clients.matchAll({ type: "window", includeUncontrolled: true })) w.postMessage("new-version");
  }
  return r;
}
async function page(e) {
  const c = await caches.open(CACHE), old = await c.match("/");
  if (!old) return newest(c, null).catch(() => fetch(e.request));
  e.waitUntil(newest(c, old.clone()).catch(() => {}));
  return old;
}
async function kept(url, load) {
  const c = await caches.open(CACHE), had = await c.match(url);
  if (had) return had;
  const r = await load();
  if (r.ok) await c.put(url, r.clone());
  return r;
}

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => newest(c, null)));
  self.skipWaiting();
});
self.addEventListener("activate", (e) => e.waitUntil(caches.keys()
  .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET") return;
  if (/^fonts\.(googleapis|gstatic)\.com$/.test(u.hostname)) return e.respondWith(kept(u.href, () => fetch(u.href, { mode: "cors", credentials: "omit" })));
  if (u.origin !== location.origin) return;
  if (e.request.mode === "navigate") {
    if (u.pathname === "/" || u.pathname.startsWith("/join/")) e.respondWith(page(e));
  } else if (FILES.includes(u.pathname)) e.respondWith(kept(u.pathname, () => get(u.pathname)));
  else if (u.pathname.startsWith("/photos/")) e.respondWith(fetch(u.href, { headers: { "ngrok-skip-browser-warning": "1" }, credentials: "same-origin" }));
});
// A push only says "wake up". What to show comes from the Garage itself.
self.addEventListener("push", (e) => e.waitUntil(get("/api/push-text")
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
