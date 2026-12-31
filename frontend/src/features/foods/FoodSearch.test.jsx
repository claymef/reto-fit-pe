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
      group_name: 'Tubérculos',
      calories_kcal: 103,
      source_citation: 'TPCA',
    }
    const onSelect = vi.fn()
    api.get.mockResolvedValue({ data: { results: [food] } })

    render(<FoodSearch onSelect={onSelect} />)

    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/nutrition/foods', {
      params: { q: '', limit: 12, offset: 0, type: 'ingredient' },
      signal: expect.any(AbortSignal),
    }))
    fireEvent.change(screen.getByRole('searchbox', { name: 'Buscar alimentos' }), {
      target: { value: 'papa' },
    })
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith('/nutrition/foods', {
      params: { q: 'papa', limit: 12, offset: 0, type: 'ingredient' },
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

  it('aplica filtros TPCA y solicita la página siguiente', async () => {
    api.get.mockResolvedValue({ data: { results: [], count: 30 } })
    render(<FoodSearch onSelect={vi.fn()} type="prepared" />)

    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/nutrition/foods', {
      params: { q: '', limit: 12, offset: 0, type: 'prepared' },
      signal: expect.any(AbortSignal),
    }))
    fireEvent.change(screen.getByLabelText('Filtrar por grupo'), {
      target: { value: 'S' },
    })
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith('/nutrition/foods', {
      params: { q: '', limit: 12, offset: 0, type: 'prepared', group_code: 'S' },
      signal: expect.any(AbortSignal),
    }))
    fireEvent.change(screen.getByLabelText('Filtrar por categoría del plato'), {
      target: { value: 'ENTRADAS' },
    })
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith('/nutrition/foods', {
      params: {
        q: '',
        limit: 12,
        offset: 0,
        type: 'prepared',
        group_code: 'S',
        dish_category: 'ENTRADAS',
      },
      signal: expect.any(AbortSignal),
    }))
    fireEvent.click(await screen.findByRole('button', { name: 'Cargar más' }))
    await waitFor(() => expect(api.get).toHaveBeenLastCalledWith('/nutrition/foods', {
      params: {
        q: '',
        limit: 12,
        offset: 12,
        type: 'prepared',
        group_code: 'S',
        dish_category: 'ENTRADAS',
      },
      signal: expect.any(AbortSignal),
    }))
  })
})
