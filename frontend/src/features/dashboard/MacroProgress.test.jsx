import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { MacroProgress } from './MacroProgress'

describe('MacroProgress', () => {
  it('representa el consumo como porcentaje acotado de cada meta', () => {
    render(
      <MacroProgress
        summary={{
          protein: { goal_g: 100, consumed_g: 150, remaining_g: -50 },
          carbohydrate: { goal_g: 200, consumed_g: 100, remaining_g: 100 },
          fat: { goal_g: null, consumed_g: 5, remaining_g: null },
        }}
      />,
    )

    expect(screen.getByRole('progressbar', { name: 'Proteína' })).toHaveAttribute('aria-valuenow', '100')
    expect(screen.getByRole('progressbar', { name: 'Carbohidratos' })).toHaveAttribute('aria-valuenow', '50')
    expect(screen.getByRole('progressbar', { name: 'Grasas' })).toHaveAttribute('aria-valuenow', '0')
    expect(screen.getByText('Meta superada por 50 g')).toBeInTheDocument()
  })
})
