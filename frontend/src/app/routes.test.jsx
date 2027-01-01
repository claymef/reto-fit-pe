import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../api/client'
import { AppRoutes } from './routes'

vi.mock('../api/client', () => ({
  default: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
}))

vi.mock('../auth/useAuth', () => ({
  useAuth: () => ({
    isAuthenticated: true,
    isLoading: false,
    error: '',
    profile: {
      full_name: 'María Pérez',
      current_weight_kg: 68,
      goal_weight_kg: 62,
      daily_calorie_goal_kcal: 1800,
      protein_goal_g: 120,
      carbohydrate_goal_g: 180,
      fat_goal_g: 55,
      bmr_kcal: 1400,
      base_tdee_kcal: 2000,
      is_complete: true,
    },
    logout: vi.fn(),
    updateProfile: vi.fn(),
    refreshProfile: vi.fn(),
  }),
}))

function CurrentPath() {
  const { pathname, search } = useLocation()
  return <output data-testid="current-path">{pathname}{search}</output>
}

function renderRoutes(initialPath = '/') {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <AppRoutes />
      <CurrentPath />
    </MemoryRouter>,
  )
}

function clickSidebarItem(container, label) {
  fireEvent.click(within(container.querySelector('.sidebar-nav')).getByRole('link', { name: label }))
}

describe('AppRoutes module navigation', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.get.mockImplementation((path) => {
      if (path === '/dashboard/daily') {
        return Promise.resolve({ data: {
          daily_calorie_goal_kcal: 1800,
          consumed_kcal: 500,
          exercise_kcal: 100,
          remaining_kcal: 1400,
          protein: { goal_g: 120, consumed_g: 50, remaining_g: 70 },
          carbohydrate: { goal_g: 180, consumed_g: 60, remaining_g: 120 },
          fat: { goal_g: 55, consumed_g: 20, remaining_g: 35 },
          weekly: [],
          active_streak_days: 0,
        } })
      }
      if (path === '/nutrition/meals') return Promise.resolve({ data: { results: [] } })
      if (path === '/exercises') return Promise.resolve({ data: { results: [] } })
      if (path === '/weigh-ins') return Promise.resolve({ data: { results: [] } })
      if (path === '/assistant/sessions') return Promise.resolve({ data: { results: [] } })
      if (path === '/arena/warrior/me') return Promise.resolve({ data: {
        friend_code: 'RF-7K9P2',
        display_name: 'María',
        civilization: 'ROME',
        archetype: 'GLADIATOR',
        battle_motto: '',
        xp: 0,
        level: 1,
        rank_title: 'Iniciado',
        xp_in_level: 0,
        xp_for_next_level: 1000,
        wins_count: 0,
      } })
      if (path === '/arena/friends') return Promise.resolve({ data: {
        friends: [],
        incoming_requests: [],
        outgoing_requests: [],
      } })
      if (path === '/arena/notifications') return Promise.resolve({ data: {
        unread_count: 0,
        items: [],
      } })
      return Promise.resolve({ data: { results: [] } })
    })
  })

  it('navigates every module through its own route and keeps quick actions targeted', async () => {
    const { container } = renderRoutes()
    expect(await screen.findByRole('heading', { name: 'Balance energético' })).toBeInTheDocument()
    expect(screen.getByTestId('current-path')).toHaveTextContent('/')

    fireEvent.click(screen.getByRole('link', { name: /Escanear código/ }))
    expect(await screen.findByRole('heading', { name: 'Comidas y recetas' })).toBeInTheDocument()
    expect(screen.getByTestId('current-path')).toHaveTextContent('/nutrition?tab=packaged')
    expect(screen.getByRole('tab', { name: 'Escanear / Empaquetado' })).toHaveAttribute('aria-selected', 'true')

    clickSidebarItem(container, 'Entrenamiento')
    expect(await screen.findByRole('heading', { name: 'Fuerza y cardio' })).toBeInTheDocument()
    await waitFor(() => expect(screen.getByTestId('current-path')).toHaveTextContent('/training'))

    clickSidebarItem(container, 'Dashboard')
    expect(await screen.findByRole('heading', { name: 'Balance energético' })).toBeInTheDocument()
    await waitFor(() => expect(screen.getByTestId('current-path')).toHaveTextContent('/'))
  })

  it('abre la pestaña de alimentos desde Registro rápido y las acciones rápidas enlazan a módulos', async () => {
    const { container } = renderRoutes()
    await screen.findByRole('heading', { name: 'Balance energético' })
    expect(screen.getByRole('link', { name: /Escanear código/ })).toHaveAttribute('href', '/nutrition?tab=packaged')
    expect(screen.getByRole('link', { name: /Registrar comida/ })).toHaveAttribute('href', '/nutrition?tab=ingredients')
    expect(screen.getByRole('link', { name: /Nuevo entrenamiento/ })).toHaveAttribute('href', '/training')
    expect(screen.getByRole('link', { name: /Preguntar al Coach IA/ })).toHaveAttribute('href', '/assistant')

    fireEvent.click(container.querySelector('.sidebar-quick'))
    expect(await screen.findByRole('heading', { name: 'Comidas y recetas' })).toBeInTheDocument()
    expect(screen.getByTestId('current-path')).toHaveTextContent('/nutrition?tab=ingredients')
    expect(screen.getByRole('tab', { name: 'Alimentos individuales' })).toHaveAttribute('aria-selected', 'true')
  })

  it.each([
    ['Progreso', '/progress', 'Registra tu progreso'],
    ['Coach IA', '/assistant', 'Conversemos sobre tu progreso'],
    ['Perfil', '/profile', 'Hola, María Pérez'],
    ['Arena', '/arena', 'Arena'],
  ])('navega a %s en su propia vista', async (label, path, heading) => {
    const { container } = renderRoutes()
    await screen.findByRole('heading', { name: 'Balance energético' })
    clickSidebarItem(container, label)
    await waitFor(() => expect(screen.getByTestId('current-path')).toHaveTextContent(path))
    expect(await screen.findByRole('heading', { name: heading }, { timeout: 5000 })).toBeInTheDocument()
    expect(screen.getByRole('complementary', { name: 'Navegación principal' })).toBeInTheDocument()
  })

  it('routes a root Arena deep link to the Arena view', async () => {
    renderRoutes('/?tab=arena')

    expect(await screen.findByRole('heading', { name: 'Arena' })).toBeInTheDocument()
    await waitFor(() => expect(screen.getByTestId('current-path')).toHaveTextContent('/arena'))
  })
})
