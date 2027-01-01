import { useCallback, useEffect, useState } from 'react'
import { Bell, CheckCheck, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import api from '../api/client'
import { useAuth } from '../auth/useAuth'
import { PushSettings } from '../features/arena/PushSettings'

const arenaNotificationKinds = new Set([
  'CHALLENGE_INVITE',
  'ARENA_STARTED',
  'ARENA_NUDGE',
  'ARENA_OVERTAKE',
  'ARENA_FINISHED',
])

function requestError(error, fallback) {
  return error.response?.data?.error?.message || fallback
}

export function NotificationBell() {
  const { isAuthenticated } = useAuth()
  const [unreadCount, setUnreadCount] = useState(0)
  const [items, setItems] = useState([])
  const [isOpen, setIsOpen] = useState(false)
  const [isPushSettingsOpen, setIsPushSettingsOpen] = useState(false)
  const [error, setError] = useState('')

  const refreshNotifications = useCallback(async () => {
    if (!isAuthenticated) return
    try {
      const { data } = await api.get('/arena/notifications')
      setUnreadCount(data.unread_count ?? 0)
      setItems(Array.isArray(data.items) ? data.items : [])
      setError('')
    } catch (requestErrorValue) {
      setError(requestError(requestErrorValue, 'No se pudieron cargar las notificaciones.'))
    }
  }, [isAuthenticated])

  useEffect(() => {
    if (!isAuthenticated) return undefined

    function refreshWhenVisible() {
      if (document.visibilityState === 'visible') void refreshNotifications()
    }

    refreshWhenVisible()
    const timerId = window.setInterval(refreshWhenVisible, 30_000)
    document.addEventListener('visibilitychange', refreshWhenVisible)
    return () => {
      window.clearInterval(timerId)
      document.removeEventListener('visibilitychange', refreshWhenVisible)
    }
  }, [isAuthenticated, refreshNotifications])

  async function markAsRead(notificationId) {
    try {
      await api.post(`/arena/notifications/${notificationId}/read`)
      await refreshNotifications()
    } catch (requestErrorValue) {
      setError(requestError(requestErrorValue, 'No se pudo actualizar la notificación.'))
    }
  }

  async function markAllAsRead() {
    try {
      await api.post('/arena/notifications/read-all')
      await refreshNotifications()
    } catch (requestErrorValue) {
      setError(requestError(requestErrorValue, 'No se pudieron marcar como leídas.'))
    }
  }

  if (!isAuthenticated) return null

  return (
    <div className="notification-bell-anchor">
      <button
        type="button"
        className="notification-bell-button"
        aria-label={unreadCount > 0
          ? `Notificaciones, ${unreadCount} sin leer`
          : 'Notificaciones'}
        aria-expanded={isOpen}
        aria-controls="notification-popover"
        onClick={() => {
          setIsOpen((open) => !open)
          if (!isOpen) void refreshNotifications()
        }}
      >
        <Bell size={18} />
        {unreadCount > 0 && (
          <span className="notification-badge" aria-hidden="true">
            {unreadCount > 99 ? '99+' : unreadCount}
          </span>
        )}
      </button>
      {isOpen && (
        <section
          id="notification-popover"
          className="notification-popover"
          role="dialog"
          aria-label="Centro de notificaciones"
        >
          <header className="notification-popover-header">
            <div className="flex min-w-0 flex-col gap-1">
              <h2>Notificaciones</h2>
              <p>{unreadCount} sin leer</p>
            </div>
            <div className="flex items-center gap-1">
              <button
                type="button"
                className="notification-panel-action"
                aria-label="Marcar todas como leídas"
                onClick={markAllAsRead}
                disabled={unreadCount === 0}
              >
                <CheckCheck size={16} />
              </button>
              <button
                type="button"
                className="notification-panel-action"
                aria-label="Cerrar notificaciones"
                onClick={() => setIsOpen(false)}
              >
                <X size={16} />
              </button>
            </div>
          </header>
          {error && <p className="notification-error" role="alert">{error}</p>}
          <Link
            className="notification-friends-link"
            to="/arena?tab=friends"
            onClick={() => setIsOpen(false)}
          >
            Ver solicitudes de amistad
          </Link>
          {items.length === 0 ? (
            <p className="notification-empty">Todavía no tienes notificaciones.</p>
          ) : (
            <ul className="notification-list">
              {items.map((item) => {
                const battleUrl = arenaNotificationKinds.has(item.kind)
                  ? item.payload?.arena_id
                    ? `/arena?battle=${encodeURIComponent(item.payload.arena_id)}`
                    : '/arena'
                  : null
                return (
                  <li key={item.id} className={item.is_read ? '' : 'notification-unread'}>
                    <div className="notification-copy">
                      <p className="notification-title">
                        {battleUrl ? (
                          <Link
                            to={battleUrl}
                            onClick={() => {
                              setIsOpen(false)
                              if (!item.is_read) void markAsRead(item.id)
                            }}
                          >
                            {item.title}
                          </Link>
                        ) : item.title}
                      </p>
                      <p className="notification-body">{item.body}</p>
                      <time dateTime={item.created_at}>
                        {new Intl.DateTimeFormat('es-PE', {
                          dateStyle: 'medium',
                          timeStyle: 'short',
                        }).format(new Date(item.created_at))}
                      </time>
                    </div>
                    {!item.is_read && (
                      <button
                        type="button"
                        className="notification-read-button"
                        aria-label={`Marcar como leída: ${item.title}`}
                        onClick={() => markAsRead(item.id)}
                      >
                        Leída
                      </button>
                    )}
                  </li>
                )
              })}
            </ul>
          )}
          <details
            className="notification-push-config"
            onToggle={(event) => setIsPushSettingsOpen(event.currentTarget.open)}
          >
            <summary>Configurar alertas</summary>
            {isPushSettingsOpen && <PushSettings />}
          </details>
        </section>
      )}
    </div>
  )
}
