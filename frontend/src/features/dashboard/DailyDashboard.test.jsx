import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../../api/client'
import { DailyDashboard } from './DailyDashboard'

const { mockLogout } = vi.hoisted(() => ({ mockLogout: vi.fn() }))

vi.mock('../../api/client', () => ({
  default: { get: vi.fn() },
}))

vi.mock('../../auth/useAuth', () => ({
  useAuth: () => ({
    profile: { full_name: 'María Pérez' },
    logout: mockLogout,
  }),
}))

vi.mock('../meals/MealForm', () => ({
  MealForm: () => <div>Formulario de comida</div>,
}))

vi.mock('../meals/MealList', () => ({
  MealList: () => <div>Lista de comidas</div>,
}))

vi.mock('../training/ExerciseForm', () => ({
  ExerciseForm: () => <div>Formulario de ejercicio</div>,
}))

vi.mock('../training/ExerciseList', () => ({
  ExerciseList: () => <div>Lista de ejercicios</div>,
}))

const summary = {
  daily_calorie_goal_kcal: 1800,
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

  it('muestra el balance y los macros y permite abrir el registro de entrenamiento', async () => {
    renderDashboard()

    expect(await screen.findByText('Te quedan 1,250 kcal disponibles hoy.')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole('progressbar', { name: 'Proteína' })).toBeInTheDocument())
    expect(screen.getByText('Meta diaria')).toBeInTheDocument()
    expect(screen.getByText('Consumidas')).toBeInTheDocument()
    expect(screen.getByText('Entrenamiento')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Balance energético' })).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Nuevo entrenamiento/ }))
    expect(screen.getByText('Formulario de ejercicio')).toBeInTheDocument()
  })

  it('muestra los accesos de acción rápida y abre el registro empaquetado', async () => {
    renderDashboard()

    expect(await screen.findByRole('heading', { name: 'Acciones rápidas' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Escanear código/ }))

    expect(screen.getByText('Formulario de comida')).toBeInTheDocument()
  })

  it('presenta un mensaje de error cuando no puede cargar el resumen', async () => {
    api.get.mockRejectedValue({
      response: { data: { error: { message: 'No se pudo cargar el resumen.' } } },
    })

    renderDashboard()

    expect(await screen.findByRole('alert')).toHaveTextContent('No se pudo cargar el resumen.')
  })
})
