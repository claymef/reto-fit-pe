import { useCallback, useEffect, useState } from 'react'
import { Activity, Dumbbell, Plus } from 'lucide-react'
import api from '../../api/client'
import { useAuth } from '../../auth/useAuth'
import { ExerciseForm } from './ExerciseForm'
import { ExerciseList } from './ExerciseList'

function localDate() {
  return new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10)
}

export function TrainingPage() {
  const { profile } = useAuth()
  const [date, setDate] = useState(localDate)
  const [exercises, setExercises] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [isFormOpen, setIsFormOpen] = useState(true)
  const [error, setError] = useState('')

  const loadExercises = useCallback(async () => {
    setIsLoading(true)
    setError('')
    try {
      const { data } = await api.get('/exercises', { params: { date } })
      setExercises(data.results)
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudieron cargar tus entrenamientos.')
    } finally {
      setIsLoading(false)
    }
  }, [date])

  useEffect(() => {
    const timer = window.setTimeout(loadExercises, 0)
    return () => window.clearTimeout(timer)
  }, [loadExercises])

  async function handleSaved() {
    setIsFormOpen(false)
    await loadExercises()
  }

  return (
    <main className="module-page training-page">
      <header className="module-heading">
        <div className="module-heading-copy">
          <span className="module-eyebrow">Entrenamiento</span>
          <h1>Fuerza y cardio</h1>
          <p>Registra tus sesiones y consulta la estimación de calorías con la fórmula MET.</p>
        </div>
        <label className="module-date">
          Fecha
          <input type="date" aria-label="Fecha de entrenamiento" value={date} onChange={(event) => setDate(event.target.value)} />
        </label>
      </header>

      {error && <p role="alert" className="module-alert">{error}</p>}
      <div className="module-columns training-columns">
        <section className="module-panel training-form-panel" aria-labelledby="training-form-heading">
          <div className="module-panel-heading">
            <div className="module-heading-copy">
              <span className="module-icon training"><Dumbbell size={18} /></span>
              <h2 id="training-form-heading">Nueva sesión</h2>
              <p>Configura duración, intensidad y carga para calcular tu gasto.</p>
            </div>
            {!isFormOpen && (
              <button type="button" className="primary-button compact" onClick={() => setIsFormOpen(true)}>
                <Plus size={16} /> Registrar sesión
              </button>
            )}
          </div>
          {isFormOpen && (
            <ExerciseForm
              date={date}
              currentWeightKg={profile?.current_weight_kg}
              onSaved={handleSaved}
            />
          )}
        </section>
        <section className="module-panel training-history-panel" aria-labelledby="training-history-heading">
          <div className="module-panel-heading">
            <div className="module-heading-copy">
              <span className="module-eyebrow">Tu actividad</span>
              <h2 id="training-history-heading">Entrenamientos del día</h2>
              <p>El historial incluye la unidad de carga y las calorías calculadas.</p>
            </div>
            <span className="module-count"><Activity size={14} /> {exercises.length}</span>
          </div>
          {isLoading ? (
            <div role="status" aria-label="Cargando entrenamientos" className="module-loading">
              <div className="skeleton skeleton-block" />
              <div className="skeleton skeleton-block" />
            </div>
          ) : <ExerciseList exercises={exercises} onDeleted={loadExercises} />}
        </section>
      </div>
    </main>
  )
}
