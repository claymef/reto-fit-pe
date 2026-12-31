import { useState } from 'react'
import { Pencil, Trash2 } from 'lucide-react'
import api from '../../api/client'

const numberFormat = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 1 })

export function MealList({ meals, onEdit, onDeleted }) {
  const [deletingId, setDeletingId] = useState(null)
  const [error, setError] = useState('')

  async function removeMeal(meal) {
    setError('')
    setDeletingId(meal.id)
    try {
      await api.delete(`/nutrition/meals/${meal.id}`)
      onDeleted(meal.id)
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudo eliminar la comida. Inténtalo nuevamente.')
    } finally {
      setDeletingId(null)
    }
  }

  if (!meals.length) {
    return <p className="rounded-2xl border border-dashed border-stone-300 px-4 py-7 text-center text-sm text-stone-500">Aún no has registrado comidas para este día.</p>
  }

  return (
    <div className="space-y-3">
      {error && <p role="alert" className="rounded-xl bg-rose-50 px-3 py-2.5 text-xs text-rose-700">{error}</p>}
      {meals.map((meal) => {
        const totals = meal.items.reduce((sum, item) => ({
          kcal: sum.kcal + item.kcal_total,
          protein: sum.protein + item.protein_total_g,
        }), { kcal: 0, protein: 0 })
        return (
          <article key={meal.id} className="rounded-2xl border border-stone-100 bg-white p-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-[#258158]">{meal.category}</p>
                <p className="mt-1 text-sm font-semibold text-stone-900">{numberFormat.format(totals.kcal)} kcal</p>
              </div>
              <div className="flex gap-1">
                <button type="button" onClick={() => onEdit(meal)} aria-label={`Editar ${meal.category}`} className="grid size-8 place-items-center rounded-lg text-stone-400 hover:bg-stone-100 hover:text-stone-700"><Pencil size={15} /></button>
                <button type="button" onClick={() => removeMeal(meal)} disabled={deletingId === meal.id} aria-label={`Eliminar ${meal.category}`} className="grid size-8 place-items-center rounded-lg text-stone-400 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-50"><Trash2 size={15} /></button>
              </div>
            </div>
            <ul className="mt-3 space-y-1.5">
              {meal.items.map((item) => (
                <li key={item.id} className="flex justify-between gap-3 text-xs text-stone-600">
                  <span className="truncate">{item.food.name} · {numberFormat.format(item.grams)} g</span>
                  <span className="shrink-0">{numberFormat.format(item.kcal_total)} kcal</span>
                </li>
              ))}
            </ul>
            <p className="mt-3 border-t border-stone-100 pt-2 text-xs text-stone-500">Proteína: {numberFormat.format(totals.protein)} g</p>
          </article>
        )
      })}
    </div>
  )
}
