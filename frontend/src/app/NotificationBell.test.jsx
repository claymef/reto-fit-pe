import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../api/client'
import { NotificationBell } from './NotificationBell'

const { authState } = vi.hoisted(() => ({ authState: { isAuthenticated: true } }))

vi.mock('../api/client', () => ({
  default: { get: vi.fn(), post: vi.fn() },
}))

vi.mock('../auth/useAuth', () => ({
  useAuth: () => authState,
}))

function CurrentPath() {
  const { pathname, search } = useLocation()
  return <output data-testid="current-path">{pathname}{search}</output>
}

describe('NotificationBell', () => {
  let items

  beforeEach(() => {
    vi.clearAllMocks()
    authState.isAuthenticated = true
    items = [{
      id: 17,
      kind: 'FRIEND_REQUEST',
      title: 'Nueva solicitud de amistad',
      body: 'Una persona quiere unirse a tu escuadrón.',
      payload: { friendship_id: 4 },
      is_read: false,
      created_at: '2027-01-01T10:00:00Z',
    }, {
      id: 18,
      kind: 'ARENA_NUDGE',
      title: 'Sigue avanzando',
      body: 'Tu constancia suma.',
      payload: { arena_id: 77 },
      is_read: false,
      created_at: '2027-01-01T09:00:00Z',
    }]
    api.get.mockImplementation(() => Promise.resolve({
      data: {
        unread_count: items.filter((item) => !item.is_read).length,
        items,
      },
    }))
    api.post.mockImplementation((path) => {
      if (path.endsWith('/read-all')) {
        items = items.map((item) => ({ ...item, is_read: true }))
      } else {
        const notificationId = Number(path.match(/notifications\/(\d+)\/read/)?.[1])
        items = items.map((item) => (
          item.id === notificationId ? { ...item, is_read: true } : item
        ))
      }
      return Promise.resolve({ data: {} })
    })
  })

  it('shows unread badge, opens notifications, and marks one or all as read', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <NotificationBell />
        <CurrentPath />
      </MemoryRouter>,
    )

    const bell = await screen.findByRole('button', { name: 'Notificaciones, 2 sin leer' })
    fireEvent.click(bell)
    expect(await screen.findByRole('dialog', { name: 'Centro de notificaciones' })).toBeInTheDocument()
    expect(screen.getByText('Nueva solicitud de amistad')).toBeInTheDocument()

    fireEvent.click(await screen.findByRole('button', {
      name: 'Marcar como leída: Nueva solicitud de amistad',
    }))
    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/arena/notifications/17/read'))
    expect(await screen.findByRole('button', { name: 'Notificaciones, 1 sin leer' })).toBeInTheDocument()

    fireEvent.click(await screen.findByRole('button', { name: 'Marcar todas como leídas' }))
    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/arena/notifications/read-all'))
    expect(await screen.findByRole('button', { name: 'Notificaciones' })).toBeInTheDocument()

    fireEvent.click(screen.getByRole('link', { name: 'Ver solicitudes de amistad' }))
    expect(screen.getByTestId('current-path')).toHaveTextContent('/arena?tab=friends')
  })

  it('polls only for authenticated users while the document is visible', async () => {
    authState.isAuthenticated = false
    const unauthenticated = render(<NotificationBell />)
    expect(api.get).not.toHaveBeenCalled()
    expect(screen.queryByRole('button', { name: /Notificaciones/ })).not.toBeInTheDocument()
    unauthenticated.unmount()

    authState.isAuthenticated = true
    vi.useFakeTimers()
    const originalDescriptor = Object.getOwnPropertyDescriptor(document, 'visibilityState')
    let visibilityState = 'hidden'
    Object.defineProperty(document, 'visibilityState', {
      configurable: true,
      get: () => visibilityState,
    })
    const { unmount } = render(<NotificationBell />)
    try {
      expect(api.get).not.toHaveBeenCalled()
      act(() => vi.advanceTimersByTime(30_000))
      expect(api.get).not.toHaveBeenCalled()

      visibilityState = 'visible'
      await act(async () => {
        document.dispatchEvent(new Event('visibilitychange'))
        await Promise.resolve()
      })
      expect(api.get).toHaveBeenCalledTimes(1)

      visibilityState = 'hidden'
      act(() => vi.advanceTimersByTime(30_000))
      expect(api.get).toHaveBeenCalledTimes(1)
    } finally {
      unmount()
      vi.useRealTimers()
      if (originalDescriptor) {
        Object.defineProperty(document, 'visibilityState', originalDescriptor)
      } else {
        delete document.visibilityState
      }
    }
  })

  it('marks arena notifications as read and opens their battle directly', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <NotificationBell />
        <CurrentPath />
      </MemoryRouter>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Notificaciones, 2 sin leer' }))
    fireEvent.click(await screen.findByRole('link', { name: 'Sigue avanzando' }))

    expect(screen.getByTestId('current-path')).toHaveTextContent('/arena?battle=77')
    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/arena/notifications/18/read'))
  })

  it('exposes complete Push controls in the notification panel configuration', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <NotificationBell />
      </MemoryRouter>,
    )
    fireEvent.click(await screen.findByRole('button', { name: 'Notificaciones, 2 sin leer' }))
    fireEvent.click(screen.getByText('Configurar alertas'))
    expect(await screen.findByRole('heading', { name: 'Notificaciones Push' })).toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: 'Activar notificaciones Push' })).toBeInTheDocument()
  })
})
