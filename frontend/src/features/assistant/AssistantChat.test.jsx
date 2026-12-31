import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../../api/client'
import { AssistantChat } from './AssistantChat'

vi.mock('../../api/client', () => ({
  default: { post: vi.fn(), delete: vi.fn() },
}))

describe('AssistantChat', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('envía consultas y representa la respuesta del asistente', async () => {
    api.post.mockResolvedValue({
      data: { conversation_id: 14, answer: 'Prueba una alternativa sin maní.', created_at: '2026-03-10T12:00:00Z' },
    })
    render(<MemoryRouter><AssistantChat /></MemoryRouter>)
    fireEvent.change(screen.getByRole('textbox', { name: 'Escribe tu consulta' }), {
      target: { value: 'Sugiere un almuerzo.' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Enviar consulta' }))

    expect(await screen.findByText('Prueba una alternativa sin maní.')).toBeInTheDocument()
    expect(api.post).toHaveBeenCalledWith('/assistant/chat', {
      message: 'Sugiere un almuerzo.',
    })
    expect(screen.getByText('Sugiere un almuerzo.')).toBeInTheDocument()
    expect(screen.getByText(/no diagnóstico ni tratamiento médico/i)).toBeInTheDocument()
  })

  it('muestra errores del proveedor y conserva la consulta para reintentar', async () => {
    api.post.mockRejectedValue({
      response: {
        status: 503,
        data: { error: { message: 'El asistente alcanzó el límite de consultas. Inténtalo más tarde.' } },
      },
    })
    render(<MemoryRouter><AssistantChat /></MemoryRouter>)
    const input = screen.getByRole('textbox', { name: 'Escribe tu consulta' })
    fireEvent.change(input, { target: { value: '¿Qué puedo cenar?' } })
    fireEvent.submit(input.closest('form'))

    expect(await screen.findByRole('alert')).toHaveTextContent('límite de consultas')
    expect(input).toHaveValue('¿Qué puedo cenar?')
    expect(screen.queryByText('asistente', { exact: true })).not.toBeInTheDocument()
    await waitFor(() => expect(api.post).toHaveBeenCalledTimes(1))
  })
})
