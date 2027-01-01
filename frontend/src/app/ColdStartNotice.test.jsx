import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ColdStartNotice } from './ColdStartNotice'

describe('ColdStartNotice', () => {
  afterEach(() => {
    vi.useRealTimers()
  })

  it('shows on slow-request events, can be dismissed, and hides automatically', () => {
    vi.useFakeTimers()
    const { container } = render(<ColdStartNotice />)

    expect(screen.queryByText(/El servidor se está activando/)).not.toBeInTheDocument()
    act(() => window.dispatchEvent(new Event('retofit:slow-request')))
    expect(within(container.querySelector('.cold-start-notice')).getByText(/El servidor se está activando/)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Cerrar aviso' }))
    expect(screen.queryByText(/El servidor se está activando/)).not.toBeInTheDocument()

    act(() => window.dispatchEvent(new Event('retofit:slow-request')))
    act(() => vi.advanceTimersByTime(8000))
    expect(screen.queryByText(/El servidor se está activando/)).not.toBeInTheDocument()
  })
})
