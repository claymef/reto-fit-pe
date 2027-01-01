import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../../api/client'
import { PushSettings } from './PushSettings'

const { pushSupport } = vi.hoisted(() => ({ pushSupport: { supported: true } }))

vi.mock('../../api/client', () => ({
  default: { get: vi.fn(), post: vi.fn(), patch: vi.fn() },
}))

vi.mock('./pushNotifications', () => ({
  getBrowserPushSubscription: vi.fn(),
  subscribeBrowserPush: vi.fn(),
  supportsPushNotifications: () => pushSupport.supported,
  unsubscribeBrowserPush: vi.fn(),
}))

import {
  getBrowserPushSubscription,
  subscribeBrowserPush,
} from './pushNotifications'

describe('PushSettings', () => {
  let pushStatus

  beforeEach(() => {
    vi.clearAllMocks()
    pushSupport.supported = true
    pushStatus = {
      configured: true,
      public_key: 'public-vapid-key',
      subscription_count: 0,
      preferences: {
        enabled: false,
        friend_requests: true,
        battle_invites: true,
        arena_activity: true,
      },
    }
    api.get.mockResolvedValue({ data: pushStatus })
    api.patch.mockImplementation((_path, changes) => {
      pushStatus = {
        ...pushStatus,
        preferences: { ...pushStatus.preferences, ...changes },
      }
      return Promise.resolve({ data: pushStatus })
    })
    api.post.mockResolvedValue({ data: { message: 'La notificación de prueba se envió.', sent: 1 } })
    getBrowserPushSubscription.mockResolvedValue(null)
    subscribeBrowserPush.mockResolvedValue({
      toJSON: () => ({
        endpoint: 'https://fcm.googleapis.com/fcm/send/subscription',
        keys: { p256dh: 'public-key', auth: 'auth-key' },
      }),
    })
  })

  it('subscribes, updates event preferences, and sends a test push', async () => {
    render(<PushSettings />)
    await screen.findByRole('heading', { name: 'Notificaciones Push' })

    fireEvent.click(screen.getByRole('checkbox', { name: 'Activar notificaciones Push' }))
    await waitFor(() => expect(api.post).toHaveBeenCalledWith(
      '/arena/push/subscribe',
      expect.objectContaining({ endpoint: expect.stringContaining('fcm.googleapis.com') }),
    ))
    await waitFor(() => expect(api.patch).toHaveBeenCalledWith(
      '/arena/push/preferences',
      { enabled: true },
    ))
    expect(await screen.findByText(/están activas en este dispositivo/)).toBeInTheDocument()

    const friendAlerts = screen.getByRole('checkbox', { name: 'Solicitudes y amistades' })
    fireEvent.click(friendAlerts)
    await waitFor(() => expect(api.patch).toHaveBeenCalledWith(
      '/arena/push/preferences',
      { friend_requests: false },
    ))

    fireEvent.click(screen.getByRole('button', { name: 'Enviar prueba' }))
    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/arena/push/test'))
    expect(await screen.findByText('La notificación de prueba se envió.')).toBeInTheDocument()
  })

  it('keeps Push disabled when the server has no VAPID configuration', async () => {
    pushStatus.configured = false
    pushStatus.public_key = null
    api.get.mockResolvedValue({ data: pushStatus })
    render(<PushSettings />)

    expect(await screen.findByText(/todavía no tiene claves VAPID/)).toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: 'Activar notificaciones Push' })).toBeDisabled()
  })
})
