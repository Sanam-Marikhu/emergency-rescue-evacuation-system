const CACHE_NAME = "rescueconnect-static-v7";

const OFFLINE_PAGE = "/static/accounts/offline.html";

const PUBLIC_REPORT_PAGE = "/report-emergency/";

const STATIC_ASSETS = [
    "/static/accounts/offline.html",
    "/static/accounts/manifest.json",

    "/static/accounts/css/style.css",
    "/static/accounts/css/incident_report.css",
    "/static/accounts/css/public_report.css",

    "/static/accounts/js/auth.js",
    "/static/accounts/js/theme.js",
    "/static/accounts/js/incident-media.js",
    "/static/accounts/js/public-offline-reports.js",
    "/static/accounts/js/offline-reports.js",

    "/static/accounts/icons/icon-192.png",
    "/static/accounts/icons/icon-512.png"
];

// Pre-cache essential resources.
self.addEventListener("install", (event) => {
    event.waitUntil(
        (async () => {
            const cache = await caches.open(CACHE_NAME);

            await Promise.all(
                STATIC_ASSETS.map(async (asset) => {
                    try {
                        const response = await fetch(asset, {
                            cache: "reload"
                        });

                        if (response.ok) {
                            await cache.put(asset, response);
                        }
                    } catch (error) {
                        console.warn(
                            "Could not pre-cache:",
                            asset,
                            error
                        );
                    }
                })
            );

            await self.skipWaiting();
        })()
    );
});

// Remove outdated application caches.
self.addEventListener("activate", (event) => {
    event.waitUntil(
        (async () => {
            const cacheNames = await caches.keys();

            await Promise.all(
                cacheNames
                    .filter(
                        (name) =>
                            name.startsWith("rescueconnect-static-") &&
                            name !== CACHE_NAME
                    )
                    .map((name) => caches.delete(name))
            );

            await self.clients.claim();
        })()
    );
});

// Return the cached offline fallback page.
async function getOfflinePage() {
    const cachedPage = await caches.match(OFFLINE_PAGE);

    if (cachedPage) {
        return cachedPage;
    }

    return new Response(
        "RescueConnect is currently unavailable offline.",
        {
            status: 503,
            statusText: "Service Unavailable",
            headers: {
                "Content-Type": "text/plain"
            }
        }
    );
}

// Handle network-first requests for static resources.
async function handleStaticRequest(request) {
    const cache = await caches.open(CACHE_NAME);

    try {
        const response = await fetch(request);

        if (response.ok && response.type === "basic") {
            await cache.put(request, response.clone());
        }

        return response;

    } catch (error) {
        const cachedResponse = await cache.match(request);

        if (cachedResponse) {
            return cachedResponse;
        }

        return new Response(
            "Resource unavailable offline.",
            {
                status: 503,
                statusText: "Service Unavailable"
            }
        );
    }
}

// Handle the public emergency-reporting page.
async function handlePublicReportPage(request) {
    const cache = await caches.open(CACHE_NAME);

    try {
        const response = await fetch(request);

        if (response.ok && response.type === "basic") {
            await cache.put(
                PUBLIC_REPORT_PAGE,
                response.clone()
            );
        }

        return response;

    } catch (error) {
        const cachedPage = await cache.match(
            PUBLIC_REPORT_PAGE
        );

        if (cachedPage) {
            return cachedPage;
        }

        return getOfflinePage();
    }
}

// Handle offline navigation without caching private pages.
self.addEventListener("fetch", (event) => {
    const request = event.request;
    const url = new URL(request.url);

    // Only handle same-origin GET requests.
    if (
        request.method !== "GET" ||
        url.origin !== self.location.origin
    ) {
        return;
    }

    // Static resources.
    if (url.pathname.startsWith("/static/")) {
        event.respondWith(
            handleStaticRequest(request)
        );
        return;
    }

    // Public emergency-reporting page.
    if (
        request.mode === "navigate" &&
        (
            url.pathname === "/report-emergency/" ||
            url.pathname === "/report-emergency"
        )
    ) {
        event.respondWith(
            handlePublicReportPage(request)
        );
        return;
    }

    // Other pages: network only, with a generic offline fallback.
    if (request.mode === "navigate") {
        event.respondWith(
            fetch(request).catch(() => getOfflinePage())
        );
    }
});
