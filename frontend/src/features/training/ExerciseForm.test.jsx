import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../../api/client'
import { ExerciseForm } from './ExerciseForm'

vi.mock('../../api/client', () => ({
  default: { post: vi.fn() },
}))

describe('ExerciseForm', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('muestra la estimación automática de cardio y envía la actividad seleccionada', async () => {
    api.post.mockResolvedValue({ data: { id: 8, kind: 'cardio' } })
    render(<ExerciseForm date="2026-03-10" currentWeightKg={80} onSaved={vi.fn()} />)
    fireEvent.click(screen.getByRole('button', { name: 'cardio' }))
    fireEvent.change(screen.getByLabelText('Duración (minutos)'), { target: { value: '30' } })
    fireEvent.change(screen.getByLabelText('Actividad de cardio'), { target: { value: 'running' } })
    fireEvent.change(screen.getByLabelText('Intensidad'), { target: { value: 'vigorous' } })

    expect(screen.getByRole('status')).toHaveTextContent('420 kcal')
    fireEvent.submit(document.querySelector('form'))

    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/exercises', {
      date: '2026-03-10',
      kind: 'cardio',
      weight_unit: 'kg',
      intensity: 'vigorous',
      calorie_mode: 'automatic',
      estimated_kcal: null,
      duration_minutes: 30,
      cardio_activity: 'running',
    }))
  })

  it('estima fuerza en vivo y envía el peso con la unidad seleccionada', async () => {
    api.post.mockResolvedValue({ data: { id: 8, kind: 'fuerza' } })
    render(<ExerciseForm date="2026-03-10" currentWeightKg={80} onSaved={vi.fn()} />)
    fireEvent.change(screen.getByLabelText('Nombre del ejercicio 1'), { target: { value: 'Sentadilla' } })
    fireEvent.change(screen.getByLabelText('Unidad de peso'), { target: { value: 'lb' } })
    fireEvent.change(screen.getByLabelText('Peso ejercicio 1'), { target: { value: '100' } })

    expect(screen.getByLabelText('Peso ejercicio 1')).toHaveValue(100)
    expect(screen.getByRole('status')).toHaveTextContent('54.43 kcal')
    fireEvent.submit(document.querySelector('form'))

    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/exercises', {
      date: '2026-03-10',
      kind: 'fuerza',
      weight_unit: 'lb',
      intensity: 'moderate',
      calorie_mode: 'automatic',
      estimated_kcal: null,
      strength_exercises: [{
        exercise_name: 'Sentadilla',
        sets: [{ sets: 3, repetitions: 10, weight: 100 }],
      }],
    }))
  })

  it('envía las calorías cuando el usuario escoge modo manual', async () => {
    api.post.mockResolvedValue({ data: { id: 9, kind: 'fuerza' } })
    render(<ExerciseForm date="2026-03-10" currentWeightKg={80} onSaved={vi.fn()} />)
    fireEvent.change(screen.getByLabelText('Nombre del ejercicio 1'), { target: { value: 'Press' } })
    fireEvent.change(screen.getByLabelText('Cálculo de calorías'), { target: { value: 'manual' } })
    fireEvent.change(screen.getByLabelText('Calorías registradas (kcal)'), { target: { value: '125' } })
    fireEvent.submit(document.querySelector('form'))

    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/exercises', expect.objectContaining({
      calorie_mode: 'manual',
      estimated_kcal: 125,
    })))
  })

  it('estima automáticamente cuando el campo manual queda vacío', async () => {
    api.post.mockResolvedValue({ data: { id: 10, kind: 'fuerza' } })
    render(<ExerciseForm date="2026-03-10" currentWeightKg={80} onSaved={vi.fn()} />)
    fireEvent.change(screen.getByLabelText('Nombre del ejercicio 1'), { target: { value: 'Press' } })
    fireEvent.change(screen.getByLabelText('Cálculo de calorías'), { target: { value: 'manual' } })

    expect(screen.getByRole('status')).toHaveTextContent('50.4 kcal')
    fireEvent.submit(document.querySelector('form'))

    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/exercises', expect.objectContaining({
      calorie_mode: 'manual',
      estimated_kcal: null,
    })))
  })
})
