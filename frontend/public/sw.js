const CACHE_NAME = 'retofit-pe-shell-v1'
const APP_SHELL_URL = '/'

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.add(APP_SHELL_URL))
      .then(() => self.skipWaiting()),
  )
})

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys
        .filter((key) => key !== CACHE_NAME)
        .map((key) => caches.delete(key))))
      .then(() => self.clients.claim()),
  )
})

self.addEventListener('fetch', (event) => {
  const { request } = event
  const requestUrl = new URL(request.url)

  if (request.method !== 'GET' || requestUrl.origin !== self.location.origin) return
  if (requestUrl.pathname === '/api' || requestUrl.pathname.startsWith('/api/')) return

  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then(async (response) => {
          if (response.ok) {
            const copy = response.clone()
            await caches.open(CACHE_NAME).then((cache) => cache.put(APP_SHELL_URL, copy))
          }
          return response
        })
        .catch(async () => (
          await caches.match(APP_SHELL_URL)
          || Response.error()
        )),
    )
    return
  }

  if (
    requestUrl.pathname.startsWith('/assets/')
    || requestUrl.pathname.startsWith('/icons/')
    || requestUrl.pathname === '/manifest.webmanifest'
  ) {
    event.respondWith(
      caches.match(request).then((cachedResponse) => {
        if (cachedResponse) return cachedResponse
        return fetch(request).then(async (response) => {
          if (response.ok) {
            const copy = response.clone()
            await caches.open(CACHE_NAME).then((cache) => cache.put(request, copy))
          }
          return response
        })
      }),
    )
  }
})

self.addEventListener('push', (event) => {
  let payload = {}
  try {
    const parsedPayload = event.data ? event.data.json() : {}
    payload = parsedPayload && typeof parsedPayload === 'object' ? parsedPayload : {}
  } catch {
    payload = { body: event.data?.text() || '' }
  }

  const title = payload.title || 'RetoFit PE'
  const notificationOptions = {
    body: payload.body || 'Tienes una novedad en tu Arena.',
    icon: '/icons/icon-192.png',
    badge: '/icons/icon-192.png',
    tag: payload.tag || 'retofit-notification',
    data: { url: payload.url || '/arena' },
  }
  event.waitUntil(self.registration.showNotification(title, notificationOptions))
})

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  const requestedUrl = event.notification.data?.url || '/arena'
  let targetUrl = new URL('/arena', self.location.origin).href
  try {
    const destination = new URL(requestedUrl, self.location.origin)
    if (destination.origin === self.location.origin) targetUrl = destination.href
  } catch {
    console.warn('Se ignoró una URL inválida en una notificación Push.')
  }

  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true })
      .then(async (clients) => {
        const existingClient = clients.find((client) => (
          new URL(client.url).origin === self.location.origin
        ))
        if (existingClient) {
          try {
            if (typeof existingClient.navigate === 'function') {
              await existingClient.navigate(targetUrl)
            }
            await existingClient.focus()
            return
          } catch {
            console.warn('No se pudo enfocar la ventana existente de RetoFit PE.')
          }
        }
        await self.clients.openWindow(targetUrl)
      }),
  )
})
