import { useCallback, useEffect, useState } from 'react'
import {
  Bike,
  Barcode,
  Bot,
  Dumbbell,
  Flame,
  Pencil,
  Salad,
  Trash2,
} from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'
import api from '../../api/client'
import { useAuth } from '../../auth/useAuth'
import { ExerciseForm } from '../training/ExerciseForm'
import { MealForm } from '../meals/MealForm'
import { MacroProgress } from './MacroProgress'

const numberFormat = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 0 })
const detailFormat = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 1 })
const cardioLabels = {
  walking: 'Caminata',
  elliptical: 'Elíptica',
  cycling: 'Ciclismo',
  running: 'Correr',
  jump_rope: 'Saltar cuerda',
}

function localDate() {
  return new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10)
}

function EnergyRing({ consumed, goal }) {
  const radius = 48
  const circumference = 2 * Math.PI * radius
  const progress = goal > 0 ? Math.min(Math.max(consumed / goal, 0), 1) : 0
  const offset = circumference * (1 - progress)

  return (
    <svg className="energy-ring" viewBox="0 0 120 120" role="img" aria-label={`${numberFormat.format(consumed)} de ${goal == null ? 'meta no definida' : numberFormat.format(goal)} kcal consumidas`}>
      <circle className="energy-ring-track" cx="60" cy="60" r={radius} />
      <circle
        className="energy-ring-progress"
        cx="60"
        cy="60"
        r={radius}
        strokeDasharray={circumference}
        strokeDashoffset={offset}
      />
      <text className="energy-ring-value" x="60" y="58">{goal ? `${Math.round(progress * 100)}%` : '—'}</text>
      <text className="energy-ring-caption" x="60" y="74">DE TU META</text>
    </svg>
  )
}

function DashboardSkeleton() {
  return (
    <div className="dashboard-bento" aria-label="Cargando tu resumen" role="status">
      <div className="bento-card bento-hero skeleton skeleton-block" />
      <div className="bento-card bento-macros skeleton skeleton-block" />
      <div className="bento-card bento-actions skeleton skeleton-line" />
      <div className="bento-card bento-weekly skeleton skeleton-block" />
      <div className="bento-card bento-feed skeleton skeleton-block" />
    </div>
  )
}

function dateLabel(value) {
  return new Intl.DateTimeFormat('es-PE', { weekday: 'short', timeZone: 'UTC' })
    .format(new Date(`${value}T00:00:00Z`))
    .replace('.', '')
}

