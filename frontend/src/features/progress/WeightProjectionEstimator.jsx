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

export function WeightProjectionEstimator({ projection }) {
  if (!projection) return null
  const trendByDate = new Map(
    (projection.interpolated_and_trend_series || []).map((point) => [point.date, point]),
  )
  const idealByDate = new Map((projection.ideal_series || []).map((point) => [point.date, point]))
  const extrapolationByDate = new Map((projection.extrapolation_series || []).map((point) => [point.date, point]))
  const dates = new Set([
    ...trendByDate.keys(),
    ...idealByDate.keys(),
    ...extrapolationByDate.keys(),
  ])
  const chartData = [...dates].sort().map((date) => ({
    date,
    trend: trendByDate.get(date)?.trend_weight,
    ideal: idealByDate.get(date)?.weight,
    projection: extrapolationByDate.get(date)?.weight,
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
                <Scatter name="Pesaje real" data={realPoints} dataKey="weight" fill="var(--energy)" />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-3 flex flex-wrap gap-4 text-[10px] text-stone-500" aria-label="Leyenda del gráfico">
            <span>● Tendencia real</span><span>◆ Pesajes reales</span><span>╌ Ideal</span><span>┄ Proyección</span>
          </div>
        </>
      )}
    </section>
  )
}
