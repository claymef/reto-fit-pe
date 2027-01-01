import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

const weightFormat = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 1 })

function formatDate(value) {
  return new Intl.DateTimeFormat('es-PE', {
    day: 'numeric',
    month: 'short',
    timeZone: 'UTC',
  }).format(new Date(`${value}T00:00:00Z`))
}

export function WeightProgressChart({ weighIns, goalWeight }) {
  const orderedWeighIns = [...weighIns].sort((first, second) => (
    first.date.localeCompare(second.date)
    || first.created_at.localeCompare(second.created_at)
    || first.id - second.id
  ))

  return (
    <section aria-label="Gráfico de progreso de peso" className="rounded-2xl border border-stone-100 bg-white p-4 sm:p-5">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
        <div>
          <h2 className="font-semibold text-stone-900">Evolución de tu peso</h2>
          <p className="mt-1 text-xs text-stone-500">Cada punto representa un pesaje registrado.</p>
        </div>
        {goalWeight != null && <p className="text-xs font-medium text-accent">Meta: {weightFormat.format(goalWeight)} kg</p>}
      </div>
      {orderedWeighIns.length === 0 ? (
        <p className="rounded-xl bg-stone-50 px-4 py-8 text-center text-sm text-stone-500">Registra tu primer pesaje para ver tu progreso.</p>
      ) : (
        <>
          <div className="h-64 w-full" role="img" aria-label="Gráfico de pesajes en orden cronológico">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={orderedWeighIns} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
                <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="4 4" />
                <XAxis dataKey="date" tickFormatter={formatDate} tick={{ fontSize: 11, fill: 'var(--text-secondary)' }} />
                <YAxis domain={['dataMin - 2', 'dataMax + 2']} tick={{ fontSize: 11, fill: 'var(--text-secondary)' }} width={42} />
                <Tooltip
                  contentStyle={{ background: 'var(--tooltip-surface)', border: '1px solid var(--tooltip-border)', borderRadius: 12, color: 'var(--text-primary)', fontSize: 11 }}
                  labelFormatter={formatDate}
                  formatter={(value) => [`${weightFormat.format(value)} kg`, 'Peso']}
                />
                {goalWeight != null && <ReferenceLine y={goalWeight} stroke="var(--carbs)" strokeDasharray="5 5" label={{ value: 'Meta', fill: 'var(--carbs)', fontSize: 10 }} />}
                <Line type="monotone" dataKey="weight_kg" name="Peso" stroke="var(--energy)" strokeWidth={3} dot={{ r: 4, fill: 'var(--energy)' }} activeDot={{ r: 6, fill: 'var(--energy)' }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
          <ol aria-label="Pesajes graficados" className="sr-only">
            {orderedWeighIns.map((item) => <li key={item.id}>{item.date}: {weightFormat.format(item.weight_kg)} kg</li>)}
          </ol>
        </>
      )}
    </section>
  )
}