function WeeklyTrend({ summary }) {
  const [activeDate, setActiveDate] = useState(null)
  const weekly = (summary.weekly || []).map((day) => ({
    ...day,
    label: dateLabel(day.date),
  }))
  const activeDay = weekly.find((day) => day.date === activeDate) || weekly.at(-1)
  const maximum = Math.max(1, ...weekly.flatMap((day) => [day.goal_kcal || 0, day.consumed_kcal, day.exercise_kcal]))
  const chart = { left: 28, right: 548, top: 12, bottom: 145 }
  const chartHeight = chart.bottom - chart.top
  const xFor = (index) => chart.left + (weekly.length > 1 ? (chart.right - chart.left) * index / (weekly.length - 1) : 0)
  const yFor = (value) => chart.bottom - (value / maximum) * chartHeight
  const goalPoints = weekly
    .map((day, index) => day.goal_kcal == null ? null : `${xFor(index)},${yFor(day.goal_kcal)}`)
    .filter(Boolean)
    .join(' ')

  function chooseDay(day) {
    setActiveDate(day.date)
  }

  function handleDayKeyDown(event, day) {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      chooseDay(day)
    }
  }

  return (
    <section className="bento-card bento-weekly" aria-labelledby="weekly-title">
      <div className="card-heading">
        <div>
          <span className="card-kicker">Tu ritmo</span>
          <h2 className="card-title" id="weekly-title">Últimos 7 días</h2>
        </div>
        <span className="streak-badge" aria-label={`${summary.active_streak_days || 0} días de racha activa`}>
          ✦ {summary.active_streak_days || 0} días
        </span>
      </div>
      {weekly.length > 0 ? (
        <>
          <div className="weekly-chart">
            <svg viewBox="0 0 560 180" preserveAspectRatio="none" role="group" aria-label="Tendencia semanal de calorías consumidas, meta y calorías quemadas">
              {[0, 0.5, 1].map((ratio) => {
                const y = chart.bottom - chartHeight * ratio
                return <line key={ratio} x1={chart.left} x2={chart.right} y1={y} y2={y} stroke="rgba(148,163,184,.12)" strokeDasharray="3 4" />
              })}
              {goalPoints && <polyline points={goalPoints} fill="none" stroke="#64748b" strokeWidth="1.5" strokeDasharray="4 4" vectorEffect="non-scaling-stroke" />}
              {weekly.map((day, index) => {
                const x = xFor(index)
                const consumedHeight = day.consumed_kcal / maximum * chartHeight
                const exerciseHeight = day.exercise_kcal / maximum * chartHeight
                const isActive = activeDay?.date === day.date
                return (
                  <g
                    key={day.date}
                    className={`weekly-day ${isActive ? 'active' : ''}`}
                    role="button"
                    tabIndex="0"
                    aria-label={`${day.date}: ${numberFormat.format(day.consumed_kcal)} kcal consumidas, ${numberFormat.format(day.exercise_kcal)} kcal quemadas${day.goal_kcal == null ? '' : `, meta ${numberFormat.format(day.goal_kcal)} kcal`}`}
                    onMouseEnter={() => chooseDay(day)}
                    onFocus={() => chooseDay(day)}
                    onTouchStart={() => chooseDay(day)}
                    onKeyDown={(event) => handleDayKeyDown(event, day)}
                  >
                    <title>{day.date}: {numberFormat.format(day.consumed_kcal)} consumidas, {numberFormat.format(day.exercise_kcal)} quemadas</title>
                    <rect x={x - 15} y={chart.top} width="30" height={chartHeight + 26} fill="transparent" />
                    <rect className="weekly-bar-consumed" x={x - 10} y={chart.bottom - consumedHeight} width="9" height={consumedHeight} rx="4" />
                    <rect className="weekly-bar-burn" x={x + 2} y={chart.bottom - exerciseHeight} width="9" height={exerciseHeight} rx="4" />
                    <text x={x} y="168" textAnchor="middle">{day.label}</text>
                  </g>
                )
              })}
            </svg>
          </div>
          {activeDay && <p className="weekly-tooltip" aria-live="polite">{activeDay.date} · {numberFormat.format(activeDay.consumed_kcal)} kcal consumidas · {numberFormat.format(activeDay.exercise_kcal)} kcal quemadas</p>}
          <div className="weekly-legend" aria-hidden="true">
            <span><i className="legend-dot" />Consumidas</span>
            <span><i className="legend-dot burn" />Quemadas</span>
            <span>— Meta</span>
          </div>
          <ol className="sr-only">
            {weekly.map((day) => <li key={day.date}>{day.date}: {numberFormat.format(day.consumed_kcal)} kcal consumidas, {numberFormat.format(day.exercise_kcal)} kcal quemadas.</li>)}
          </ol>
        </>
      ) : (
        <p className="mt-5 text-xs text-stone-500">Registra tus comidas o ejercicios para ver tu tendencia semanal.</p>
      )}
    </section>
  )
}

function mealOrigin(meal) {
  if (meal.source_type === 'RECIPE') return { label: 'Receta', tone: 'recipe' }
  if (meal.items.some((item) => item.food.source_type === 'OPEN_FOOD_FACTS' || item.food.source_type === 'USER_CUSTOM')) {
    return { label: 'Empaquetado', tone: 'packaged' }
  }
  if (meal.items.some((item) => item.food.is_prepared_dish)) return { label: 'Plato', tone: '' }
  return { label: 'TPCA', tone: '' }
}

