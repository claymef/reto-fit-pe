import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { WeightProjectionEstimator } from './WeightProjectionEstimator'

describe('WeightProjectionEstimator', () => {
  const executionForecast = {
    status: 'available',
    avg_consumed_kcal: 1900,
    avg_exercise_kcal: 400,
    planned_daily_intake_kcal: 2300,
    planned_daily_deficit_kcal: 400,
    effective_daily_deficit_kcal: 1200,
    exercise_calorie_mode: 'FIXED',
    current_weight_kg: 70,
    target_weight_kg: 65,
    goal_direction: -1,
    bmr_kcal: 1748,
    planned_days_to_goal: 97,
    planned_months_to_goal: 3.2,
    planned_target_date: '2026-06-06',
    planned_weekly_rate_kg: -0.364,
    real_execution_days_to_goal: 33,
    real_execution_months_to_goal: 1.1,
    real_execution_target_date: '2026-04-03',
    real_execution_weekly_rate_kg: -1.091,
    days_saved_or_added: 64,
    trend_label: 'faster',
    pace_health_status: 'aggressive_warning',
    pace_health_note: 'Este ritmo puede aumentar la fatiga y la pérdida muscular.',
    execution_projection_series: [
      { date: '2026-03-01', weight: 70 },
      { date: '2026-04-03', weight: 65 },
    ],
  }

  function projectionWithForecast(forecast = executionForecast, status = 'on_track') {
    return {
      status,
      message: null,
      real_weekly_rate_kg: -0.48,
      ideal_weekly_rate_kg: -0.5,
      current_gap_kg: -0.3,
      projected_target_date: '2026-10-01',
      ideal_target_date: '2026-09-20',
      target_weight_kg: 65,
      real_points: [],
      interpolated_and_trend_series: [],
      ideal_series: [],
      extrapolation_series: [],
      execution_forecast: forecast,
    }
  }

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

  it('muestra la comparación de ejecución real y el aviso de ritmo agresivo', () => {
    render(<WeightProjectionEstimator projection={projectionWithForecast()} />)

    expect(screen.getByText('Pronóstico por Ejecución Real vs. Plan')).toBeInTheDocument()
    expect(screen.getByText('Planificado · En papel')).toBeInTheDocument()
    expect(screen.getByText('Tu ritmo real')).toBeInTheDocument()
    expect(screen.getByText(/Tu meta se acorta en 64 días/)).toBeInTheDocument()
    expect(screen.getByRole('alert')).toHaveTextContent('fatiga')
    expect(screen.getByRole('checkbox', { name: 'Mostrar proyección por ejecución calórica' })).toBeChecked()
  })

  it('muestra una guía si aún no hay suficientes días de nutrición', () => {
    render(
      <WeightProjectionEstimator
        projection={projectionWithForecast({
          status: 'insufficient_logs',
          message: 'Registra comidas en al menos 3 días de los últimos 14.',
          trend_label: 'insufficient_logs',
        }, 'insufficient_data')}
      />,
    )

    expect(screen.getByText('Faltan registros')).toBeInTheDocument()
    expect(screen.getByText(/al menos 3 días/)).toBeInTheDocument()
  })

  it('recalcula localmente los días estimados al cambiar el consumo', () => {
    render(<WeightProjectionEstimator projection={projectionWithForecast()} />)
    fireEvent.click(screen.getByText('¿Y si mantengo este ritmo?'))

    const consumptionInput = screen.getByRole('spinbutton', {
      name: 'Consumo diario estimado kcal',
    })
    expect(consumptionInput).toHaveValue(1900)
    fireEvent.change(consumptionInput, { target: { value: '2400' } })

    expect(screen.getByText(/Estimación local · 55 días · 1.8 meses/)).toBeInTheDocument()
    expect(screen.getByText(/Plan original: 97 días · 3.2 meses/)).toBeInTheDocument()
  })
})
