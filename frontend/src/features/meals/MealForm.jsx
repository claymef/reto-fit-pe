import { useState } from 'react'
import { Check, X } from 'lucide-react'
import api from '../../api/client'
import { FoodSearch } from '../foods/FoodSearch'

const mealCategories = ['Desayuno', 'Almuerzo', 'Cena', 'Snack']
const numberFormat = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 1 })

function localDate() {
  return new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10)
}

export function MealForm({ initialMeal = null, onSaved, onCancel }) {
  const [date, setDate] = useState(() => initialMeal?.date || localDate())
  const [category, setCategory] = useState(() => initialMeal?.category || 'Desayuno')
  const [items, setItems] = useState(() => initialMeal?.items.map((item) => ({
    food: item.food,
    food_id: item.food.id,
    grams: String(item.grams),
  })) || [])
  const [error, setError] = useState('')
  const [isSaving, setIsSaving] = useState(false)

  function addFood(food) {
    setItems((current) => [...current, { food, food_id: food.id, grams: '100' }])
    setError('')
  }

  function updateGrams(index, value) {
    setItems((current) => current.map((item, itemIndex) => (
      itemIndex === index ? { ...item, grams: value } : item
    )))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    if (!items.length || items.some((item) => !Number.isFinite(Number(item.grams)) || Number(item.grams) <= 0)) {
      setError('Agrega al menos un alimento e indica una cantidad mayor a cero gramos.')
      return
    }

    setIsSaving(true)
    const payload = {
      date,
      category,
      items: items.map((item) => ({ food_id: item.food_id, grams: Number(item.grams) })),
    }
    try {
      const { data } = initialMeal
        ? await api.patch(`/meals/${initialMeal.id}`, payload)
        : await api.post('/meals', payload)
      onSaved(data)
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudo guardar la comida. Revisa los datos e inténtalo nuevamente.')
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="text-xs font-medium text-stone-600">
          Tiempo de comida
          <select value={category} onChange={(event) => setCategory(event.target.value)} className="mt-1.5 w-full rounded-xl border border-stone-200 bg-white px-3 py-2.5 text-sm text-stone-800">
            {mealCategories.map((mealCategory) => <option key={mealCategory}>{mealCategory}</option>)}
          </select>
        </label>
        <label className="text-xs font-medium text-stone-600">
          Fecha
          <input type="date" value={date} onChange={(event) => setDate(event.target.value)} required className="mt-1.5 w-full rounded-xl border border-stone-200 bg-white px-3 py-2.5 text-sm text-stone-800" />
        </label>
      </div>

      <FoodSearch onSelect={addFood} />

      {items.length > 0 && (
        <ul className="divide-y divide-stone-100 rounded-2xl border border-stone-100">
          {items.map((item, index) => (
            <li key={`${item.food_id}-${index}`} className="flex items-center gap-3 p-3">
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-stone-800">{item.food.name}</p>
                <p className="mt-0.5 text-xs text-stone-500">{numberFormat.format(item.food.kcal_100g)} kcal por 100 g</p>
              </div>
              <label className="flex items-center gap-2 text-xs text-stone-500">
                <input
                  type="number"
                  aria-label={`Gramos de ${item.food.name}`}
                  min="0.1"
                  max="10000"
                  step="0.1"
                  required
                  value={item.grams}
                  onChange={(event) => updateGrams(index, event.target.value)}
                  className="w-20 rounded-lg border border-stone-200 px-2 py-2 text-sm text-stone-800"
                />
                g
              </label>
              <button type="button" aria-label={`Quitar ${item.food.name}`} onClick={() => setItems((current) => current.filter((_, itemIndex) => itemIndex !== index))} className="grid size-8 shrink-0 place-items-center rounded-lg text-stone-400 hover:bg-rose-50 hover:text-rose-600">
                <X size={16} />
              </button>
            </li>
          ))}
        </ul>
      )}

      {error && <p role="alert" className="rounded-xl bg-rose-50 px-3 py-2.5 text-xs text-rose-700">{error}</p>}
      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        {onCancel && <button type="button" onClick={onCancel} className="rounded-xl px-4 py-2.5 text-sm font-medium text-stone-600 hover:bg-stone-100">Cancelar</button>}
        <button disabled={isSaving} className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#176b49] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#12583c] disabled:opacity-60">
          <Check size={16} /> {isSaving ? 'Guardando…' : initialMeal ? 'Actualizar comida' : 'Guardar comida'}
        </button>
      </div>
    </form>
  )
}
