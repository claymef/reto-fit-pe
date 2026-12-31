const numberFormat = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 0 })

const macros = [
  ['protein', 'Proteína', 'protein'],
  ['carbohydrate', 'Carbohidratos', 'carbs'],
  ['fat', 'Grasas', 'fat'],
]

export function MacroProgress({ summary }) {
  return (
    <div className="macro-list">
      {macros.map(([key, label, tone]) => {
        const macro = summary[key]
        const progress = macro.goal_g ? Math.min((macro.consumed_g / macro.goal_g) * 100, 100) : 0
        return (
          <div className="macro-item" key={key}>
            <div className="macro-heading">
              <span className={`macro-label ${tone}`}>{label}</span>
              <span className="macro-value">
                {numberFormat.format(macro.consumed_g)} <span className="macro-muted">/ {macro.goal_g == null ? '—' : `${numberFormat.format(macro.goal_g)} g`}</span>
              </span>
            </div>
            <div
              className="macro-track"
              role="progressbar"
              aria-label={label}
              aria-valuenow={macro.goal_g ? Math.round(progress) : 0}
              aria-valuemin="0"
              aria-valuemax="100"
            >
              <div className={`macro-fill ${tone}`} style={{ width: `${progress}%` }} />
            </div>
            {macro.goal_g != null && <p className="macro-percent">{Math.round(progress)}% del objetivo diario</p>}
            {key === 'protein' && macro.goal_g != null && macro.remaining_g > 0 && (
              <p className="macro-note">Aún faltan {numberFormat.format(macro.remaining_g)} g para tu objetivo.</p>
            )}
            {macro.remaining_g != null && macro.remaining_g < 0 && (
              <p className="macro-note">Meta superada por {numberFormat.format(Math.abs(macro.remaining_g))} g</p>
            )}
          </div>
        )
      })}
    </div>
  )
}
