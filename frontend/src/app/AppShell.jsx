import { Activity, Bot, Dumbbell, Flame, LayoutDashboard, LogOut, Menu, Moon, Plus, Salad, Scale, Shield, Sun, UserRound, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { NotificationBell } from './NotificationBell'

const navigation = [
  { label: 'Dashboard', to: '/', icon: LayoutDashboard, key: 'dashboard' },
  { label: 'Nutrición', to: '/nutrition?tab=ingredients', icon: Salad, key: 'nutrition' },
  { label: 'Entrenamiento', to: '/training', icon: Dumbbell, key: 'training' },
  { label: 'Progreso', to: '/progress', icon: Scale, key: 'progress' },
  { label: 'Coach IA', to: '/assistant', icon: Bot, key: 'assistant' },
  { label: 'Perfil', to: '/profile', icon: UserRound, key: 'profile' },
]
const desktopNavigation = [
  ...navigation,
  { label: 'Arena', to: '/arena', icon: Shield, key: 'arena' },
]

const THEME_KEY = 'retofit-theme'
const SIDEBAR_KEY = 'retofit-sidebar-collapsed'

function readPreference(key) {
  try {
    return window.localStorage.getItem(key)
  } catch {
    return null
  }
}

function writePreference(key, value) {
  try {
    window.localStorage.setItem(key, value)
  } catch {
    return
  }
}

function currentSection(pathname) {
  if (pathname === '/profile') return 'profile'
  if (pathname === '/progress') return 'progress'
  if (pathname === '/assistant') return 'assistant'
  if (pathname === '/arena') return 'arena'
  if (pathname === '/nutrition') return 'nutrition'
  if (pathname === '/training') return 'training'
  return 'dashboard'
}

function Brand() {
  return (
    <span className="brand-lockup">
      <span className="brand-mark"><Activity size={21} strokeWidth={2.5} /></span>
      <span className="brand-copy">
        <span className="brand-name">RetoFit <span>PE</span></span>
        <span className="brand-caption">Tu progreso, a tu ritmo</span>
      </span>
    </span>
  )
}

function ThemeToggle({ theme, onToggle, className = '' }) {
  const Icon = theme === 'dark' ? Sun : Moon
  const label = theme === 'dark' ? 'Cambiar a tema claro' : 'Cambiar a tema oscuro'
  return (
    <button
      type="button"
      className={`theme-toggle ${className}`}
      aria-label={label}
      aria-pressed={theme === 'light'}
      title={label}
      onClick={onToggle}
    >
      <Icon size={18} />
    </button>
  )
}

export function AppShell({ children }) {
  const { pathname } = useLocation()
  const { profile, logout } = useAuth()
  const [logoutError, setLogoutError] = useState('')
  const [theme, setTheme] = useState(() => (
    document.documentElement.dataset.theme === 'light' ? 'light' : 'dark'
  ))
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => readPreference(SIDEBAR_KEY) === 'true')
  const [drawerOpen, setDrawerOpen] = useState(false)
  const active = currentSection(pathname)
  const goal = profile?.daily_calorie_goal_kcal

  useEffect(() => {
    if (!drawerOpen) return undefined
    function closeOnEscape(event) {
      if (event.key === 'Escape') setDrawerOpen(false)
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [drawerOpen])

  function toggleTheme() {
    const nextTheme = theme === 'dark' ? 'light' : 'dark'
    document.documentElement.dataset.theme = nextTheme
    document.documentElement.style.colorScheme = nextTheme
    document.querySelector('meta[name="theme-color"]')?.setAttribute(
      'content',
      nextTheme === 'dark' ? '#070b10' : '#f4f7fb',
    )
    writePreference(THEME_KEY, nextTheme)
    setTheme(nextTheme)
  }

  function toggleSidebar() {
    setSidebarCollapsed((previous) => {
      const next = !previous
      writePreference(SIDEBAR_KEY, String(next))
      return next
    })
  }

  async function handleLogout() {
    setLogoutError('')
    try {
      await logout()
    } catch {
      setLogoutError('No se pudo confirmar el cierre de sesión con el servidor.')
    }
  }

  function closeDrawer() {
    setDrawerOpen(false)
  }

  const shellClassName = [
    'app-shell',
    sidebarCollapsed ? 'app-shell--sidebar-collapsed' : '',
    drawerOpen ? 'app-shell--drawer-open' : '',
  ].filter(Boolean).join(' ')

  return (
    <div className={shellClassName}>
      <header className="desktop-app-header">
        <button
          type="button"
          className="shell-icon-button desktop-menu-toggle"
          aria-label={sidebarCollapsed ? 'Expandir menú lateral' : 'Contraer menú lateral'}
          aria-expanded={!sidebarCollapsed}
          aria-controls="app-sidebar"
          onClick={toggleSidebar}
        >
          <Menu size={19} />
        </button>
        <ThemeToggle theme={theme} onToggle={toggleTheme} className="desktop-theme-toggle" />
      </header>

      <header className="mobile-app-header">
        <button
          type="button"
          className="shell-icon-button mobile-menu-toggle"
          aria-label={drawerOpen ? 'Cerrar menú lateral' : 'Abrir menú lateral'}
          aria-expanded={drawerOpen}
          aria-controls="app-sidebar"
          onClick={() => setDrawerOpen((open) => !open)}
        >
          {drawerOpen ? <X size={19} /> : <Menu size={19} />}
        </button>
        <Link to="/" className="mobile-brand" aria-label="RetoFit PE, ir al Dashboard" onClick={closeDrawer}>
          <Brand />
        </Link>
        <nav className="tablet-nav" aria-label="Navegación de tablet">
          {navigation.map(({ label, to, icon: Icon, key }) => (
            <Link key={key} to={to} aria-current={active === key ? 'page' : undefined} aria-label={label} onClick={closeDrawer}>
              <Icon size={17} strokeWidth={1.9} />
              <span>{key === 'nutrition' ? 'Comidas' : key === 'training' ? 'Entreno' : key === 'progress' ? 'Progreso' : key === 'assistant' ? 'Coach' : key === 'profile' ? 'Perfil' : 'Inicio'}</span>
            </Link>
          ))}
        </nav>
        <div className="mobile-header-actions">
          <ThemeToggle theme={theme} onToggle={toggleTheme} className="mobile-theme-toggle" />
          <Link
            to="/arena"
            className="arena-header-link"
            aria-label="Abrir Arena"
            aria-current={active === 'arena' ? 'page' : undefined}
            onClick={closeDrawer}
          >
            <Shield size={17} />
            <span>Arena</span>
          </Link>
        </div>
      </header>

      {drawerOpen && (
        <button
          type="button"
          className="sidebar-backdrop"
          aria-label="Cerrar menú lateral"
          aria-controls="app-sidebar"
          onClick={closeDrawer}
        />
      )}

      <aside id="app-sidebar" className="app-sidebar" aria-label="Navegación principal">
        <Link to="/" aria-label="RetoFit PE, ir al Dashboard" className="app-sidebar-brand" onClick={closeDrawer}>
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
          {desktopNavigation.map(({ label, to, icon: Icon, key }) => (
            <Link key={key} to={to} aria-current={active === key ? 'page' : undefined} onClick={closeDrawer}>
              <Icon size={17} strokeWidth={1.9} />
              {label}
            </Link>
          ))}
        </nav>
        <Link className="sidebar-quick" to="/nutrition?tab=ingredients" onClick={closeDrawer}>
          <Plus size={17} strokeWidth={2.5} /> Registro rápido
        </Link>
        {logoutError && <p role="status" className="mb-2 text-[10px] text-rose-300">{logoutError}</p>}
        <div className="sidebar-footer">
          <Link to="/profile" onClick={closeDrawer}><UserRound size={15} /> Mi perfil</Link>
          <button type="button" className="sidebar-logout" onClick={handleLogout} aria-label="Cerrar sesión">
            <LogOut size={15} /> Salir
          </button>
        </div>
      </aside>

      <div className={`app-shell-content ${pathname === '/assistant' ? 'assistant-shell-content' : ''}`}>
        {children}
      </div>

      <nav className="mobile-nav" aria-label="Navegación móvil">
        {navigation.map(({ label, to, icon: Icon, key }) => (
          <Link key={key} to={to} aria-current={active === key ? 'page' : undefined} aria-label={label} onClick={closeDrawer}>
            <Icon size={19} strokeWidth={1.9} />
            <span>{key === 'nutrition' ? 'Comidas' : key === 'training' ? 'Entreno' : key === 'progress' ? 'Progreso' : key === 'assistant' ? 'Coach' : key === 'profile' ? 'Perfil' : 'Inicio'}</span>
          </Link>
        ))}
      </nav>
      <NotificationBell />
    </div>
  )
}