function DailyFeed({ meals, exercises, onEditMeal, onChanged, id }) {
  const [error, setError] = useState('')
  const entries = [
    ...meals.map((meal) => ({ kind: 'meal', time: meal.eaten_at || meal.created_at, meal })),
    ...exercises.map((exercise) => ({ kind: 'exercise', time: exercise.created_at, exercise })),
  ].sort((first, second) => new Date(second.time) - new Date(first.time))

  async function removeEntry(entry) {
    const isMeal = entry.kind === 'meal'
    const target = isMeal ? entry.meal : entry.exercise
    setError('')
    try {
      await api.delete(isMeal ? `/nutrition/meals/${target.id}` : `/exercises/${target.id}`)
      onChanged()
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudo eliminar el registro. Inténtalo nuevamente.')
    }
  }

  if (!entries.length) {
    return <p id={id} className="rounded-xl border border-dashed border-slate-700 px-4 py-8 text-center text-xs text-stone-500">Todavía no hay actividad registrada para este día.</p>
  }

  return (
    <div className="daily-feed" id={id}>
      {error && <p role="alert" className="rounded-xl bg-rose-50 px-3 py-2 text-xs text-rose-700">{error}</p>}
      {entries.map((entry) => {
        if (entry.kind === 'meal') {
          const meal = entry.meal
          const kcal = meal.items.reduce((sum, item) => sum + item.kcal_total, 0)
          const origin = mealOrigin(meal)
          const foods = meal.items.map((item) => `${item.food.name} · ${detailFormat.format(item.grams)} g`).join(' · ')
          return (
            <article className="feed-entry" key={`meal-${meal.id}`}>
              <span className="feed-entry-icon"><Salad size={16} /></span>
              <div className="feed-entry-main">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="feed-entry-title">{meal.recipe_name || meal.category}</h3>
                  <span className={`feed-badge ${origin.tone}`}>{origin.label}</span>
                  <span className="feed-badge">{meal.category}</span>
                </div>
                <p className="feed-entry-detail">{foods} · {numberFormat.format(kcal)} kcal</p>
              </div>
              <div className="feed-entry-actions">
                <button type="button" className="feed-action" aria-label={`Editar ${meal.category}`} onClick={() => onEditMeal(meal)}><Pencil size={14} /></button>
                <button type="button" className="feed-action danger" aria-label={`Eliminar ${meal.category}`} onClick={() => removeEntry(entry)}><Trash2 size={14} /></button>
              </div>
            </article>
          )
        }

        const exercise = entry.exercise
        const isCardio = exercise.kind === 'cardio'
        const detail = isCardio
          ? `${cardioLabels[exercise.cardio_activity] || 'Cardio'} · ${exercise.duration_minutes ?? '—'} min`
          : exercise.strength_exercises.map((item) => {
              const volume = item.sets.map((set) => `${set.sets}×${set.repetitions} · ${detailFormat.format(set.weight)} ${exercise.weight_unit}`).join(', ')
              return `${item.exercise_name}: ${volume}`
            }).join(' · ')
        return (
          <article className="feed-entry" key={`exercise-${exercise.id}`}>
            <span className="feed-entry-icon training">{isCardio ? <Bike size={16} /> : <Dumbbell size={16} />}</span>
            <div className="feed-entry-main">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="feed-entry-title">{isCardio ? (cardioLabels[exercise.cardio_activity] || 'Cardio') : 'Entrenamiento de fuerza'}</h3>
                <span className="feed-badge exercise">{isCardio ? `Cardio · ${exercise.calorie_mode === 'manual' ? 'manual' : 'kcal MET'}` : `Fuerza · ${exercise.weight_unit}`}</span>
              </div>
              <p className="feed-entry-detail">{detail} · {exercise.estimated_kcal == null ? 'Sin estimación' : `${numberFormat.format(exercise.estimated_kcal)} kcal`}</p>
            </div>
            <div className="feed-entry-actions">
              <button type="button" className="feed-action danger" aria-label="Eliminar ejercicio" onClick={() => removeEntry(entry)}><Trash2 size={14} /></button>
            </div>
          </article>
        )
      })}
    </div>
  )
}

