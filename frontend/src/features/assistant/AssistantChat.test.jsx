import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../../api/client'
import { AssistantChat } from './AssistantChat'

vi.mock('../../api/client', () => ({
  default: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
}))

const session = {
  id: 14,
  title: 'Nuevo chat',
  created_at: '2026-03-10T12:00:00Z',
  updated_at: '2026-03-10T12:00:00Z',
}

function renderChat() {
  return render(<MemoryRouter><AssistantChat /></MemoryRouter>)
}

describe('AssistantChat', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.get.mockResolvedValue({ data: { results: [] } })
  })

  it('crea y selecciona una sesión al enviar la primera consulta', async () => {
    api.post
      .mockResolvedValueOnce({ data: session })
      .mockResolvedValueOnce({
        data: {
          session: { ...session, title: 'Sugiere un almuerzo.' },
          messages: [
            { id: 1, role: 'user', content: 'Sugiere un almuerzo.' },
            { id: 2, role: 'assistant', content: 'Prueba una alternativa sin maní.', model_used: 'gemini-3.8-flash' },
          ],
        },
      })
    renderChat()
    await screen.findByText('¿Qué te gustaría consultar?')
    const input = screen.getByRole('textbox', { name: 'Escribe tu consulta' })
    fireEvent.change(input, { target: { value: 'Sugiere un almuerzo.' } })
    fireEvent.click(screen.getByRole('button', { name: 'Enviar consulta' }))

    expect(await screen.findByText('Prueba una alternativa sin maní.')).toBeInTheDocument()
    expect(api.post).toHaveBeenNthCalledWith(1, '/assistant/sessions', {})
    expect(api.post).toHaveBeenNthCalledWith(2, '/assistant/sessions/14/messages', {
      message: 'Sugiere un almuerzo.',
    })
    expect(await screen.findByRole('button', { name: 'Abrir Sugiere un almuerzo.' })).toBeInTheDocument()
    expect(screen.getByText(/no diagnóstico ni tratamiento médico/i)).toBeInTheDocument()
  })

  it('carga mensajes al cambiar de sesión y permite renombrar y eliminarla', async () => {
    const savedMessage = {
      id: 1,
      role: 'assistant',
      content: 'Respuesta guardada.',
      model_used: 'gemini-3.8-flash',
    }
    api.get
      .mockResolvedValueOnce({ data: { results: [session] } })
      .mockResolvedValueOnce({ data: { session, results: [savedMessage] } })
    api.patch.mockResolvedValue({ data: { ...session, title: 'Ideas de cena' } })
    api.delete.mockResolvedValue({ data: { message: 'La conversación se eliminó.' } })
    renderChat()

    fireEvent.click(await screen.findByRole('button', { name: 'Abrir Nuevo chat' }))
    expect(await screen.findByText('Respuesta guardada.')).toBeInTheDocument()
    expect(api.get).toHaveBeenNthCalledWith(2, '/assistant/sessions/14/messages')

    fireEvent.click(screen.getByRole('button', { name: 'Renombrar Nuevo chat' }))
    fireEvent.change(screen.getByRole('textbox', { name: 'Nuevo título' }), {
      target: { value: 'Ideas de cena' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Guardar título' }))
    expect(await screen.findByRole('button', { name: 'Abrir Ideas de cena' })).toBeInTheDocument()
    expect(api.patch).toHaveBeenCalledWith('/assistant/sessions/14', { title: 'Ideas de cena' })

    fireEvent.click(screen.getByRole('button', { name: 'Eliminar Ideas de cena' }))
    await waitFor(() => expect(api.delete).toHaveBeenCalledWith('/assistant/sessions/14'))
    expect(screen.queryByRole('button', { name: 'Abrir Ideas de cena' })).not.toBeInTheDocument()
  })

  it('muestra errores del proveedor y conserva la consulta para reintentar', async () => {
    api.post
      .mockResolvedValueOnce({ data: session })
      .mockRejectedValueOnce({
        response: {
          status: 503,
          data: { error: { message: 'El asistente alcanzó el límite de consultas. Inténtalo más tarde.' } },
        },
      })
    renderChat()
    await screen.findByText('¿Qué te gustaría consultar?')
    const input = screen.getByRole('textbox', { name: 'Escribe tu consulta' })
    fireEvent.change(input, { target: { value: '¿Qué puedo cenar?' } })
    fireEvent.submit(input.closest('form'))

    expect(await screen.findByRole('alert')).toHaveTextContent('límite de consultas')
    expect(input).toHaveValue('¿Qué puedo cenar?')
    expect(screen.queryByText('asistente', { exact: true })).not.toBeInTheDocument()
    expect(api.post).toHaveBeenCalledTimes(2)
  })
})
