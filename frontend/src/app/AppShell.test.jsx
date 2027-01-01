import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AppShell } from './AppShell'

vi.mock('../auth/useAuth', () => ({
  useAuth: () => ({
    profile: { daily_calorie_goal_kcal: 1800 },
    logout: vi.fn(),
  }),
}))

function CurrentPath() {
  const { pathname, search } = useLocation()
  return <output data-testid="current-path">{pathname}{search}</output>
}

function renderShell() {
  return render(
    <MemoryRouter initialEntries={['/']}>
      <AppShell><main>Vista actual</main></AppShell>
      <CurrentPath />
    </MemoryRouter>,
  )
}

describe('AppShell theme and navigation controls', () => {
  beforeEach(() => {
    window.localStorage.clear()
    document.documentElement.dataset.theme = 'dark'
    document.documentElement.style.colorScheme = 'dark'
  })

  it('switches and persists both themes', () => {
    const { container, unmount } = renderShell()
    const toggle = container.querySelector('.desktop-theme-toggle')

    const brandCopies = container.querySelectorAll('.brand-copy')
    expect(brandCopies).toHaveLength(2)
    for (const brandCopy of brandCopies) {
      expect(brandCopy.children[0]).toHaveTextContent('RetoFit PE')
      expect(brandCopy.children[1]).toHaveTextContent('Tu progreso, a tu ritmo')
    }
    expect(toggle).toHaveAttribute('aria-label', 'Cambiar a tema claro')
    fireEvent.click(toggle)
    expect(document.documentElement.dataset.theme).toBe('light')
    expect(window.localStorage.getItem('retofit-theme')).toBe('light')
    expect(toggle).toHaveAttribute('aria-label', 'Cambiar a tema oscuro')
    expect(container.querySelector('.mobile-theme-toggle')).toHaveAttribute('aria-label', 'Cambiar a tema oscuro')

    fireEvent.click(toggle)
    expect(document.documentElement.dataset.theme).toBe('dark')
    expect(window.localStorage.getItem('retofit-theme')).toBe('dark')

    unmount()
    document.documentElement.dataset.theme = 'light'
    const { container: restored } = renderShell()
    expect(restored.querySelector('.desktop-theme-toggle')).toHaveAttribute('aria-label', 'Cambiar a tema oscuro')
  })

  it('collapses the desktop sidebar and restores its saved preference', () => {
    const { container, unmount } = renderShell()
    const toggle = container.querySelector('.desktop-menu-toggle')

    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    fireEvent.click(toggle)
    expect(container.querySelector('.app-shell')).toHaveClass('app-shell--sidebar-collapsed')
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(window.localStorage.getItem('retofit-sidebar-collapsed')).toBe('true')

    unmount()
    const { container: restored } = renderShell()
    expect(restored.querySelector('.app-shell')).toHaveClass('app-shell--sidebar-collapsed')
  })

  it('opens the mobile drawer and closes it with Escape, outside click, or route selection', () => {
    const { container } = renderShell()
    const menuToggle = container.querySelector('.mobile-menu-toggle')

    fireEvent.click(menuToggle)
    expect(container.querySelector('.app-shell')).toHaveClass('app-shell--drawer-open')
    expect(menuToggle).toHaveAttribute('aria-expanded', 'true')
    fireEvent.keyDown(window, { key: 'Escape' })
    expect(container.querySelector('.app-shell')).not.toHaveClass('app-shell--drawer-open')

    fireEvent.click(menuToggle)
    fireEvent.click(container.querySelector('.sidebar-backdrop'))
    expect(container.querySelector('.app-shell')).not.toHaveClass('app-shell--drawer-open')

    fireEvent.click(menuToggle)
    fireEvent.click(within(container.querySelector('#app-sidebar')).getByRole('link', { name: 'Nutrición' }))
    expect(screen.getByTestId('current-path')).toHaveTextContent('/nutrition?tab=ingredients')
    expect(container.querySelector('.app-shell')).not.toHaveClass('app-shell--drawer-open')
  })

})
