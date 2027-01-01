import { useCallback, useEffect, useState } from 'react'
import { Plus, Salad } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import api from '../../api/client'
import { useAuth } from '../../auth/useAuth'
import { MealForm } from './MealForm'
import { MealList } from './MealList'

const mealTabs = ['prepared', 'ingredients', 'recipes', 'packaged']

function localDate() {
  return new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10)
}

function LoadingCards() {
  return (
    <div className="module-loading" role="status" aria-label="Cargando comidas">
      <div className="skeleton skeleton-block" />
      <div className="skeleton skeleton-block" />
    </div>
  )
}

export function NutritionPage() {
  const { profile } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()
  const requestedTab = searchParams.get('tab')
  const activeTab = mealTabs.includes(requestedTab) ? requestedTab : 'ingredients'
  const [date, setDate] = useState(localDate)
  const [meals, setMeals] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [isFormOpen, setIsFormOpen] = useState(true)
  const [editingMeal, setEditingMeal] = useState(null)
  const [error, setError] = useState('')
  const [dailySummary, setDailySummary] = useState(null)

  const loadMeals = useCallback(async () => {
    setIsLoading(true)
    setError('')
    try {
      const { data } = await api.get('/nutrition/meals', { params: { date } })
      setMeals(data.results)
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudieron cargar tus comidas.')
    } finally {
      setIsLoading(false)
    }
  }, [date])

  useEffect(() => {
    const timer = window.setTimeout(loadMeals, 0)
    return () => window.clearTimeout(timer)
  }, [loadMeals])

  useEffect(() => {
    api.get('/dashboard/daily', { params: { date } })
      .then(({ data }) => setDailySummary(data))
      .catch(() => setDailySummary(null))
  }, [date])

  async function handleSaved(meal) {
    setEditingMeal(null)
    setIsFormOpen(false)
    if (meal.date !== date) setDate(meal.date)
    else await loadMeals()
  }

  function chooseTab(tab) {
    setSearchParams({ tab })
  }

  return (
    <main className="module-page nutrition-page">
      <header className="module-heading">
        <div className="module-heading-copy">
          <span className="module-eyebrow">Nutrición</span>
          <h1>Comidas y recetas</h1>
          <p>Registra alimentos del catálogo TPCA, prepara recetas y guarda productos empaquetados.</p>
        </div>
        <label className="module-date">
          Fecha
          <input type="date" aria-label="Fecha de comidas" value={date} onChange={(event) => setDate(event.target.value)} />
        </label>
      </header>

      {dailySummary && (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-stone-100 bg-white px-4 py-3" data-testid="nutrition-calorie-mode">
          <div>
            <p className="text-[10px] font-bold uppercase tracking-[0.12em] text-stone-500">Balance de comida</p>
            <p className="mt-1 text-sm font-semibold text-stone-900">{new Intl.NumberFormat('es-PE').format(dailySummary.remaining_kcal)} kcal restantes</p>
          </div>
          <span className="rounded-full border border-stone-200 px-3 py-1.5 text-xs text-stone-600">
            {dailySummary.exercise_calorie_mode === 'FIXED'
              ? `Gasto activo ${new Intl.NumberFormat('es-PE').format(dailySummary.exercise_burned_kcal)} kcal · meta fija`
              : `Meta ${new Intl.NumberFormat('es-PE').format(dailySummary.effective_calorie_goal)} kcal · +${new Intl.NumberFormat('es-PE').format(dailySummary.exercise_bonus_kcal)} ejercicio`}
          </span>
        </div>
      )}

      {error && <p role="alert" className="module-alert">{error}</p>}
      <div className="module-columns nutrition-columns">
        <section className="module-panel nutrition-form-panel" aria-labelledby="meal-form-heading">
          <div className="module-panel-heading">
            <div className="module-heading-copy">
              <span className="module-icon energy"><Salad size={18} /></span>
              <h2 id="meal-form-heading">{editingMeal ? 'Editar comida' : 'Registrar comida'}</h2>
              <p>Elige una categoría y añade las porciones del día.</p>
            </div>
            {!isFormOpen && (
              <button type="button" className="primary-button compact" onClick={() => { setEditingMeal(null); setIsFormOpen(true) }}>
                <Plus size={16} /> Nueva comida
              </button>
            )}
          </div>
          {isFormOpen && (
            <MealForm
              key={editingMeal?.id || 'new'}
              initialMeal={editingMeal}
              activeTab={activeTab}
              onTabChange={chooseTab}
              onSaved={handleSaved}
              onCancel={() => { setEditingMeal(null); setIsFormOpen(false) }}
            />
          )}
        </section>

        <section className="module-panel meal-history-panel" aria-labelledby="meal-history-heading">
          <div className="module-panel-heading">
            <div className="module-heading-copy">
              <span className="module-eyebrow">Tu registro</span>
              <h2 id="meal-history-heading">Comidas del día</h2>
              <p>{profile?.full_name ? `Resumen para ${profile.full_name.split(' ')[0]}.` : 'Resumen de las comidas registradas.'}</p>
            </div>
            <span className="module-count">{meals.length}</span>
          </div>
          {isLoading ? <LoadingCards /> : (
            <MealList
              meals={meals}
              onEdit={(meal) => { setEditingMeal(meal); setIsFormOpen(true) }}
              onDeleted={loadMeals}
            />
          )}
        </section>
      </div>
    </main>
  )
}
