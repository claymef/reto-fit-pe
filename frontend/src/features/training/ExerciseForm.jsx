import { useState } from 'react'
import { Plus, Save, Trash2 } from 'lucide-react'
import api from '../../api/client'

const strengthMet = { light: 3.5, moderate: 5, vigorous: 6 }
const cardioMet = { walking: 3.5, elliptical: 5, cycling: 6, running: 8, jump_rope: 10 }
const intensityScale = { light: 0.75, moderate: 1, vigorous: 1.25 }
const numberFormat = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 2 })

function freshStrengthExercise() {
  return { exercise_name: '', sets: '3', repetitions: '10', weight: '0' }
}

function estimateCalories({ kind, intensity, currentWeightKg, durationMinutes, cardioActivity, strengthExercises, weightUnit }) {
  const bodyWeight = Number(currentWeightKg)
  if (!Number.isFinite(bodyWeight) || bodyWeight <= 0) return null

  let duration = Number(durationMinutes)
  let met
  if (kind === 'cardio') {
    if (!duration || !cardioMet[cardioActivity]) return null
    met = cardioMet[cardioActivity] * intensityScale[intensity]
  } else {
    duration = strengthExercises.reduce((total, exercise) => {
      const sets = Number(exercise.sets)
      const repetitions = Number(exercise.repetitions)
      return total + (sets > 0 && repetitions > 0 ? sets * (1.8 + 0.06 * repetitions) : 0)
    }, 0)
    if (durationMinutes !== '') duration = Number(durationMinutes)
    if (!duration) return null
    met = strengthMet[intensity]
    const heaviestLoadKg = Math.max(0, ...strengthExercises.map((exercise) => {
      const weight = Number(exercise.weight)
      return weightUnit === 'lb' ? weight * 0.453592 : weight
    }))
    if (heaviestLoadKg >= bodyWeight * 0.5) met += 0.4
  }
  return Math.round((met * 3.5 * bodyWeight / 200 * duration) * 100) / 100
}

