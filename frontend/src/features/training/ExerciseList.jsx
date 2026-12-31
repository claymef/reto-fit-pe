import { useState } from 'react'
import { Bike, Dumbbell, Trash2 } from 'lucide-react'
import api from '../../api/client'

const numberFormat = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 1 })
const cardioActivityLabels = {
  walking: 'Caminata',
  elliptical: 'Elíptica',
  cycling: 'Ciclismo',
  running: 'Correr',
  jump_rope: 'Saltar cuerda',
}
const intensityLabels = { light: 'Ligera', moderate: 'Moderada', vigorous: 'Vigorosa' }

export function ExerciseList({ exercises, onDeleted }) {
  const [deletingId, setDeletingId] = useState(null)
  const [error, setError] = useState('')

  async function removeExercise(exercise) {
    setError('')
    setDeletingId(exercise.id)
    try {
      await api.delete(`/exercises/${exercise.id}`)
      onDeleted(exercise.id)
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudo eliminar el ejercicio. Inténtalo nuevamente.')
    } finally {
      setDeletingId(null)
    }
  }

  if (!exercises.length) {
    return <p className="rounded-2xl border border-dashed border-stone-300 px-4 py-7 text-center text-sm text-stone-500">Aún no has registrado ejercicios para este día.</p>
  }

  return (
    <div className="space-y-3">
      {error && <p role="alert" className="rounded-xl bg-rose-50 px-3 py-2.5 text-xs text-rose-700">{error}</p>}
      {exercises.map((exercise) => (
        <article key={exercise.id} className="rounded-2xl border border-stone-100 bg-white p-4">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-2">
              <span className="grid size-9 place-items-center rounded-xl bg-green-50 text-[#176b49]">{exercise.kind === 'cardio' ? <Bike size={17} /> : <Dumbbell size={17} />}</span>
              <div>
                <p className="text-sm font-semibold capitalize text-stone-800">{exercise.kind}</p>
                <p className="text-xs text-stone-500">
                  {exercise.kind === 'cardio' && `${cardioActivityLabels[exercise.cardio_activity] || 'Cardio'} · `}
                  {exercise.duration_minutes != null && `${numberFormat.format(exercise.duration_minutes)} min · `}
                  {exercise.estimated_kcal == null
                    ? 'Sin estimación calórica'
                    : `${numberFormat.format(exercise.estimated_kcal)} kcal ${exercise.calorie_mode === 'manual' ? 'registradas' : 'estimadas'}`}
                  {` · ${intensityLabels[exercise.intensity] || 'Moderada'}`}
                </p>
              </div>
            </div>
            <button type="button" onClick={() => removeExercise(exercise)} disabled={deletingId === exercise.id} aria-label="Eliminar ejercicio" className="grid size-8 place-items-center rounded-lg text-stone-400 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-50"><Trash2 size={15} /></button>
          </div>
          {exercise.strength_exercises.length > 0 && (
            <ul className="mt-3 space-y-1 border-t border-stone-100 pt-2">
              {exercise.strength_exercises.map((detail) => (
                <li key={detail.id} className="text-xs text-stone-600">
                  {detail.exercise_name}: {detail.sets.map((set) => `${set.sets} × ${set.repetitions} · ${numberFormat.format(set.weight)} ${exercise.weight_unit}`).join(', ')}
                </li>
              ))}
            </ul>
          )}
        </article>
      ))}
    </div>
  )
}
