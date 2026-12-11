
const CACHE_NAME = "rescueconnect-static-v3";

// Activate the service worker immediately.
self.addEventListener("install", (event) => {
    self.skipWaiting();
});

// Remove outdated caches and take control of open pages.
self.addEventListener("activate", (event) => {
    event.waitUntil(
        caches.keys().then((cacheNames) => {
            return Promise.all(
                cacheNames
                    .filter(
                        (name) =>
                            name.startsWith("rescueconnect-static-") &&
                            name !== CACHE_NAME
                    )
                    .map((name) => caches.delete(name))
            );
        }).then(() => self.clients.claim())
    );
});

// Network-first strategy for static resources.
self.addEventListener("fetch", (event) => {
    const request = event.request;
    const url = new URL(request.url);

    if (
        request.method !== "GET" ||
        url.origin !== self.location.origin ||
        !url.pathname.startsWith("/static/")
    ) {
        return;
    }

    event.respondWith(
        fetch(request)
            .then((networkResponse) => {
                if (networkResponse.ok) {
                    const responseToCache = networkResponse.clone();

                    caches.open(CACHE_NAME).then((cache) => {
                        cache.put(request, responseToCache);
                    });
                }

                return networkResponse;
            })
            .catch(async () => {
                const cachedResponse = await caches.match(request);

                if (cachedResponse) {
                    return cachedResponse;
                }

                return new Response("Resource unavailable offline.", {
                    status: 503,
                    statusText: "Service Unavailable"
                });
            })
    );
});
