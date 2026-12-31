import { Navigate } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { AppShell } from './AppShell'

export function ProtectedRoute({ children }) {
  const { isAuthenticated } = useAuth()
  return isAuthenticated ? <AppShell>{children}</AppShell> : <Navigate to="/ingresar" replace />
}
