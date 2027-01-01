import { useState } from 'react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

const numberFormat = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 1 })
const dateFormat = new Intl.DateTimeFormat('es-PE', { day: 'numeric', month: 'short', timeZone: 'UTC' })
const durationDaysPerMonth = 30.4375

function formatDuration(days, months) {
  if (days == null || months == null) return 'Sin fecha estimada'
  return `${days} ${days === 1 ? 'día' : 'días'} · ${numberFormat.format(months)} ${months === 1 ? 'mes' : 'meses'}`
}

function daysToGoal(currentWeight, targetWeight, dailyDeficit, direction) {
  if (currentWeight == null || targetWeight == null || !direction) return null
  const remaining = direction < 0
    ? currentWeight - targetWeight
    : targetWeight - currentWeight
  const aligned = (direction < 0 && dailyDeficit > 0) || (direction > 0 && dailyDeficit < 0)
  if (remaining <= 0) return 0
  if (!aligned) return null
  return Math.ceil((remaining * 7700) / Math.abs(dailyDeficit))
}

function signedWeeklyRate(dailyDeficit) {
  return (-dailyDeficit * 7) / 7700
}

const healthWarning = 'Este ritmo puede aumentar la fatiga y la pérdida muscular. Mantén un déficit sostenible.'

function formatDate(value) {
  if (!value) return '—'
  return dateFormat.format(new Date(`${value}T00:00:00Z`))
}

function statusCopy(status) {
  const labels = {
    insufficient_data: 'Necesitas más pesajes',
    goal_reached: 'Meta alcanzada',
    stalled_or_opposite: 'Ritmo estancado u opuesto',
    on_track: 'En ritmo',
    slower_than_ideal: 'Más lento que el plan',
    faster_than_ideal: 'Más rápido que el plan',
  }
  return labels[status] || 'Estimación disponible'
}

