import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../../api/client'
import { MealForm } from './MealForm'

vi.mock('../../api/client', () => ({
  default: { post: vi.fn(), patch: vi.fn() },
}))

vi.mock('../foods/FoodSearch', () => ({
  FoodSearch: ({ onSelect, type }) => (
    <button
      type="button"
      onClick={() => onSelect({
        id: 7,
        name: type === 'prepared' ? 'Plato de prueba' : 'Alimento ficticio de prueba',
        kcal_100g: 100,
        is_prepared_dish: type === 'prepared',
        default_portion_grams: type === 'prepared' ? 250 : 100,
      })}
    >
      {type === 'prepared' ? 'Agregar plato de prueba' : 'Agregar alimento ficticio'}
    </button>
  ),
}))

describe('MealForm', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('envía los gramos seleccionados para el cálculo confiable del servidor', async () => {
    api.post.mockResolvedValue({ data: { id: 4, date: '2026-03-10' } })
    render(<MealForm onSaved={vi.fn()} />)
    fireEvent.change(screen.getByLabelText('Fecha'), { target: { value: '2026-03-10' } })
    fireEvent.click(screen.getByRole('button', { name: 'Agregar alimento ficticio' }))
    fireEvent.change(screen.getByLabelText('Gramos de Alimento ficticio de prueba'), { target: { value: '150' } })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar comida' }))

    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/nutrition/meals', {
      date: '2026-03-10',
      category: 'Desayuno',
      items: [{ food_id: 7, grams: 150 }],
    }))
  })

  it('permite registrar medio plato con los gramos de porción TPCA', async () => {
    api.post.mockResolvedValue({ data: { id: 5, date: '2026-03-10' } })
    render(<MealForm onSaved={vi.fn()} />)
    fireEvent.change(screen.getByLabelText('Fecha'), { target: { value: '2026-03-10' } })
    fireEvent.click(screen.getByRole('tab', { name: 'Platos peruanos (TPCA)' }))
    fireEvent.click(screen.getByRole('button', { name: 'Agregar plato de prueba' }))
    fireEvent.change(screen.getByLabelText('Porción de Plato de prueba'), {
      target: { value: 'half' },
    })
    expect(screen.getByLabelText('Gramos de Plato de prueba')).toHaveValue(125)
    fireEvent.click(screen.getByRole('button', { name: 'Guardar comida' }))

    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/nutrition/meals', {
      date: '2026-03-10',
      category: 'Desayuno',
      items: [{ food_id: 7, grams: 125 }],
    }))
  })
})
