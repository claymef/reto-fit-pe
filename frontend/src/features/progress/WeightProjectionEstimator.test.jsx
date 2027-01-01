import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { WeightProjectionEstimator } from './WeightProjectionEstimator'

describe('WeightProjectionEstimator', () => {
  it('muestra el estado insufficient_data sin graficar proyección', () => {
    render(
      <WeightProjectionEstimator
        projection={{
          status: 'insufficient_data',
          message: 'Registra al menos 3 pesajes separados por 7 días para obtener una proyección.',
          real_weekly_rate_kg: null,
          ideal_weekly_rate_kg: -0.5,
          current_gap_kg: null,
          projected_target_date: null,
          ideal_target_date: null,
          real_points: [],
          interpolated_and_trend_series: [],
          ideal_series: [],
          extrapolation_series: [],
          target_weight_kg: 65,
        }}
      />,
    )

    expect(screen.getByText('Necesitas más pesajes')).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('Registra al menos 3 pesajes')
  })

  it('muestra KPIs y leyenda cuando existe una proyección', () => {
    render(
      <WeightProjectionEstimator
        projection={{
          status: 'on_track',
          message: null,
          real_weekly_rate_kg: -0.48,
          ideal_weekly_rate_kg: -0.5,
          current_gap_kg: -0.3,
          projected_target_date: '2026-10-01',
          ideal_target_date: '2026-09-20',
          caloric_implied_weekly_rate_kg: -0.42,
          target_weight_kg: 65,
          real_points: [{ date: '2026-03-01', weight: 72 }],
          interpolated_and_trend_series: [{ date: '2026-03-01', trend_weight: 72 }],
          ideal_series: [{ date: '2026-03-01', weight: 72 }],
          extrapolation_series: [{ date: '2026-10-01', weight: 65 }],
        }}
      />,
    )

    expect(screen.getByText('Ritmo real / ideal')).toBeInTheDocument()
    expect(screen.getByText('Brecha actual')).toBeInTheDocument()
    expect(screen.getByLabelText('Leyenda del gráfico')).toBeInTheDocument()
  })
})