function ExecutionForecast({ forecast }) {
  const [consumedInput, setConsumedInput] = useState(
    forecast.avg_consumed_kcal ?? forecast.planned_daily_intake_kcal ?? '',
  )
  const [exerciseInput, setExerciseInput] = useState(forecast.avg_exercise_kcal ?? 0)
  const insufficientLogs = forecast.status === 'insufficient_logs'
  const compensation = {
    FIXED: 0,
    HALF: 0.5,
    FULL: 1,
  }[forecast.exercise_calorie_mode] ?? 0
  const simulatedConsumed = consumedInput === '' ? null : Number(consumedInput)
  const simulatedExercise = Number(exerciseInput)
  const simulatedDeficit = simulatedConsumed == null
    ? null
    : (
      Number(forecast.planned_daily_deficit_kcal || 0)
      + Number(forecast.planned_daily_intake_kcal || 0)
      - simulatedConsumed
      + simulatedExercise * (1 - compensation)
    )
  const simulatedDays = daysToGoal(
    forecast.current_weight_kg,
    forecast.target_weight_kg,
    simulatedDeficit,
    forecast.goal_direction,
  )
  const simulatedMonths = simulatedDays == null
    ? null
    : Number((simulatedDays / durationDaysPerMonth).toFixed(1))
  const simulatedWeeklyRate = simulatedDeficit == null ? null : signedWeeklyRate(simulatedDeficit)
  const minimumIntake = Math.max(1200, Number(forecast.bmr_kcal || 0))
  const simulatedNeedsWarning = (
    simulatedConsumed != null
    && (
      simulatedConsumed < minimumIntake
      || (forecast.goal_direction < 0 && simulatedWeeklyRate < -1)
    )
  )
  const simulatorValuesChanged = (
    simulatedConsumed !== forecast.avg_consumed_kcal
    || simulatedExercise !== (forecast.avg_exercise_kcal ?? 0)
  )

  return (
    <section
      className="mt-5 rounded-[1.5rem] border p-4 sm:p-5"
      style={{ background: 'var(--surface)', borderColor: 'var(--line)' }}
      aria-labelledby="execution-forecast-heading"
    >
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-1">
          <span className="card-kicker">Últimos 14 días</span>
          <h3 className="card-title" id="execution-forecast-heading">
            Pronóstico por Ejecución Real vs. Plan
          </h3>
        </div>
        {forecast.trend_label && (
          <span className="streak-badge">
            {{
              faster: 'Más rápido',
              on_plan: 'En el plan',
              slower: 'Más lento',
              moving_away: 'En dirección opuesta',
              goal_reached: 'Meta alcanzada',
              insufficient_logs: 'Faltan registros',
            }[forecast.trend_label] || forecast.trend_label}
          </span>
        )}
      </div>

      {insufficientLogs ? (
        <p
          className="rounded-xl px-4 py-4 text-sm"
          style={{ background: 'var(--surface-soft)', color: 'var(--text-secondary)' }}
          role="status"
        >
          {forecast.message || 'Registra comidas en al menos 3 días de los últimos 14 para ver cómo tu ritmo real cambia el tiempo hacia tu meta.'}
        </p>
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-2">
            <article
              className="rounded-2xl border p-4"
              style={{ background: 'var(--surface-soft)', borderColor: 'var(--line)' }}
            >
              <p className="text-xs font-semibold uppercase tracking-wide" style={{ color: 'var(--text-secondary)' }}>
                Planificado · En papel
              </p>
              <p className="mt-3 text-sm" style={{ color: 'var(--text-secondary)' }}>
                Meta diaria fija
              </p>
              <p className="font-semibold" style={{ color: 'var(--text-primary)' }}>
                {forecast.planned_daily_intake_kcal == null ? '—' : `${numberFormat.format(forecast.planned_daily_intake_kcal)} kcal`}
              </p>
              <p className="mt-2 text-sm" style={{ color: 'var(--text-secondary)' }}>
                Ritmo · {numberFormat.format(forecast.planned_weekly_rate_kg ?? 0)} kg/sem
              </p>
              <p className="mt-1 text-lg font-bold" style={{ color: 'var(--text-primary)' }}>
                {formatDuration(forecast.planned_days_to_goal, forecast.planned_months_to_goal)}
              </p>
            </article>
            <article
              className="rounded-2xl border p-4"
              style={{ background: 'var(--surface-soft)', borderColor: 'var(--energy-border)' }}
            >
              <p className="text-xs font-semibold uppercase tracking-wide" style={{ color: 'var(--text-secondary)' }}>
                Tu ritmo real
              </p>
              <p className="mt-3 text-sm" style={{ color: 'var(--text-secondary)' }}>
                {forecast.avg_consumed_kcal == null ? 'Ingesta promedio' : `Ingesta promedio · ${numberFormat.format(forecast.avg_consumed_kcal)} kcal`}
              </p>
              <p className="text-sm" style={{ color: 'var(--text-secondary)' }}>
                Ejercicio promedio · {numberFormat.format(forecast.avg_exercise_kcal ?? 0)} kcal
              </p>
              <p className="mt-2 text-sm" style={{ color: 'var(--text-secondary)' }}>
                Ritmo · {numberFormat.format(forecast.real_execution_weekly_rate_kg ?? 0)} kg/sem
              </p>
              <p className="mt-1 text-lg font-bold" style={{ color: 'var(--text-primary)' }}>
                {formatDuration(
                  forecast.real_execution_days_to_goal,
                  forecast.real_execution_months_to_goal,
                )}
              </p>
            </article>
          </div>

          <p
            className="mt-3 rounded-xl px-4 py-3 text-sm font-semibold"
            style={{ background: 'var(--energy-soft)', color: 'var(--energy)' }}
            role="status"
          >
            {forecast.trend_label === 'goal_reached'
              ? '¡Meta alcanzada!'
              : forecast.days_saved_or_added > 0
                ? `Tu meta se acorta en ${forecast.days_saved_or_added} días (~${numberFormat.format(forecast.days_saved_or_added / durationDaysPerMonth)} meses).`
                : forecast.days_saved_or_added < 0
                  ? `Tu meta se alarga en ${Math.abs(forecast.days_saved_or_added)} días.`
                  : forecast.trend_label === 'moving_away'
                    ? 'El balance actual te aleja de la meta; las fechas no se pueden estimar.'
                    : 'Tu ejecución está alineada con el plan.'}
          </p>

          {forecast.pace_health_status === 'aggressive_warning' && (
            <p
              className="mt-3 rounded-xl border px-4 py-3 text-sm"
              style={{
                background: 'var(--training-soft)',
                borderColor: 'var(--training-border)',
                color: 'var(--training)',
              }}
              role="alert"
            >
              {forecast.pace_health_note || healthWarning}
            </p>
          )}

          <details className="mt-4 rounded-xl border p-4" style={{ borderColor: 'var(--line)' }}>
            <summary className="cursor-pointer font-semibold" style={{ color: 'var(--text-primary)' }}>
              ¿Y si mantengo este ritmo?
            </summary>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <label className="flex flex-col gap-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
                Consumo diario estimado (kcal)
                <input
                  aria-label="Consumo diario estimado kcal"
                  type="number"
                  min="0"
                  step="50"
                  value={consumedInput}
                  onChange={(event) => setConsumedInput(event.target.value)}
                  className="min-h-11 rounded-xl border px-3"
                  style={{
                    background: 'var(--input-surface)',
                    borderColor: 'var(--line)',
                    color: 'var(--text-primary)',
                  }}
                />
              </label>
              <label className="flex flex-col gap-1 text-sm" style={{ color: 'var(--text-secondary)' }}>
                Ejercicio diario estimado (kcal)
                <input
                  aria-label="Ejercicio diario estimado kcal"
                  type="number"
                  min="0"
                  step="50"
                  value={exerciseInput}
                  onChange={(event) => setExerciseInput(event.target.value)}
                  className="min-h-11 rounded-xl border px-3"
                  style={{
                    background: 'var(--input-surface)',
                    borderColor: 'var(--line)',
                    color: 'var(--text-primary)',
                  }}
                />
              </label>
            </div>
            <p className="mt-4 text-sm" style={{ color: 'var(--text-secondary)' }}>
              Estimación local · {formatDuration(simulatedDays, simulatedMonths)}
              {forecast.planned_days_to_goal != null
                ? ` · Plan original: ${formatDuration(forecast.planned_days_to_goal, forecast.planned_months_to_goal)}`
                : ''}
            </p>
            {simulatedNeedsWarning && simulatorValuesChanged && (
              <p
                className="mt-2 rounded-lg px-3 py-2 text-xs"
                style={{ background: 'var(--training-soft)', color: 'var(--training)' }}
                role="alert"
              >
                {healthWarning}
              </p>
            )}
          </details>
        </>
      )}
    </section>
  )
}

