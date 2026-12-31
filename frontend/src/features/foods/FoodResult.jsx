import { Plus } from 'lucide-react'

const quantity = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 1 })

export function FoodResult({ food, onSelect }) {
  return (
    <article className="flex items-center justify-between gap-3 border-b border-stone-100 px-4 py-3 last:border-0">
      <div className="min-w-0">
        <h3 className="truncate text-sm font-semibold text-stone-800">{food.name}</h3>
        <p className="mt-1 text-xs text-stone-500">
          {food.dish_category || food.group_name || food.category} · {quantity.format(food.calories_kcal ?? food.kcal_100g)} kcal / 100 g
        </p>
        <p className="mt-1 text-[11px] text-stone-400">Fuente: {food.source_citation || food.source_edition}</p>
      </div>
      <button
        type="button"
        onClick={() => onSelect(food)}
        aria-label={`Agregar ${food.name}`}
        className="grid size-9 shrink-0 place-items-center rounded-xl bg-green-50 text-[#176b49] transition hover:bg-green-100"
      >
        <Plus size={18} />
      </button>
    </article>
  )
}