export function ExerciseForm({ date, currentWeightKg, onSaved }) {
  const [kind, setKind] = useState('fuerza')
  const [weightUnit, setWeightUnit] = useState('kg')
  const [intensity, setIntensity] = useState('moderate')
  const [cardioActivity, setCardioActivity] = useState('walking')
  const [calorieMode, setCalorieMode] = useState('automatic')
  const [estimatedKcal, setEstimatedKcal] = useState('')
  const [durationMinutes, setDurationMinutes] = useState('')
  const [strengthExercises, setStrengthExercises] = useState([freshStrengthExercise()])
  const [error, setError] = useState('')
  const [isSaving, setIsSaving] = useState(false)

  const estimatedCalories = estimateCalories({
    kind,
    intensity,
    currentWeightKg,
    durationMinutes,
    cardioActivity,
    strengthExercises,
    weightUnit,
  })

  function updateExercise(index, field, value) {
    setStrengthExercises((current) => current.map((exercise, exerciseIndex) => (
      exerciseIndex === index ? { ...exercise, [field]: value } : exercise
    )))
  }

  function chooseKind(value) {
    setKind(value)
    setError('')
  }

  function changeWeightUnit(nextUnit) {
    if (nextUnit !== weightUnit) {
      const factor = nextUnit === 'kg' ? 0.453592 : 1 / 0.453592
      setStrengthExercises((current) => current.map((exercise) => ({
        ...exercise,
        weight: String(Math.round(Number(exercise.weight || 0) * factor * 10) / 10),
      })))
      setWeightUnit(nextUnit)
    }
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    const payload = {
      date,
      kind,
      weight_unit: weightUnit,
      intensity,
      calorie_mode: calorieMode,
      estimated_kcal: calorieMode === 'manual' && estimatedKcal !== '' ? Number(estimatedKcal) : null,
      ...(kind === 'cardio'
        ? { duration_minutes: Number(durationMinutes), cardio_activity: cardioActivity }
        : {
            ...(durationMinutes !== '' ? { duration_minutes: Number(durationMinutes) } : {}),
            strength_exercises: strengthExercises.map((exercise) => ({
              exercise_name: exercise.exercise_name.trim(),
              sets: [{
                sets: Number(exercise.sets),
                repetitions: Number(exercise.repetitions),
                weight: Number(exercise.weight),
              }],
            })),
          }),
    }

    if (kind === 'cardio' && !payload.duration_minutes) {
      setError('Indica la duración del ejercicio de cardio.')
      return
    }
    if (kind === 'fuerza' && strengthExercises.some((exercise) => !exercise.exercise_name.trim())) {
      setError('Escribe el nombre de cada ejercicio de fuerza.')
      return
    }

    setIsSaving(true)
    try {
      const { data } = await api.post('/exercises', payload)
      onSaved(data)
      setCalorieMode('automatic')
      setEstimatedKcal('')
      setDurationMinutes('')
      setStrengthExercises([freshStrengthExercise()])
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudo guardar el ejercicio. Revisa los datos e inténtalo nuevamente.')
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="grid grid-cols-2 gap-2 rounded-xl bg-stone-100 p-1">
        {['fuerza', 'cardio'].map((option) => (
          <button key={option} type="button" onClick={() => chooseKind(option)} className={`rounded-lg px-3 py-2 text-sm font-medium capitalize transition ${kind === option ? 'bg-white text-[#176b49] shadow-sm' : 'text-stone-500 hover:text-stone-800'}`}>
            {option}
          </button>
        ))}
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <fieldset className="min-w-0 border-0 p-0 text-xs font-medium text-stone-600">
          <legend>Unidad de peso</legend>
          <div className="exercise-unit-toggle" role="group" aria-label="Unidad de peso">
            {['kg', 'lb'].map((unit) => (
              <button key={unit} type="button" aria-pressed={weightUnit === unit} onClick={() => changeWeightUnit(unit)}>
                {unit === 'kg' ? 'Kilogramos · kg' : 'Libras · lb'}
              </button>
            ))}
          </div>
        </fieldset>
        <label className="text-xs font-medium text-stone-600">
          Intensidad
          <select aria-label="Intensidad" value={intensity} onChange={(event) => setIntensity(event.target.value)} className="mt-1.5 w-full rounded-xl border border-stone-200 px-3 py-2.5 text-sm">
            <option value="light">Ligera</option>
            <option value="moderate">Moderada</option>
            <option value="vigorous">Vigorosa</option>
          </select>
        </label>
      </div>

      {kind === 'cardio' ? (
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="text-xs font-medium text-stone-600">
            Actividad de cardio
            <select aria-label="Actividad de cardio" value={cardioActivity} onChange={(event) => setCardioActivity(event.target.value)} className="mt-1.5 w-full rounded-xl border border-stone-200 px-3 py-2.5 text-sm">
              <option value="walking">Caminata</option>
              <option value="elliptical">Elíptica</option>
              <option value="cycling">Ciclismo</option>
              <option value="running">Correr</option>
              <option value="jump_rope">Saltar cuerda</option>
            </select>
          </label>
          <label className="text-xs font-medium text-stone-600">
            Duración (minutos)
            <input type="number" min="1" max="1440" step="1" required value={durationMinutes} onChange={(event) => setDurationMinutes(event.target.value)} className="mt-1.5 w-full rounded-xl border border-stone-200 px-3 py-2.5 text-sm" />
          </label>
        </div>
      ) : (
        <>
          <div className="space-y-3">
            {strengthExercises.map((exercise, index) => (
              <fieldset key={index} className="rounded-xl border border-stone-100 p-3">
                <legend className="px-1 text-xs font-medium text-stone-600">Ejercicio {index + 1}</legend>
                <div className="flex gap-2">
                  <input aria-label={`Nombre del ejercicio ${index + 1}`} type="text" required maxLength={120} value={exercise.exercise_name} onChange={(event) => updateExercise(index, 'exercise_name', event.target.value)} placeholder="Por ejemplo: sentadilla" className="min-w-0 flex-1 rounded-lg border border-stone-200 px-3 py-2 text-sm" />
                  {strengthExercises.length > 1 && <button type="button" aria-label={`Quitar ejercicio ${index + 1}`} onClick={() => setStrengthExercises((current) => current.filter((_, exerciseIndex) => exerciseIndex !== index))} className="grid size-9 shrink-0 place-items-center rounded-lg text-stone-400 hover:bg-rose-50 hover:text-rose-600"><Trash2 size={15} /></button>}
                </div>
                <div className="mt-2 grid grid-cols-3 gap-2">
                  <label className="text-[11px] text-stone-500">Series<input aria-label={`Series ejercicio ${index + 1}`} type="number" min="1" max="100" required value={exercise.sets} onChange={(event) => updateExercise(index, 'sets', event.target.value)} className="mt-1 w-full rounded-lg border border-stone-200 px-2 py-2 text-sm text-stone-800" /></label>
                  <label className="text-[11px] text-stone-500">Repeticiones<input aria-label={`Repeticiones ejercicio ${index + 1}`} type="number" min="1" max="1000" required value={exercise.repetitions} onChange={(event) => updateExercise(index, 'repetitions', event.target.value)} className="mt-1 w-full rounded-lg border border-stone-200 px-2 py-2 text-sm text-stone-800" /></label>
                  <label className="text-[11px] text-stone-500">Peso ({weightUnit})<input aria-label={`Peso ejercicio ${index + 1}`} type="number" min="0" max="2000" step="0.1" required value={exercise.weight} onChange={(event) => updateExercise(index, 'weight', event.target.value)} className="mt-1 w-full rounded-lg border border-stone-200 px-2 py-2 text-sm text-stone-800" /></label>
                </div>
              </fieldset>
            ))}
          </div>
          <button type="button" onClick={() => setStrengthExercises((current) => [...current, freshStrengthExercise()])} className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#176b49] hover:underline"><Plus size={15} /> Agregar otro ejercicio</button>
          <label className="block text-xs font-medium text-stone-600">
            Duración real (minutos, opcional)
            <input type="number" min="0.1" max="1440" step="0.1" value={durationMinutes} onChange={(event) => setDurationMinutes(event.target.value)} className="mt-1.5 w-full rounded-xl border border-stone-200 px-3 py-2.5 text-sm" />
            <span className="mt-1 block font-normal text-stone-400">Si la dejas vacía, se estima usando series y repeticiones.</span>
          </label>
        </>
      )}

      <label className="block text-xs font-medium text-stone-600">
        Cálculo de calorías
        <select aria-label="Cálculo de calorías" value={calorieMode} onChange={(event) => setCalorieMode(event.target.value)} className="mt-1.5 w-full rounded-xl border border-stone-200 px-3 py-2.5 text-sm">
          <option value="automatic">Automático (estimación MET)</option>
          <option value="manual">Manual</option>
        </select>
      </label>
      {calorieMode === 'manual' ? (
        <>
          <label className="block text-xs font-medium text-stone-600">
            Calorías registradas (kcal)
            <input aria-label="Calorías registradas (kcal)" type="number" min="0" max="10000" step="0.01" value={estimatedKcal} onChange={(event) => setEstimatedKcal(event.target.value)} className="mt-1.5 w-full rounded-xl border border-stone-200 px-3 py-2.5 text-sm" />
            <span className="mt-1 block font-normal text-stone-400">Si lo dejas vacío, se calcula automáticamente.</span>
          </label>
          {estimatedKcal === '' && estimatedCalories != null && (
            <p role="status" className="exercise-calorie-preview">
              Sin calorías manuales, se estimarán {numberFormat.format(estimatedCalories)} kcal.
            </p>
          )}
        </>
      ) : (
        <p role="status" className="exercise-calorie-preview">
          {estimatedCalories == null
            ? 'Completa tu peso actual en el perfil y los datos del ejercicio para ver el estimado.'
            : `Estimado: ${numberFormat.format(estimatedCalories)} kcal`}
        </p>
      )}

      {error && <p role="alert" className="rounded-xl bg-rose-50 px-3 py-2.5 text-xs text-rose-700">{error}</p>}
      <button disabled={isSaving} className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#176b49] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#12583c] disabled:opacity-60">
        <Save size={16} /> {isSaving ? 'Guardando…' : 'Guardar ejercicio'}
      </button>
    </form>
  )
}
