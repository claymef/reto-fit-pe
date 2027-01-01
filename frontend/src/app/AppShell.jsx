import { Activity, Bot, Dumbbell, Flame, LayoutDashboard, LogOut, Plus, Salad, Scale, UserRound } from 'lucide-react'
import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'

const navigation = [
  { label: 'Dashboard', to: '/', icon: LayoutDashboard, key: 'dashboard' },
  { label: 'Nutrición', to: '/nutrition?tab=ingredients', icon: Salad, key: 'nutrition' },
  { label: 'Entrenamiento', to: '/training', icon: Dumbbell, key: 'training' },
  { label: 'Progreso', to: '/progress', icon: Scale, key: 'progress' },
  { label: 'Coach IA', to: '/assistant', icon: Bot, key: 'assistant' },
  { label: 'Perfil', to: '/profile', icon: UserRound, key: 'profile' },
]

function currentSection(pathname) {
  if (pathname === '/profile') return 'profile'
  if (pathname === '/progress') return 'progress'
  if (pathname === '/assistant') return 'assistant'
  if (pathname === '/nutrition') return 'nutrition'
  if (pathname === '/training') return 'training'
  return 'dashboard'
}

function Brand() {
  return (
    <span className="app-sidebar-brand">
      <span className="brand-mark"><Activity size={21} strokeWidth={2.5} /></span>
      <span>
        <span className="brand-name">RetoFit <span>PE</span></span>
        <span className="brand-caption">Tu progreso, a tu ritmo</span>
      </span>
    </span>
  )
}

export function AppShell({ children }) {
  const { pathname } = useLocation()
  const { profile, logout } = useAuth()
  const [logoutError, setLogoutError] = useState('')
  const active = currentSection(pathname)
  const goal = profile?.daily_calorie_goal_kcal

  async function handleLogout() {
    setLogoutError('')
    try {
      await logout()
    } catch {
      setLogoutError('No se pudo confirmar el cierre de sesión con el servidor.')
    }
  }

  return (
    <div className="app-shell">
      <aside className="app-sidebar" aria-label="Navegación principal">
        <Link to="/" aria-label="RetoFit PE, ir al Dashboard" className="app-sidebar-brand">
          <Brand />
        </Link>
        <div className="sidebar-goal">
          <div className="sidebar-goal-label"><Flame size={12} style={{ display: 'inline', marginRight: 5 }} /> Meta diaria</div>
          <div className="sidebar-goal-value">
            {goal == null ? 'Configúrala' : `${new Intl.NumberFormat('es-PE').format(goal)} kcal`}
          </div>
        </div>
        <p className="sidebar-section-label" style={{ margin: '0 0 9px 11px' }}>Tu espacio</p>
        <nav className="sidebar-nav">
          {navigation.map(({ label, to, icon: Icon, key }) => (
            <Link key={key} to={to} aria-current={active === key ? 'page' : undefined}>
              <Icon size={17} strokeWidth={1.9} />
              {label}
            </Link>
          ))}
        </nav>
        <Link className="sidebar-quick" to="/nutrition?tab=ingredients">
          <Plus size={17} strokeWidth={2.5} /> Registro rápido
        </Link>
        {logoutError && <p role="status" className="mb-2 text-[10px] text-rose-300">{logoutError}</p>}
        <div className="sidebar-footer">
          <Link to="/profile"><UserRound size={15} /> Mi perfil</Link>
          <button type="button" className="sidebar-logout" onClick={handleLogout} aria-label="Cerrar sesión">
            <LogOut size={15} /> Salir
          </button>
        </div>
      </aside>

      <header className="mobile-app-header">
        <Link to="/" className="mobile-brand" aria-label="RetoFit PE, ir al Dashboard">
          <span className="brand-mark"><Activity size={18} strokeWidth={2.5} /></span>
          <span className="brand-name">RetoFit <span>PE</span></span>
        </Link>
        <nav className="tablet-nav" aria-label="Navegación de tablet">
          {navigation.map(({ label, to, icon: Icon, key }) => (
            <Link key={key} to={to} aria-current={active === key ? 'page' : undefined} aria-label={label}>
              <Icon size={17} strokeWidth={1.9} />
              <span>{key === 'nutrition' ? 'Comidas' : key === 'training' ? 'Entreno' : key === 'progress' ? 'Progreso' : key === 'assistant' ? 'Coach' : key === 'profile' ? 'Perfil' : 'Inicio'}</span>
            </Link>
          ))}
        </nav>
        <div className="mobile-header-actions">
          <Link to="/profile" aria-label="Abrir perfil"><UserRound size={17} /></Link>
          <button type="button" onClick={handleLogout} aria-label="Cerrar sesión"><LogOut size={17} /></button>
        </div>
      </header>

      <div className={`app-shell-content ${pathname === '/assistant' ? 'assistant-shell-content' : ''}`}>{children}</div>

      <nav className="mobile-nav" aria-label="Navegación móvil">
        {navigation.map(({ label, to, icon: Icon, key }) => (
          <Link key={key} to={to} aria-current={active === key ? 'page' : undefined} aria-label={label}>
            <Icon size={19} strokeWidth={1.9} />
            <span>{key === 'nutrition' ? 'Comidas' : key === 'training' ? 'Entreno' : key === 'progress' ? 'Progreso' : key === 'assistant' ? 'Coach' : key === 'profile' ? 'Perfil' : 'Inicio'}</span>
          </Link>
        ))}
      </nav>
    </div>
  )
}