export function WeightProjectionEstimator({ projection }) {
  const [showExecutionProjection, setShowExecutionProjection] = useState(true)
  if (!projection) return null
  const executionSeries = projection.execution_forecast?.execution_projection_series || []
  const trendByDate = new Map(
    (projection.interpolated_and_trend_series || []).map((point) => [point.date, point]),
  )
  const idealByDate = new Map((projection.ideal_series || []).map((point) => [point.date, point]))
  const extrapolationByDate = new Map((projection.extrapolation_series || []).map((point) => [point.date, point]))
  const executionByDate = new Map(executionSeries.map((point) => [point.date, point]))
  const dates = new Set([
    ...trendByDate.keys(),
    ...idealByDate.keys(),
    ...extrapolationByDate.keys(),
    ...(showExecutionProjection ? executionByDate.keys() : []),
  ])
  const chartData = [...dates].sort().map((date) => ({
    date,
    trend: trendByDate.get(date)?.trend_weight,
    ideal: idealByDate.get(date)?.weight,
    projection: extrapolationByDate.get(date)?.weight,
    execution: showExecutionProjection ? executionByDate.get(date)?.weight : undefined,
  }))
  const realPoints = (projection.real_points || []).map((point) => ({
    date: point.date,
    weight: point.weight,
  }))

  return (
    <section className="mt-5 rounded-[1.75rem] border border-stone-100 bg-white p-4 sm:p-5" aria-labelledby="weight-estimator-heading">
      <div className="card-heading mb-4">
        <div>
          <span className="card-kicker">Pronóstico</span>
          <h2 className="card-title" id="weight-estimator-heading">Estimador de Meta: Real vs. Ideal</h2>
        </div>
        <span className="streak-badge">{statusCopy(projection.status)}</span>
      </div>

      {projection.execution_forecast && (
        <ExecutionForecast
          key={[
            projection.execution_forecast.avg_consumed_kcal,
            projection.execution_forecast.avg_exercise_kcal,
            projection.execution_forecast.planned_daily_intake_kcal,
            projection.execution_forecast.exercise_calorie_mode,
            projection.execution_forecast.current_weight_kg,
            projection.execution_forecast.target_weight_kg,
          ].join(':')}
          forecast={projection.execution_forecast}
        />
      )}

      {projection.status === 'insufficient_data' ? (
        <p className="rounded-xl bg-stone-50 px-4 py-6 text-center text-sm text-stone-500" role="status">
          {projection.message}
        </p>
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <article className="rounded-2xl border border-stone-100 bg-stone-50 p-3">
              <p className="text-[10px] uppercase text-stone-500">Ritmo real / ideal</p>
              <p className="mt-1 font-semibold text-stone-900">{numberFormat.format(projection.real_weekly_rate_kg ?? 0)} / {numberFormat.format(projection.ideal_weekly_rate_kg ?? 0)} kg/sem</p>
            </article>
            <article className="rounded-2xl border border-stone-100 bg-stone-50 p-3">
              <p className="text-[10px] uppercase text-stone-500">Brecha actual</p>
              <p className="mt-1 font-semibold text-stone-900">{projection.current_gap_kg == null ? '—' : `${numberFormat.format(projection.current_gap_kg)} kg`}</p>
            </article>
            <article className="rounded-2xl border border-stone-100 bg-stone-50 p-3">
              <p className="text-[10px] uppercase text-stone-500">Fecha real</p>
              <p className="mt-1 font-semibold text-stone-900">{formatDate(projection.projected_target_date)}</p>
            </article>
            <article className="rounded-2xl border border-stone-100 bg-stone-50 p-3">
              <p className="text-[10px] uppercase text-stone-500">Fecha ideal</p>
              <p className="mt-1 font-semibold text-stone-900">{formatDate(projection.ideal_target_date)}</p>
            </article>
          </div>

          {projection.message && <p className="mt-3 text-xs text-stone-500">{projection.message}</p>}
          {projection.caloric_implied_weekly_rate_kg != null && (
            <p className="mt-2 text-xs text-stone-500">
              Estimación calórica registrada: {numberFormat.format(projection.caloric_implied_weekly_rate_kg)} kg/sem.
            </p>
          )}

          <div className="mt-4 h-72 w-full" role="img" aria-label="Gráfico comparativo de peso real, ideal y proyección">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
                <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="4 4" />
                <XAxis dataKey="date" tickFormatter={formatDate} tick={{ fontSize: 10, fill: 'var(--text-secondary)' }} />
                <YAxis tick={{ fontSize: 10, fill: 'var(--text-secondary)' }} width={42} domain={['dataMin - 2', 'dataMax + 2']} />
                <Tooltip
                  contentStyle={{ background: 'var(--tooltip-surface)', border: '1px solid var(--tooltip-border)', borderRadius: 12, color: 'var(--text-primary)', fontSize: 11 }}
                  labelFormatter={formatDate}
                />
                {projection.target_weight_kg != null && (
                  <ReferenceLine y={projection.target_weight_kg} stroke="var(--carbs)" strokeDasharray="6 5" label={{ value: 'Meta', fill: 'var(--carbs)', fontSize: 10 }} />
                )}
                <Line type="monotone" dataKey="trend" name="Tendencia real" stroke="var(--energy)" strokeWidth={3} dot={false} connectNulls />
                <Line type="monotone" dataKey="ideal" name="Ideal" stroke="var(--protein)" strokeWidth={2} strokeDasharray="7 5" dot={false} connectNulls />
                {projection.extrapolation_series?.length > 0 && (
                  <Line type="monotone" dataKey="projection" name="Proyección real" stroke="var(--training)" strokeWidth={2} strokeDasharray="3 5" dot={false} connectNulls />
                )}
                {showExecutionProjection && executionSeries.length > 0 && (
                  <Line
                    type="monotone"
                    dataKey="execution"
                    name="Proyección por ejecución calórica"
                    stroke="var(--carbs)"
                    strokeWidth={2}
                    strokeDasharray="2 4"
                    dot={false}
                    connectNulls
                  />
                )}
                <Scatter name="Pesaje real" data={realPoints} dataKey="weight" fill="var(--energy)" />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-4 text-[10px]" style={{ color: 'var(--text-secondary)' }} aria-label="Leyenda del gráfico">
            <span>● Tendencia real</span><span>◆ Pesajes reales</span><span>╌ Ideal</span><span>┄ Proyección</span>
            {executionSeries.length > 0 && (
              <label className="inline-flex min-h-11 items-center gap-2">
                <input
                  type="checkbox"
                  checked={showExecutionProjection}
                  onChange={(event) => setShowExecutionProjection(event.target.checked)}
                  aria-label="Mostrar proyección por ejecución calórica"
                />
                <span>─ Ejecución calórica</span>
              </label>
            )}
          </div>
        </>
      )}
    </section>
  )
}
