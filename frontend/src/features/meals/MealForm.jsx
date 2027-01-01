import { useState } from 'react'
import { Check, X } from 'lucide-react'
import api from '../../api/client'
import { BarcodeFoodModal } from './BarcodeFoodModal'
import { FoodSearch } from '../foods/FoodSearch'
import { RecipeManager } from './RecipeManager'

const mealCategories = ['Desayuno', 'Almuerzo', 'Cena', 'Snack']
const tabs = [
  { id: 'prepared', label: 'Platos peruanos (TPCA)' },
  { id: 'ingredients', label: 'Alimentos individuales' },
  { id: 'recipes', label: 'Mis recetas' },
  { id: 'packaged', label: 'Escanear / Empaquetado' },
]
const numberFormat = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 1 })

function localDate() {
  return new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10)
}

export function MealForm({ initialMeal = null, initialTab = 'ingredients', activeTab, onTabChange, onSaved, onCancel }) {
  const [date, setDate] = useState(() => initialMeal?.date || localDate())
  const [category, setCategory] = useState(() => initialMeal?.category || 'Desayuno')
  const [uncontrolledTab, setUncontrolledTab] = useState(initialTab)
  const tab = activeTab ?? uncontrolledTab
  const [items, setItems] = useState(() => initialMeal?.items.map((item) => ({
    food: item.food,
    food_id: item.food.id,
    grams: String(item.grams),
    portionMode: item.food.is_prepared_dish ? 'custom' : null,
  })) || [])
  const [error, setError] = useState('')
  const [isSaving, setIsSaving] = useState(false)

  function selectTab(nextTab) {
    if (activeTab == null) setUncontrolledTab(nextTab)
    onTabChange?.(nextTab)
  }
  function addFood(food) {
    const isPrepared = Boolean(food.is_prepared_dish)
    setItems((current) => [...current, {
      food,
      food_id: food.id,
      grams: String(food.default_portion_grams || (isPrepared ? 250 : 100)),
      portionMode: isPrepared ? 'standard' : null,
    }])
    setError('')
  }

  function updateGrams(index, value) {
    setItems((current) => current.map((item, itemIndex) => (
      itemIndex === index
        ? { ...item, grams: value, portionMode: item.food.is_prepared_dish ? 'custom' : item.portionMode }
        : item
    )))
  }

  function updatePortion(index, mode) {
    setItems((current) => current.map((item, itemIndex) => {
      if (itemIndex !== index) return item
      const standard = Number(item.food.default_portion_grams || 250)
      return {
        ...item,
        portionMode: mode,
        grams: mode === 'half' ? String(standard / 2) : mode === 'standard' ? String(standard) : item.grams,
      }
    }))
  }

  async function registerRecipe(recipeId) {
    setError('')
    setIsSaving(true)
    try {
      const { data } = await api.post('/nutrition/meals/from-recipe', {
        recipe_id: recipeId,
        servings_consumed: 1,
        meal_type: category,
        date,
      })
      onSaved(data)
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudo registrar la receta.')
    } finally {
      setIsSaving(false)
    }
  }

  async function registerPackagedFood(food, grams) {
    setError('')
    if (!Number.isFinite(Number(grams)) || Number(grams) <= 0) {
      setError('Indica una cantidad mayor a cero gramos o mililitros.')
      return
    }
    const nextItems = [
      ...items,
      { food, food_id: food.id, grams: String(grams) },
    ]
    const payload = {
      date,
      category,
      items: nextItems.map((item) => ({
        food_id: item.food_id,
        grams: Number(item.grams),
      })),
    }
    setIsSaving(true)
    try {
      const { data } = initialMeal
        ? await api.patch(`/nutrition/meals/${initialMeal.id}`, payload)
        : await api.post('/nutrition/meals', payload)
      onSaved(data)
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudo registrar el producto como comida.')
      throw requestError
    } finally {
      setIsSaving(false)
    }
  }

  async function handleSubmit(event) {
    event?.preventDefault()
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
        ? await api.patch(`/nutrition/meals/${initialMeal.id}`, payload)
        : await api.post('/nutrition/meals', payload)
      onSaved(data)
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudo guardar la comida. Revisa los datos e inténtalo nuevamente.')
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <div className="space-y-4">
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

      <div role="tablist" aria-label="Tipo de alimento" className="segmented-control flex flex-wrap gap-2">
        {tabs.map((item) => (
          <button
            type="button"
            role="tab"
            aria-selected={tab === item.id}
            key={item.id}
            onClick={() => selectTab(item.id)}
            className={`segmented-tab rounded-xl px-3 py-2 text-xs font-semibold ${tab === item.id ? 'active bg-[#176b49] text-white' : 'bg-stone-100 text-stone-600 hover:bg-stone-200'}`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {tab === 'prepared' && <FoodSearch onSelect={addFood} type="prepared" />}
      {tab === 'ingredients' && <FoodSearch onSelect={addFood} type="ingredient" />}
      {tab === 'recipes' && <RecipeManager onRegister={registerRecipe} isRegistering={isSaving} />}
      {tab === 'packaged' && (
        <BarcodeFoodModal
          onAddFood={addFood}
          onRegisterFoodNow={registerPackagedFood}
        />
      )}

      {items.length > 0 && tab !== 'recipes' && (
        <ul className="divide-y divide-stone-100 rounded-2xl border border-stone-100">
          {items.map((item, index) => (
            <li key={`${item.food_id}-${index}`} className="flex items-center gap-3 p-3">
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-stone-800">{item.food.name}</p>
                <p className="mt-0.5 text-xs text-stone-500">{numberFormat.format(item.food.calories_kcal ?? item.food.kcal_100g)} kcal por 100 g</p>
              </div>
              {item.food.is_prepared_dish && (
                <select
                  aria-label={`Porción de ${item.food.name}`}
                  value={item.portionMode}
                  onChange={(event) => updatePortion(index, event.target.value)}
                  className="max-w-32 rounded-lg border border-stone-200 px-2 py-2 text-xs text-stone-700"
                >
                  <option value="half">½ plato</option>
                  <option value="standard">1 plato estándar</option>
                  <option value="custom">Gramos exactos</option>
                </select>
              )}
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
        {tab !== 'recipes' && <button type="button" onClick={handleSubmit} disabled={isSaving} className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#176b49] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#12583c] disabled:opacity-60">
          <Check size={16} /> {isSaving ? 'Guardando…' : initialMeal ? 'Actualizar comida' : 'Guardar comida'}
        </button>}
      </div>
    </div>
  )
}
