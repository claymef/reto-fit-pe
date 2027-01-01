import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { LoginForm } from '../auth/LoginForm'
import { RegisterForm } from '../auth/RegisterForm'
import { useAuth } from '../auth/useAuth'
import { ProfileForm } from '../features/profile/ProfileForm'
import { DailyDashboard } from '../features/dashboard/DailyDashboard'
import { ProtectedRoute } from './ProtectedRoute'

const NutritionPage = lazy(() => import('../features/meals/NutritionPage').then((module) => ({ default: module.NutritionPage })))
const TrainingPage = lazy(() => import('../features/training/TrainingPage').then((module) => ({ default: module.TrainingPage })))
const ProgressPage = lazy(() => import('../features/progress/ProgressPage').then((module) => ({ default: module.ProgressPage })))
const AssistantChat = lazy(() => import('../features/assistant/AssistantChat').then((module) => ({ default: module.AssistantChat })))
const ArenaPage = lazy(() => import('../features/arena/ArenaPage').then((module) => ({ default: module.ArenaPage })))

function RouteLoading({ label }) {
  return (
    <main className="route-loading" role="status" aria-label={`Cargando ${label}`}>
      <div className="skeleton skeleton-block" />
    </main>
  )
}

function DashboardOrArenaRoute() {
  const { search } = useLocation()
  const params = new URLSearchParams(search)
  const arenaId = params.get('arenaId') || params.get('battle')
  if (params.get('tab') === 'arena' || arenaId) {
    const target = arenaId
      ? `/arena?arenaId=${encodeURIComponent(arenaId)}`
      : '/arena'
    return <Navigate to={target} replace />
  }
  return (
    <ProtectedRoute>
      <DailyDashboard />
    </ProtectedRoute>
  )
}

export function AppRoutes() {
  const { isAuthenticated, isLoading, error, profile } = useAuth()

  if (isLoading) {
    return (
      <main className="grid min-h-screen place-items-center px-6" role="status" aria-label="Cargando tu espacio">
        <div className="w-full max-w-sm space-y-3"><div className="skeleton skeleton-line" /><div className="skeleton skeleton-line w-2/3" /></div>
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
        element={isAuthenticated ? <Navigate to="/profile" replace /> : <LoginForm />}
      />
      <Route
        path="/crear-cuenta"
        element={isAuthenticated ? <Navigate to="/profile" replace /> : <RegisterForm />}
      />
      <Route
        path="/"
        element={<DashboardOrArenaRoute />}
      />
      <Route
        path="/nutrition"
        element={
          <ProtectedRoute>
            <Suspense fallback={<RouteLoading label="nutrición" />}>
              <NutritionPage />
            </Suspense>
          </ProtectedRoute>
        }
      />
      <Route
        path="/training"
        element={
          <ProtectedRoute>
            <Suspense fallback={<RouteLoading label="entrenamiento" />}>
              <TrainingPage />
            </Suspense>
          </ProtectedRoute>
        }
      />
      <Route
        path="/progress"
        element={
          <ProtectedRoute>
            <Suspense fallback={<RouteLoading label="progreso" />}>
              <ProgressPage />
            </Suspense>
          </ProtectedRoute>
        }
      />
      <Route
        path="/assistant"
        element={
          <ProtectedRoute>
            <Suspense fallback={<RouteLoading label="asistente" />}>
              <AssistantChat />
            </Suspense>
          </ProtectedRoute>
        }
      />
      <Route
        path="/arena"
        element={
          <ProtectedRoute>
            <Suspense fallback={<RouteLoading label="arena" />}>
              <ArenaPage />
            </Suspense>
          </ProtectedRoute>
        }
      />
      <Route
        path="/profile"
        element={
          <ProtectedRoute>
            <ProfileForm profile={profile} />
          </ProtectedRoute>
        }
      />
      <Route path="/dashboard" element={<Navigate to="/" replace />} />
      <Route path="/perfil" element={<Navigate to="/profile" replace />} />
      <Route path="/progreso" element={<Navigate to="/progress" replace />} />
      <Route path="/asistente" element={<Navigate to="/assistant" replace />} />
      <Route path="*" element={<Navigate to={isAuthenticated ? '/' : '/ingresar'} replace />} />
    </Routes>
  )
}
