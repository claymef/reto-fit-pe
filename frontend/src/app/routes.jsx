import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { LoginForm } from '../auth/LoginForm'
import { RegisterForm } from '../auth/RegisterForm'
import { useAuth } from '../auth/useAuth'
import { ProfileForm } from '../features/profile/ProfileForm'
import { DailyDashboard } from '../features/dashboard/DailyDashboard'
import { ProtectedRoute } from './ProtectedRoute'

const ProgressPage = lazy(() => import('../features/progress/ProgressPage').then((module) => ({ default: module.ProgressPage })))
const AssistantChat = lazy(() => import('../features/assistant/AssistantChat').then((module) => ({ default: module.AssistantChat })))

export function AppRoutes() {
  const { isAuthenticated, isLoading, error, profile } = useAuth()

  if (isLoading) {
    return (
      <main className="grid min-h-screen place-items-center px-6 text-sm text-stone-600">
        Cargando tu espacio…
      </main>
    )
  }

  if (error) {
    return (
      <main className="grid min-h-screen place-items-center px-6">
        <p role="alert" className="max-w-md rounded-2xl bg-white p-6 text-center text-sm text-rose-700 shadow-sm">
          {error}
        </p>
      </main>
    )
  }

  return (
    <Routes>
      <Route
        path="/ingresar"
        element={isAuthenticated ? <Navigate to="/perfil" replace /> : <LoginForm />}
      />
      <Route
        path="/crear-cuenta"
        element={isAuthenticated ? <Navigate to="/perfil" replace /> : <RegisterForm />}
      />
      <Route
        path="/dashboard"
        element={
          <ProtectedRoute>
            <DailyDashboard />
          </ProtectedRoute>
        }
      />
      <Route
        path="/perfil"
        element={
          <ProtectedRoute>
            <ProfileForm profile={profile} />
          </ProtectedRoute>
        }
      />
      <Route
        path="/progreso"
        element={
          <ProtectedRoute>
            <Suspense fallback={<main className="grid min-h-screen place-items-center text-sm text-stone-500">Cargando tu progreso…</main>}>
              <ProgressPage />
            </Suspense>
          </ProtectedRoute>
        }
      />
      <Route
        path="/asistente"
        element={
          <ProtectedRoute>
            <Suspense fallback={<main className="grid min-h-screen place-items-center text-sm text-stone-500">Cargando el asistente…</main>}>
              <AssistantChat />
            </Suspense>
          </ProtectedRoute>
        }
      />
      <Route path="*" element={<Navigate to={isAuthenticated ? '/dashboard' : '/ingresar'} replace />} />
    </Routes>
  )
}
