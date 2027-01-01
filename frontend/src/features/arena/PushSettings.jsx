import { useEffect, useState } from 'react'
import { BellRing, Check, LoaderCircle, Send } from 'lucide-react'
import api from '../../api/client'
import {
  getBrowserPushSubscription,
  subscribeBrowserPush,
  supportsPushNotifications,
  unsubscribeBrowserPush,
} from './pushNotifications'

const preferenceOptions = [
  { key: 'friend_requests', label: 'Solicitudes y amistades' },
  { key: 'battle_invites', label: 'Invitaciones a retos' },
  { key: 'arena_activity', label: 'Actividad de las Arenas' },
]

function responseError(error, fallback) {
  return error.response?.data?.error?.message || error.message || fallback
}

export function PushSettings({ compact = false, onDismiss }) {
  const [status, setStatus] = useState(null)
  const [isSubscribed, setIsSubscribed] = useState(false)
  const [isLoading, setIsLoading] = useState(true)
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')

  useEffect(() => {
    let active = true
    Promise.all([
      api.get('/arena/push/status'),
      getBrowserPushSubscription(),
    ])
      .then(([response, subscription]) => {
        if (!active) return
        setStatus(response.data)
        setIsSubscribed(Boolean(subscription))
      })
      .catch((requestError) => {
        if (active) setError(responseError(requestError, 'No se pudo cargar la configuración Push.'))
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  async function togglePush(enabled) {
    setError('')
    setFeedback('')
    setIsSaving(true)
    try {
      if (enabled) {
        if (!status?.configured) {
          throw new Error('Las notificaciones Push todavía no están configuradas en el servidor.')
        }
        if (!supportsPushNotifications()) {
          throw new Error('Este navegador no admite notificaciones Push.')
        }
        const subscription = await subscribeBrowserPush(status.public_key)
        await api.post('/arena/push/subscribe', {
          ...subscription.toJSON(),
          user_agent: navigator.userAgent,
        })
        const { data } = await api.patch('/arena/push/preferences', { enabled: true })
        setStatus(data)
        setIsSubscribed(true)
        setFeedback('Las notificaciones Push están activas en este dispositivo.')
      } else {
        const subscription = await getBrowserPushSubscription()
        if (subscription) {
          await api.post('/arena/push/unsubscribe', { endpoint: subscription.endpoint })
          await unsubscribeBrowserPush()
        }
        const { data } = await api.patch('/arena/push/preferences', { enabled: false })
        setStatus(data)
        setIsSubscribed(false)
        setFeedback('Las notificaciones Push se desactivaron en este dispositivo.')
      }
    } catch (requestError) {
      setError(responseError(requestError, 'No se pudo actualizar la configuración Push.'))
    } finally {
      setIsSaving(false)
    }
  }

  async function updatePreference(key, value) {
    setError('')
    setFeedback('')
    try {
      const { data } = await api.patch('/arena/push/preferences', { [key]: value })
      setStatus(data)
    } catch (requestError) {
      setError(responseError(requestError, 'No se pudo guardar esta preferencia.'))
    }
  }

  async function sendTest() {
    setError('')
    setFeedback('')
    setIsSaving(true)
    try {
      const { data } = await api.post('/arena/push/test')
      setFeedback(data.message)
    } catch (requestError) {
      setError(responseError(requestError, 'No se pudo enviar la notificación de prueba.'))
    } finally {
      setIsSaving(false)
    }
  }

  const enabled = Boolean(status?.preferences?.enabled && isSubscribed)

  if (compact) {
    if (
      isLoading
      || isSubscribed
      || !status?.configured
      || !supportsPushNotifications()
    ) {
      return null
    }

    return (
      <aside className="arena-push-banner" aria-label="Notificaciones del dispositivo">
        <BellRing size={16} aria-hidden="true" />
        <p>Recibe alertas importantes en tu dispositivo.</p>
        <button
          type="button"
          className="arena-push-banner-enable"
          disabled={isSaving}
          onClick={() => togglePush(true)}
        >
          {isSaving ? <LoaderCircle size={14} className="arena-push-spinner" /> : null}
          Activar
        </button>
        <button
          type="button"
          className="arena-push-banner-dismiss"
          aria-label="Ocultar aviso de notificaciones"
          onClick={onDismiss}
        >
          ×
        </button>
        {error && <span className="arena-push-banner-error" role="alert">{error}</span>}
      </aside>
    )
  }

  return (
    <section className="arena-push-settings" aria-labelledby="push-settings-heading">
      <header className="arena-push-settings-heading">
        <span className="arena-push-settings-icon"><BellRing size={19} /></span>
        <div>
          <p className="arena-kicker">Avisos en tu dispositivo</p>
          <h2 id="push-settings-heading">Notificaciones Push</h2>
        </div>
        {isLoading ? (
          <LoaderCircle className="arena-push-spinner" size={18} aria-label="Cargando" />
        ) : (
          <label className="arena-push-toggle">
            <span className="sr-only">Activar notificaciones Push</span>
            <input
              type="checkbox"
              aria-label="Activar notificaciones Push"
              checked={enabled}
              disabled={isSaving || !status?.configured}
              onChange={(event) => togglePush(event.target.checked)}
            />
            <span aria-hidden="true" />
          </label>
        )}
      </header>
      <p className="arena-push-description">
        Recibe avisos importantes aunque RetoFit PE esté cerrado. Tus notificaciones dentro de la app siguen activas.
      </p>
      {!status?.configured && !isLoading && (
        <p className="arena-push-hint">El servidor todavía no tiene claves VAPID configuradas.</p>
      )}
      {status?.configured && (
        <>
          <div className="arena-push-preferences">
            {preferenceOptions.map(({ key, label }) => (
              <label key={key}>
                <input
                  type="checkbox"
                  checked={Boolean(status.preferences[key])}
                  disabled={!enabled || isSaving}
                  onChange={(event) => updatePreference(key, event.target.checked)}
                />
                <span>{label}</span>
              </label>
            ))}
          </div>
          <button
            type="button"
            className="arena-secondary-button arena-push-test-button"
            disabled={!enabled || isSaving}
            onClick={sendTest}
          >
            {isSaving ? <LoaderCircle size={15} className="arena-push-spinner" /> : <Send size={15} />}
            Enviar prueba
          </button>
        </>
      )}
      {feedback && <p className="arena-push-feedback" role="status"><Check size={14} />{feedback}</p>}
      {error && <p className="arena-error" role="alert">{error}</p>}
    </section>
  )
}
