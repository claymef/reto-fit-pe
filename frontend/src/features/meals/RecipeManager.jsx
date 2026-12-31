import { useCallback, useEffect, useMemo, useState } from 'react'
import { Pencil, Plus, Trash2 } from 'lucide-react'
import api from '../../api/client'
import { FoodSearch } from '../foods/FoodSearch'

const format = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 1 })

export function RecipeManager({ onRegister, isRegistering = false }) {
  const [recipes, setRecipes] = useState([])
  const [name, setName] = useState('')
  const [servings, setServings] = useState('1')
  const [notes, setNotes] = useState('')
  const [ingredients, setIngredients] = useState([])
  const [editingId, setEditingId] = useState(null)
  const [isOpen, setIsOpen] = useState(false)
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState('')

  const loadRecipes = useCallback(async () => {
    try {
      const { data } = await api.get('/nutrition/recipes')
      setRecipes(data.results)
      setError('')
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudieron cargar tus recetas.')
    }
  }, [])

  useEffect(() => {
    let active = true
    api.get('/nutrition/recipes')
      .then(({ data }) => {
        if (active) setRecipes(data.results)
      })
      .catch((requestError) => {
        if (active) {
          setError(requestError.response?.data?.error?.message || 'No se pudieron cargar tus recetas.')
        }
      })
    return () => { active = false }
  }, [])

  const totals = useMemo(() => ingredients.reduce((sum, item) => {
    const ratio = Number(item.grams) / 100
    return {
      calories_kcal: sum.calories_kcal + (item.food.calories_kcal || 0) * ratio,
      protein_g: sum.protein_g + (item.food.protein_g || 0) * ratio,
      carbs_g: sum.carbs_g + (item.food.carbs_g || 0) * ratio,
      fat_g: sum.fat_g + (item.food.fat_g || 0) * ratio,
    }
  }, { calories_kcal: 0, protein_g: 0, carbs_g: 0, fat_g: 0 }), [ingredients])

  function addFood(food) {
    setIngredients((current) => [...current, {
      food,
      food_id: food.id,
      grams: '100',
    }])
    setIsOpen(true)
    setError('')
  }

  function clearForm() {
    setName('')
    setServings('1')
    setNotes('')
    setIngredients([])
    setEditingId(null)
  }

  function editRecipe(recipe) {
    setName(recipe.name)
    setServings(String(recipe.servings))
    setNotes(recipe.notes)
    setIngredients(recipe.ingredients.map((item) => ({
      food: item.food,
      food_id: item.food_id,
      grams: String(item.grams),
    })))
    setEditingId(recipe.id)
    setIsOpen(true)
    setError('')
  }

  async function saveRecipe(event) {
    event.preventDefault()
    if (!ingredients.length || ingredients.some((item) => !Number(item.grams) || Number(item.grams) <= 0)) {
      setError('Agrega ingredientes e indica cantidades mayores a cero.')
      return
    }
    setIsSaving(true)
    setError('')
    const payload = {
      name: name.trim(),
      servings: Number(servings),
      notes,
      ingredients: ingredients.map(({ food_id, grams }) => ({ food_id, grams: Number(grams) })),
    }
    try {
      if (editingId) {
        await api.patch(`/nutrition/recipes/${editingId}`, payload)
      } else {
        await api.post('/nutrition/recipes', payload)
      }
      await loadRecipes()
      clearForm()
      setIsOpen(false)
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudo guardar la receta.')
    } finally {
      setIsSaving(false)
    }
  }

  async function deleteRecipe(recipe) {
    if (!window.confirm(`¿Eliminar la receta “${recipe.name}”?`)) return
    try {
      await api.delete(`/nutrition/recipes/${recipe.id}`)
      await loadRecipes()
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudo eliminar la receta.')
    }
  }

  function updateGrams(index, value) {
    setIngredients((current) => current.map((item, itemIndex) => (
      itemIndex === index ? { ...item, grams: value } : item
    )))
  }

  return (
    <div className="space-y-3">
      {error && <p role="alert" className="rounded-xl bg-rose-50 px-3 py-2.5 text-xs text-rose-700">{error}</p>}
      <button
        type="button"
        onClick={() => { clearForm(); setIsOpen((open) => !open) }}
        className="inline-flex items-center gap-1.5 rounded-xl border border-green-200 px-3 py-2 text-xs font-semibold text-[#176b49]"
      >
        <Plus size={14} /> {isOpen ? 'Cerrar creador' : 'Crear receta'}
      </button>

      {isOpen && (
        <form onSubmit={saveRecipe} className="space-y-3 rounded-2xl bg-stone-50 p-3">
          <label className="block text-xs font-medium text-stone-600">
            Nombre de la receta
            <input required maxLength="160" value={name} onChange={(event) => setName(event.target.value)} className="mt-1 w-full rounded-xl border border-stone-200 bg-white px-3 py-2 text-sm" />
          </label>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="text-xs font-medium text-stone-600">
              Porciones
              <input type="number" min="0.01" step="0.01" value={servings} onChange={(event) => setServings(event.target.value)} className="mt-1 w-full rounded-xl border border-stone-200 bg-white px-3 py-2 text-sm" />
            </label>
            <label className="text-xs font-medium text-stone-600">
              Notas
              <input value={notes} onChange={(event) => setNotes(event.target.value)} className="mt-1 w-full rounded-xl border border-stone-200 bg-white px-3 py-2 text-sm" />
            </label>
          </div>
          <FoodSearch onSelect={addFood} type="ingredient" />
          {ingredients.length > 0 && (
            <ul className="divide-y divide-stone-200 rounded-xl border border-stone-200 bg-white">
              {ingredients.map((item, index) => (
                <li key={`${item.food_id}-${index}`} className="flex items-center gap-2 p-2.5">
                  <span className="min-w-0 flex-1 truncate text-xs font-medium text-stone-700">{item.food.name}</span>
                  <input
                    type="number"
                    min="0.1"
                    step="0.1"
                    aria-label={`Gramos de ${item.food.name} en receta`}
                    value={item.grams}
                    onChange={(event) => updateGrams(index, event.target.value)}
                    className="w-20 rounded-lg border border-stone-200 px-2 py-1.5 text-xs"
                  />
                  <span className="text-xs text-stone-500">g</span>
                  <button type="button" aria-label={`Quitar ${item.food.name} de receta`} onClick={() => setIngredients((current) => current.filter((_, itemIndex) => itemIndex !== index))} className="text-stone-400 hover:text-rose-600"><Trash2 size={14} /></button>
                </li>
              ))}
            </ul>
          )}
          <div className="recipe-summary text-xs">
            <p className="font-semibold">Resumen nutricional en vivo</p>
            <p className="mt-1 text-stone-400">
              Receta completa: {format.format(totals.calories_kcal)} kcal · P {format.format(totals.protein_g)} g · C {format.format(totals.carbs_g)} g · G {format.format(totals.fat_g)} g
            </p>
            <p className="mt-1 text-stone-400">
              Por porción: {format.format(totals.calories_kcal / (Number(servings) || 1))} kcal · P {format.format(totals.protein_g / (Number(servings) || 1))} g · C {format.format(totals.carbs_g / (Number(servings) || 1))} g · G {format.format(totals.fat_g / (Number(servings) || 1))} g
            </p>
          </div>
          <div className="flex gap-2">
            <button disabled={isSaving} className="rounded-xl bg-[#176b49] px-3 py-2 text-xs font-semibold text-white disabled:opacity-60">
              {isSaving ? 'Guardando…' : editingId ? 'Actualizar receta' : 'Guardar receta'}
            </button>
            {editingId && <button type="button" onClick={clearForm} className="rounded-xl px-3 py-2 text-xs text-stone-600">Cancelar edición</button>}
          </div>
        </form>
      )}

      <div className="space-y-2">
        {recipes.map((recipe) => (
          <article key={recipe.id} className="rounded-xl border border-stone-100 bg-white p-3">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <h3 className="truncate text-sm font-semibold text-stone-800">{recipe.name}</h3>
                <p className="mt-1 text-xs text-stone-500">
                  {format.format(recipe.per_serving.calories_kcal)} kcal / porción · {recipe.ingredients.length} ingredientes
                  {recipe.is_base && ' · Receta base TPCA'}
                </p>
              </div>
              <div className="flex shrink-0 gap-1">
                {!recipe.is_base && (
                  <>
                    <button type="button" aria-label={`Editar ${recipe.name}`} onClick={() => editRecipe(recipe)} className="grid size-8 place-items-center rounded-lg text-stone-400 hover:bg-stone-100"><Pencil size={14} /></button>
                    <button type="button" aria-label={`Eliminar ${recipe.name}`} onClick={() => deleteRecipe(recipe)} className="grid size-8 place-items-center rounded-lg text-stone-400 hover:bg-rose-50 hover:text-rose-600"><Trash2 size={14} /></button>
                  </>
                )}
                <button type="button" disabled={isRegistering} onClick={() => onRegister(recipe.id)} className="rounded-lg bg-green-50 px-2.5 py-1.5 text-xs font-semibold text-[#176b49] hover:bg-green-100 disabled:opacity-50">{isRegistering ? 'Registrando…' : 'Registrar'}</button>
              </div>
            </div>
          </article>
        ))}
        {!recipes.length && <p className="py-4 text-center text-xs text-stone-500">Aún no hay recetas en el catálogo.</p>}
      </div>
    </div>
  )
}
