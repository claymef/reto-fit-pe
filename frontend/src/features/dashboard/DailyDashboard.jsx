import { useCallback, useEffect, useState } from 'react'
import { Activity, Flame, MessageCircle, Salad, Scale, UserRound } from 'lucide-react'
import { Link } from 'react-router-dom'
import api from '../../api/client'
import { useAuth } from '../../auth/useAuth'
import { ExerciseForm } from '../training/ExerciseForm'
import { ExerciseList } from '../training/ExerciseList'
import { MealForm } from '../meals/MealForm'
import { MealList } from '../meals/MealList'
import { MacroProgress } from './MacroProgress'

const numberFormat = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 0 })

function localDate() {
  return new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10)
}

function SummaryCard({ label, value, unit, icon: Icon, tone }) {
  return (
    <article className="rounded-2xl border border-stone-100 bg-white p-4">
      <span className={`mb-3 grid size-9 place-items-center rounded-xl ${tone}`}><Icon size={18} /></span>
      <p className="text-xs text-stone-500">{label}</p>
      <p className="mt-1 text-xl font-semibold text-stone-900">{value == null ? '—' : numberFormat.format(value)} <span className="text-xs font-medium text-stone-500">{unit}</span></p>
    </article>
  )
}

export function DailyDashboard() {
  const { profile, logout } = useAuth()
  const [date, setDate] = useState(localDate)
  const [summary, setSummary] = useState(null)
  const [meals, setMeals] = useState([])
  const [exercises, setExercises] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [mealEditor, setMealEditor] = useState(false)
  const [editingMeal, setEditingMeal] = useState(null)
  const [exerciseEditor, setExerciseEditor] = useState(false)

  const loadDay = useCallback(async () => {
    setIsLoading(true)
    setError('')
    try {
      const [summaryResponse, mealsResponse, exercisesResponse] = await Promise.all([
        api.get('/dashboard/daily', { params: { date } }),
        api.get('/nutrition/meals', { params: { date } }),
        api.get('/exercises', { params: { date } }),
      ])
      setSummary(summaryResponse.data)
      setMeals(mealsResponse.data.results)
      setExercises(exercisesResponse.data.results)
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudo cargar el resumen del día. Inténtalo nuevamente.')
    } finally {
      setIsLoading(false)
    }
  }, [date])

  useEffect(() => {
    const timer = window.setTimeout(loadDay, 0)
    return () => window.clearTimeout(timer)
  }, [loadDay])

  function handleMealSaved(savedMeal) {
    setMealEditor(false)
    setEditingMeal(null)
    if (savedMeal.date === date) {
      loadDay()
    } else {
      setDate(savedMeal.date)
    }
  }

  async function handleLogout() {
    try {
      await logout()
    } catch {
      setError('No se pudo cerrar la sesión con el servidor. Inténtalo nuevamente.')
    }
  }

  const remaining = summary?.remaining_kcal
  const remainingText = remaining == null ? 'Completa tu perfil para ver tu meta diaria.' : remaining < 0
    ? `Has superado tu saldo por ${numberFormat.format(Math.abs(remaining))} kcal.`
    : `Te quedan ${numberFormat.format(remaining)} kcal disponibles hoy.`

  return (
    <main className="mx-auto min-h-screen max-w-6xl px-4 py-5 sm:px-8 sm:py-8">
      <header className="mb-6 flex items-center justify-between gap-3">
        <Link to="/dashboard" className="flex items-center gap-3">
          <span className="grid size-11 place-items-center rounded-2xl bg-[#176b49] text-white"><Activity size={21} /></span>
          <span><span className="block text-base font-bold tracking-tight text-stone-900">RetoFit PE</span><span className="block text-xs text-stone-500">Tu progreso, a tu ritmo</span></span>
        </Link>
        <div className="flex items-center gap-2">
          <Link to="/progreso" aria-label="Ver progreso de peso" className="grid size-10 place-items-center rounded-xl border border-stone-200 bg-white text-stone-600 hover:bg-stone-50"><Scale size={17} /></Link>
          <Link to="/asistente" aria-label="Abrir asistente" className="grid size-10 place-items-center rounded-xl border border-stone-200 bg-white text-stone-600 hover:bg-stone-50"><MessageCircle size={17} /></Link>
          <Link to="/perfil" aria-label="Editar perfil" className="grid size-10 place-items-center rounded-xl border border-stone-200 bg-white text-stone-600 hover:bg-stone-50"><UserRound size={17} /></Link>
          <button type="button" onClick={handleLogout} className="rounded-xl border border-stone-200 bg-white px-3 py-2.5 text-xs font-medium text-stone-600 hover:text-stone-900">Salir</button>
        </div>
      </header>

      <section className="mb-5 flex flex-wrap items-end justify-between gap-4 rounded-[1.75rem] bg-[#174b36] p-5 text-white sm:p-7">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.17em] text-lime-200">Panel diario</p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight sm:text-3xl">¡Vamos, {profile?.full_name?.split(' ')[0] || 'a tu ritmo'}!</h1>
          <p className="mt-1.5 text-sm text-white/75">{remainingText}</p>
        </div>
        <label className="text-xs font-medium text-white/80">
          Fecha
          <input type="date" value={date} onChange={(event) => setDate(event.target.value)} className="mt-1.5 block rounded-xl border border-white/20 bg-white/10 px-3 py-2.5 text-sm text-white outline-none [color-scheme:dark]" />
        </label>
      </section>

      {error && <p role="alert" className="mb-5 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</p>}
      {isLoading && <p className="mb-5 rounded-xl bg-white px-4 py-3 text-sm text-stone-500">Actualizando tu resumen…</p>}

      {summary && (
        <>
          <section aria-label="Resumen calórico diario" className="mb-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
            <SummaryCard label="Meta diaria" value={summary.daily_calorie_goal_kcal} unit="kcal" icon={Flame} tone="bg-orange-100 text-orange-700" />
            <SummaryCard label="Consumidas" value={summary.consumed_kcal} unit="kcal" icon={Salad} tone="bg-green-100 text-green-700" />
            <SummaryCard label="Ejercicio" value={summary.exercise_kcal} unit="kcal" icon={Activity} tone="bg-blue-100 text-blue-700" />
            <SummaryCard label="Saldo restante" value={summary.remaining_kcal} unit="kcal" icon={Flame} tone="bg-lime-100 text-lime-800" />
          </section>

          <div className="mb-5 grid gap-5 lg:grid-cols-[0.75fr_1.25fr]">
            <section className="rounded-[1.5rem] border border-stone-100 bg-white p-5 shadow-sm">
              <h2 className="mb-4 font-semibold text-stone-900">Tus macronutrientes</h2>
              <MacroProgress summary={summary} />
              {summary.base_tdee_kcal != null && <p className="mt-4 border-t border-stone-100 pt-3 text-xs text-stone-500">GET base: {numberFormat.format(summary.base_tdee_kcal)} kcal · TMB: {numberFormat.format(summary.bmr_kcal)} kcal</p>}
            </section>

            <section className="rounded-[1.5rem] border border-stone-100 bg-white p-5 shadow-sm">
              <div className="mb-4 flex items-center justify-between gap-3">
                <div><h2 className="font-semibold text-stone-900">Comidas del día</h2><p className="mt-1 text-xs text-stone-500">Valores por gramos comestibles según el alimento.</p></div>
                <button type="button" onClick={() => { setEditingMeal(null); setMealEditor((open) => !open) }} className="shrink-0 rounded-xl bg-[#176b49] px-3 py-2 text-xs font-semibold text-white hover:bg-[#12583c]">{mealEditor && !editingMeal ? 'Cerrar' : '+ Comida'}</button>
              </div>
              {(mealEditor || editingMeal) && <div className="mb-4 rounded-2xl bg-stone-50 p-3"><MealForm key={editingMeal?.id || 'new'} initialMeal={editingMeal} onSaved={handleMealSaved} onCancel={() => { setMealEditor(false); setEditingMeal(null) }} /></div>}
              <MealList meals={meals} onEdit={(meal) => { setEditingMeal(meal); setMealEditor(true) }} onDeleted={loadDay} />
            </section>
          </div>

          <section className="rounded-[1.5rem] border border-stone-100 bg-white p-5 shadow-sm">
            <div className="mb-4 flex items-center justify-between gap-3">
              <div><h2 className="font-semibold text-stone-900">Actividad física</h2><p className="mt-1 text-xs text-stone-500">Registra fuerza o cardio y consulta el estimado automático o ingresa tus propias calorías.</p></div>
              <button type="button" onClick={() => setExerciseEditor((open) => !open)} className="shrink-0 rounded-xl bg-[#176b49] px-3 py-2 text-xs font-semibold text-white hover:bg-[#12583c]">{exerciseEditor ? 'Cerrar' : '+ Ejercicio'}</button>
            </div>
            {exerciseEditor && <div className="mb-4 rounded-2xl bg-stone-50 p-3"><ExerciseForm date={date} currentWeightKg={profile?.current_weight_kg} onSaved={() => { setExerciseEditor(false); loadDay() }} /></div>}
            <ExerciseList exercises={exercises} onDeleted={loadDay} />
          </section>
        </>
      )}
    </main>
  )
}
