import { useCallback, useEffect, useMemo, useState } from 'react'
import api, { csrfHeader, setAccessToken } from '../api/client'
import { AuthContext } from './AuthContext'

function errorMessage(error, fallback) {
  return error.response?.data?.error?.message || fallback
}

export function AuthProvider({ children }) {
  const [profile, setProfile] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')

  const applyLogin = useCallback((data) => {
    setAccessToken(data.access_token)
    setProfile(data.profile || null)
    setError('')
  }, [])

  const login = useCallback(async (credentials) => {
    try {
      const headers = await csrfHeader()
      const { data } = await api.post('/auth/login', credentials, { headers })
      applyLogin(data)
      return data
    } catch (requestError) {
      throw new Error(errorMessage(requestError, 'No se pudo iniciar sesión. Inténtalo nuevamente.'))
    }
  }, [applyLogin])

  const register = useCallback(async (details) => {
    try {
      const headers = await csrfHeader()
      await api.post('/auth/register', details, { headers })
      await login({ email: details.email, password: details.password })
    } catch (requestError) {
      throw new Error(requestError.message || errorMessage(requestError, 'No se pudo crear la cuenta.'))
    }
  }, [login])

  const logout = useCallback(async () => {
    try {
      const headers = await csrfHeader()
      await api.post('/auth/logout', {}, { headers })
    } finally {
      setAccessToken(null)
      setProfile(null)
    }
  }, [])

  const updateProfile = useCallback(async (values) => {
    try {
      const { data } = await api.put('/profiles/me', values)
      setProfile(data)
      return data
    } catch (requestError) {
      throw new Error(errorMessage(requestError, 'No se pudo guardar el perfil. Revisa los datos e inténtalo nuevamente.'))
    }
  }, [])

  const refreshProfile = useCallback(async () => {
    try {
      const { data } = await api.get('/profiles/me')
      setProfile(data)
      return data
    } catch (requestError) {
      throw new Error(errorMessage(requestError, 'No se pudo actualizar tu perfil. Inténtalo nuevamente.'))
    }
  }, [])

  useEffect(() => {
    let active = true
    const expireSession = () => setProfile(null)
    window.addEventListener('retofit:session-expired', expireSession)
    async function restoreSession() {
      try {
        const headers = await csrfHeader()
        const { data } = await api.post('/auth/refresh', {}, { headers })
        if (active) {
          setAccessToken(data.access_token)
          const profileResponse = await api.get('/profiles/me')
          if (active) setProfile(profileResponse.data)
        }
      } catch (restoreError) {
        if (active && restoreError.response?.status !== 401) {
          setError(errorMessage(restoreError, 'No se pudo conectar con RetoFit PE. Verifica que el servidor esté activo.'))
        }
      } finally {
        if (active) setIsLoading(false)
      }
    }
    restoreSession()
    return () => {
      active = false
      window.removeEventListener('retofit:session-expired', expireSession)
    }
  }, [])

  const value = useMemo(() => ({
    profile,
    isAuthenticated: Boolean(profile),
    isLoading,
    error,
    login,
    register,
    logout,
    updateProfile,
    refreshProfile,
  }), [profile, isLoading, error, login, register, logout, updateProfile, refreshProfile])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
