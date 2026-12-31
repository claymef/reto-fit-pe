import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../../api/client'
import { MealForm } from './MealForm'

vi.mock('../../api/client', () => ({
  default: { post: vi.fn(), patch: vi.fn() },
}))

vi.mock('../foods/FoodSearch', () => ({
  FoodSearch: ({ onSelect }) => (
    <button
      type="button"
      onClick={() => onSelect({
        id: 7,
        name: 'Alimento ficticio de prueba',
        kcal_100g: 100,
      })}
    >
      Agregar alimento ficticio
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
    fireEvent.submit(document.querySelector('form'))

    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/meals', {
      date: '2026-03-10',
      category: 'Desayuno',
      items: [{ food_id: 7, grams: 150 }],
    }))
  })
})
