const numberFormat = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 0 })

const macros = [
  ['protein', 'Proteína', 'bg-rose-500'],
  ['carbohydrate', 'Carbohidratos', 'bg-amber-500'],
  ['fat', 'Grasas', 'bg-lime-600'],
]

export function MacroProgress({ summary }) {
  return (
    <div className="space-y-4">
      {macros.map(([key, label, barColor]) => {
        const macro = summary[key]
        const progress = macro.goal_g ? Math.min((macro.consumed_g / macro.goal_g) * 100, 100) : 0
        return (
          <div key={key}>
            <div className="mb-1.5 flex items-center justify-between gap-3 text-xs">
              <span className="font-semibold text-stone-700">{label}</span>
              <span className="text-stone-500">
                {numberFormat.format(macro.consumed_g)} / {macro.goal_g == null ? '—' : `${numberFormat.format(macro.goal_g)} g`}
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-stone-100" role="progressbar" aria-label={label} aria-valuenow={macro.goal_g ? Math.round(progress) : 0} aria-valuemin="0" aria-valuemax="100">
              <div className={`h-full rounded-full transition-all ${barColor}`} style={{ width: `${progress}%` }} />
            </div>
            {macro.remaining_g != null && macro.remaining_g < 0 && (
              <p className="mt-1 text-[11px] text-stone-400">Meta superada por {numberFormat.format(Math.abs(macro.remaining_g))} g</p>
            )}
          </div>
        )
      })}
    </div>
  )
}
