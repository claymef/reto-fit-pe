import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../../api/client'
import { FoodSearch } from './FoodSearch'

vi.mock('../../api/client', () => ({
  default: { get: vi.fn() },
}))

describe('FoodSearch', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('busca alimentos y devuelve el alimento seleccionado', async () => {
    const food = {
      id: 12,
      name: 'Papa amarilla',
      category: 'Tubérculos',
      kcal_100g: 103,
      source_edition: 'TPCA',
    }
    const onSelect = vi.fn()
    api.get.mockResolvedValue({ data: { results: [food] } })

    render(<FoodSearch onSelect={onSelect} />)

    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/foods', {
      params: { q: '', limit: 12 },
      signal: expect.any(AbortSignal),
    }))
    fireEvent.change(screen.getByRole('searchbox', { name: 'Buscar alimentos' }), {
      target: { value: 'papa' },
    })
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith('/foods', {
      params: { q: 'papa', limit: 12 },
      signal: expect.any(AbortSignal),
    }))

    fireEvent.click(await screen.findByRole('button', { name: 'Agregar Papa amarilla' }))
    expect(onSelect).toHaveBeenCalledWith(food)
  })

  it('muestra en español el error devuelto por la API', async () => {
    api.get.mockRejectedValue({
      response: { data: { error: { message: 'No se pudo consultar el catálogo.' } } },
    })

    render(<FoodSearch onSelect={vi.fn()} />)

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'No se pudo consultar el catálogo.',
    )
  })
})