export function DailyDashboard() {
  const { profile } = useAuth()
  const { hash } = useLocation()
  const [date, setDate] = useState(localDate)
  const [summary, setSummary] = useState(null)
  const [meals, setMeals] = useState([])
  const [exercises, setExercises] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [mealEditor, setMealEditor] = useState(false)
  const [mealTab, setMealTab] = useState('ingredients')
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

  useEffect(() => {
    if (!hash) return
    const timer = window.setTimeout(() => {
      document.getElementById(hash.slice(1))?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }, 80)
    return () => window.clearTimeout(timer)
  }, [hash])

  function handleMealSaved(savedMeal) {
    setMealEditor(false)
    setEditingMeal(null)
    if (savedMeal.date === date) loadDay()
    else setDate(savedMeal.date)
  }

  const remaining = summary?.remaining_kcal
  const remainingText = remaining == null
    ? 'Completa tu perfil para ver tu meta diaria.'
    : remaining < 0
      ? `Has superado tu saldo por ${numberFormat.format(Math.abs(remaining))} kcal.`
      : `Te quedan ${numberFormat.format(remaining)} kcal disponibles hoy.`
  const consumed = summary?.consumed_kcal || 0
  const goal = summary?.daily_calorie_goal_kcal
  const energyMessage = goal == null
    ? 'Completa tu perfil para definir un objetivo de energía personalizado.'
    : consumed === 0
      ? 'Cada registro suma. Empieza con tu primera comida de hoy.'
      : consumed < goal * 0.5
        ? 'Buen comienzo: mantén el ritmo con comidas que te den energía.'
        : consumed < goal
          ? 'Vas avanzando hacia tu objetivo diario, paso a paso.'
          : 'Meta de energía alcanzada. Sigue escuchando a tu cuerpo.'

  return (
    <main className="dashboard-page">
      <header className="dashboard-welcome">
        <div>
          <p className="dashboard-eyebrow">Resumen de hoy</p>
          <h1 className="dashboard-title">¡Vamos, {profile?.full_name?.split(' ')[0] || 'a tu ritmo'}!</h1>
          <p className="dashboard-subtitle">{remainingText}</p>
        </div>
        <label className="dashboard-date-control text-xs font-medium text-stone-500">
          <span className="sr-only">Fecha del resumen</span>
          <span className="dashboard-date-label">{new Intl.DateTimeFormat('es-PE', { day: 'numeric', month: 'short' }).format(new Date(`${date}T00:00:00`))}</span>
          <input aria-label="Fecha" type="date" value={date} onChange={(event) => setDate(event.target.value)} className="dashboard-date" />
        </label>
      </header>

      {error && <p role="alert" className="mb-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</p>}
      {isLoading && <DashboardSkeleton />}

      {!isLoading && summary && (
        <div className="dashboard-bento">
          <section className="bento-card bento-hero" aria-labelledby="energy-title">
            <div className="card-heading">
              <div>
                <span className="card-kicker">Energía de hoy</span>
                <h2 className="card-title" id="energy-title">Balance energético</h2>
              </div>
              <span className="grid size-9 place-items-center rounded-xl bg-lime-100 text-lime-800"><Flame size={17} /></span>
            </div>
            <div className="hero-balance">
              <div>
                <p className="hero-metric">
                  {numberFormat.format(remaining ?? 0)}
                  <span className="hero-metric-unit">kcal netas</span>
                </p>
                <p className="hero-detail">{energyMessage}</p>
              </div>
              <EnergyRing consumed={consumed} goal={goal} />
            </div>
            <div className="hero-stats">
              <div><div className="hero-stat-label">Consumidas</div><div className="hero-stat-value">{numberFormat.format(consumed)} kcal</div></div>
              <div><div className="hero-stat-label">Entrenamiento</div><div className="hero-stat-value" style={{ color: 'var(--training)' }}>−{numberFormat.format(summary.exercise_kcal)} kcal</div></div>
              <div><div className="hero-stat-label">Meta diaria</div><div className="hero-stat-value">{goal == null ? '—' : `${numberFormat.format(goal)} kcal`}</div></div>
            </div>
          </section>

          <section className="bento-card bento-macros" aria-labelledby="macro-title">
            <div className="card-heading">
              <div>
                <span className="card-kicker">Nutrición</span>
                <h2 className="card-title" id="macro-title">Tus macronutrientes</h2>
              </div>
              <Salad size={18} color="var(--protein)" />
            </div>
            <div className="mt-5"><MacroProgress summary={summary} /></div>
            {summary.fiber_g != null && <p className="mt-4 border-t border-slate-700/60 pt-3 text-xs text-stone-500">Fibra registrada: <span className="tabular-nums text-stone-300">{detailFormat.format(summary.fiber_g)} g</span></p>}
            {summary.base_tdee_kcal != null && <p className="mt-3 text-[10px] text-stone-500">GET base {numberFormat.format(summary.base_tdee_kcal)} kcal · TMB {numberFormat.format(summary.bmr_kcal)} kcal</p>}
          </section>

          <section className="bento-card bento-actions" aria-labelledby="quick-actions-title">
            <div className="card-heading">
              <div><span className="card-kicker">Sin fricción</span><h2 className="card-title" id="quick-actions-title">Acciones rápidas</h2></div>
            </div>
            <div className="quick-action-list">
              <button type="button" className="quick-action" onClick={() => { setEditingMeal(null); setMealTab('packaged'); setMealEditor(true) }}>
                <span className="quick-action-icon"><Barcode size={17} /></span><span className="quick-action-text">Escanear código<span className="quick-action-hint">Productos empaquetados</span></span>
              </button>
              <button type="button" className="quick-action" onClick={() => { setEditingMeal(null); setMealTab('ingredients'); setMealEditor(true) }}>
                <span className="quick-action-icon"><Salad size={17} /></span><span className="quick-action-text">Registrar comida<span className="quick-action-hint">Alimentos o recetas</span></span>
              </button>
              <button type="button" className="quick-action" onClick={() => setExerciseEditor(true)}>
                <span className="quick-action-icon"><Dumbbell size={17} /></span><span className="quick-action-text">Nuevo entrenamiento<span className="quick-action-hint">Fuerza o cardio</span></span>
              </button>
              <Link className="quick-action" to="/asistente">
                <span className="quick-action-icon" style={{ background: 'linear-gradient(135deg,rgba(34,211,238,.17),rgba(129,140,248,.17))', color: 'var(--coach-a)' }}><Bot size={17} /></span><span className="quick-action-text">Preguntar al Coach IA<span className="quick-action-hint">Ideas personalizadas</span></span>
              </Link>
            </div>
          </section>

          <WeeklyTrend summary={summary} />

          <section className="bento-card bento-feed" id="nutrition" aria-labelledby="feed-title">
            <div className="card-heading">
              <div><span className="card-kicker">Nutrición + movimiento</span><h2 className="card-title" id="feed-title">Feed del día</h2></div>
              <span className="feed-badge">{meals.length + exercises.length} registros</span>
            </div>
            {(mealEditor || editingMeal) && (
              <div className="dashboard-editor">
                <MealForm
                  key={editingMeal?.id || `new-${mealTab}`}
                  initialMeal={editingMeal}
                  initialTab={mealTab}
                  onSaved={handleMealSaved}
                  onCancel={() => { setMealEditor(false); setEditingMeal(null) }}
                />
              </div>
            )}
            {exerciseEditor && <div className="dashboard-editor"><ExerciseForm date={date} currentWeightKg={profile?.current_weight_kg} onSaved={() => { setExerciseEditor(false); loadDay() }} /></div>}
            <DailyFeed
              id="training"
              meals={meals}
              exercises={exercises}
              onEditMeal={(meal) => { setEditingMeal(meal); setMealTab('ingredients'); setMealEditor(true) }}
              onChanged={loadDay}
            />
          </section>
        </div>
      )}
    </main>
  )
}
