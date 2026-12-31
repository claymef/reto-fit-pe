import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { WeightProgressChart } from './WeightProgressChart'

describe('WeightProgressChart', () => {
  it('ordena las mediciones por fecha y muestra la referencia de peso meta', () => {
    render(
      <WeightProgressChart
        goalWeight={65}
        weighIns={[
          { id: 2, date: '2026-03-10', weight_kg: 72.5, created_at: '2026-03-10T09:00:00Z' },
          { id: 1, date: '2026-03-01', weight_kg: 73, created_at: '2026-03-01T09:00:00Z' },
        ]}
      />,
    )

    const orderedEntries = within(screen.getByRole('list', { name: 'Pesajes graficados' }))
      .getAllByRole('listitem')
    expect(orderedEntries[0]).toHaveTextContent('2026-03-01: 73 kg')
    expect(orderedEntries[1]).toHaveTextContent('2026-03-10: 72.5 kg')
    expect(screen.getByText('Meta: 65 kg')).toBeInTheDocument()
  })

  it('informa cuando aún no hay registros', () => {
    render(<WeightProgressChart weighIns={[]} goalWeight={null} />)

    expect(screen.getByText('Registra tu primer pesaje para ver tu progreso.')).toBeInTheDocument()
  })
})
