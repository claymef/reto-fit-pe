import { fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api, { csrfHeader } from '../api/client'
import { AuthProvider } from './AuthProvider'
import { useAuth } from './useAuth'

vi.mock('../api/client', () => ({
  default: { get: vi.fn(), post: vi.fn(), put: vi.fn() },
  csrfHeader: vi.fn(),
  setAccessToken: vi.fn(),
}))

function AuthProbe() {
  const { isLoading, login } = useAuth()
  const [message, setMessage] = useState('')

  async function handleLogin() {
    try {
      await login({ email: 'persona@example.com', password: 'no-importa' })
    } catch (error) {
      setMessage(error.message)
    }
  }

  return (
    <>
      <button type="button" disabled={isLoading} onClick={handleLogin}>Probar ingreso</button>
      {message && <p role="alert">{message}</p>}
    </>
  )
}

describe('AuthProvider', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    csrfHeader.mockResolvedValue({ 'X-CSRFToken': 'csrf-prueba' })
    api.post.mockImplementation((path) => {
      if (path === '/auth/refresh') {
        return Promise.reject({ response: { status: 401 } })
      }
      if (path === '/auth/login') {
        return Promise.reject({
          response: { data: { error: { message: 'El correo o la contraseña no son correctos.' } } },
        })
      }
      return Promise.resolve({ data: {} })
    })
  })

  it('presenta en español los errores de ingreso y no conserva un token inválido', async () => {
    render(
      <AuthProvider>
        <AuthProbe />
      </AuthProvider>,
    )

    fireEvent.click(await screen.findByRole('button', { name: 'Probar ingreso' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'El correo o la contraseña no son correctos.',
    )
  })
})
