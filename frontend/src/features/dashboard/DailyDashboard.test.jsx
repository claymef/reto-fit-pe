import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../../api/client'
import { DailyDashboard } from './DailyDashboard'

vi.mock('../../api/client', () => ({
  default: { get: vi.fn() },
}))

vi.mock('../../auth/useAuth', () => ({
  useAuth: () => ({
    profile: { full_name: 'María Pérez' },
  }),
}))

const summary = {
  daily_calorie_goal_kcal: 1800,
  base_calorie_goal: 1800,
  effective_calorie_goal: 1800,
  exercise_calorie_mode: 'FIXED',
  exercise_burned_kcal: 150,
  exercise_bonus_kcal: 0,
  uncompensated_exercise_kcal: 150,
  net_calories: 550,
  consumed_kcal: 700,
  exercise_kcal: 150,
  remaining_kcal: 1250,
  base_tdee_kcal: 2300,
  bmr_kcal: 1600,
  protein: { goal_g: 120, consumed_g: 60, remaining_g: 60 },
  carbohydrate: { goal_g: 180, consumed_g: 80, remaining_g: 100 },
  fat: { goal_g: 55, consumed_g: 25, remaining_g: 30 },
}

function renderDashboard() {
  return render(
    <MemoryRouter>
      <DailyDashboard />
    </MemoryRouter>,
  )
}

describe('DailyDashboard', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.get.mockImplementation((path) => {
      if (path === '/dashboard/daily') return Promise.resolve({ data: summary })
      return Promise.resolve({ data: { results: [] } })
    })
  })

  it('muestra el balance, los macros y el resumen del día', async () => {
    renderDashboard()

    expect(await screen.findByText('Te quedan 1,250 kcal disponibles hoy.')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole('progressbar', { name: 'Proteína' })).toBeInTheDocument())
    expect(screen.getByText('Meta diaria')).toBeInTheDocument()
    expect(screen.getByText('Consumidas')).toBeInTheDocument()
    expect(screen.getByText('Gasto activo')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Balance energético' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Guardar comida/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Guardar ejercicio/ })).not.toBeInTheDocument()
  })

  it('envía cada acción rápida a su vista y pestaña dedicada', async () => {
    renderDashboard()

    expect(await screen.findByRole('heading', { name: 'Acciones rápidas' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Escanear código/ })).toHaveAttribute('href', '/nutrition?tab=packaged')
    expect(screen.getByRole('link', { name: /Registrar comida/ })).toHaveAttribute('href', '/nutrition?tab=ingredients')
    expect(screen.getByRole('link', { name: /Nuevo entrenamiento/ })).toHaveAttribute('href', '/training')
    expect(screen.getByRole('link', { name: /Preguntar al Coach IA/ })).toHaveAttribute('href', '/assistant')
  })

  it('presenta un mensaje de error cuando no puede cargar el resumen', async () => {
    api.get.mockRejectedValue({
      response: { data: { error: { message: 'No se pudo cargar el resumen.' } } },
    })

    renderDashboard()

    expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo cargar el resumen.')
  })
})
