function base64UrlToBytes(base64Url) {
  const padding = '='.repeat((4 - (base64Url.length % 4)) % 4)
  const base64 = `${base64Url}${padding}`.replace(/-/g, '+').replace(/_/g, '/')
  const raw = window.atob(base64)
  return Uint8Array.from(raw, (character) => character.charCodeAt(0))
}

export function supportsPushNotifications() {
  return (
    'serviceWorker' in navigator
    && 'PushManager' in window
    && 'Notification' in window
  )
}

export async function getBrowserPushSubscription() {
  if (!supportsPushNotifications()) return null
  const registration = await navigator.serviceWorker.ready
  return registration.pushManager.getSubscription()
}

export async function subscribeBrowserPush(publicKey) {
  if (!supportsPushNotifications()) {
    throw new Error('Este navegador no admite notificaciones Push.')
  }
  if (Notification.permission === 'denied') {
    throw new Error('El permiso de notificaciones está bloqueado en el navegador.')
  }
  if (Notification.permission !== 'granted') {
    const permission = await Notification.requestPermission()
    if (permission !== 'granted') {
      throw new Error('No se concedió el permiso para enviar notificaciones.')
    }
  }

  const registration = await navigator.serviceWorker.ready
  const currentSubscription = await registration.pushManager.getSubscription()
  return currentSubscription || registration.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: base64UrlToBytes(publicKey),
  })
}

export async function unsubscribeBrowserPush() {
  const subscription = await getBrowserPushSubscription()
  if (subscription) await subscription.unsubscribe()
  return subscription
}
