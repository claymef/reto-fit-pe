import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Activity, ArrowLeft, Scale, Trash2 } from 'lucide-react'
import api from '../../api/client'
import { useAuth } from '../../auth/useAuth'
import { WeighInForm } from './WeighInForm'
import { WeightProgressChart } from './WeightProgressChart'
import { WeightProjectionEstimator } from './WeightProjectionEstimator'

const weightFormat = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 1 })

export function ProgressPage() {
  const { profile, refreshProfile } = useAuth()
  const [weighIns, setWeighIns] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')
  const [editorOpen, setEditorOpen] = useState(false)
  const [editingWeighIn, setEditingWeighIn] = useState(null)
  const [projection, setProjection] = useState(null)

  const loadWeighIns = useCallback(async () => {
    setError('')
    try {
      const { data } = await api.get('/weigh-ins')
      setWeighIns(data.results)
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudo cargar tu historial de pesajes.')
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    const timer = window.setTimeout(loadWeighIns, 0)
    return () => window.clearTimeout(timer)
  }, [loadWeighIns])

  useEffect(() => {
    api.get('/progress/weight-projection')
      .then(({ data }) => setProjection(data))
      .catch(() => setProjection(null))
  }, [weighIns])

  async function handleSaved() {
    setEditorOpen(false)
    setEditingWeighIn(null)
    try {
      await Promise.all([loadWeighIns(), refreshProfile()])
    } catch (requestError) {
      setError(requestError.message || 'El pesaje se guardó, pero no se pudo actualizar el perfil.')
    }
  }

  async function handleDelete(weighIn) {
    setError('')
    try {
      await api.delete(`/weigh-ins/${weighIn.id}`)
      try {
        await Promise.all([loadWeighIns(), refreshProfile()])
      } catch (requestError) {
        setError(requestError.message || 'El pesaje se eliminó, pero no se pudo actualizar el perfil.')
      }
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudo eliminar el pesaje. Inténtalo nuevamente.')
    }
  }

  return (
    <main className="mx-auto min-h-screen max-w-5xl px-4 py-5 sm:px-8 sm:py-8">
      <header className="page-brand-header mb-6 flex items-center justify-between gap-3">
        <Link to="/" className="flex items-center gap-3">
          <span className="grid size-11 place-items-center rounded-2xl bg-energy"><Activity size={21} /></span>
          <span><span className="block text-base font-bold text-stone-900">RetoFit PE</span><span className="block text-xs text-stone-500">Progreso de peso</span></span>
        </Link>
        <Link to="/" className="inline-flex items-center gap-2 rounded-xl border border-stone-200 bg-white px-3 py-2.5 text-sm text-stone-600"><ArrowLeft size={16} /> Panel diario</Link>
      </header>

      <section className="mb-5 rounded-[1.75rem] bg-hero-surface p-5 text-white sm:p-7">
        <p className="text-xs font-bold uppercase tracking-[0.17em] text-lime-200">Tu historial</p>
        <h1 className="mt-2 text-2xl font-semibold sm:text-3xl">Registra tu progreso</h1>
        <p className="mt-2 text-sm text-white/75">El pesaje más reciente actualiza tu peso actual y las metas relacionadas.</p>
      </section>

      {error && <p role="alert" className="mb-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</p>}
      {isLoading && <div role="status" aria-label="Cargando pesajes" className="mb-4 grid gap-3 sm:grid-cols-2"><div className="skeleton skeleton-block" /><div className="skeleton skeleton-block" /></div>}

      <div className="grid gap-5 lg:grid-cols-[1.2fr_0.8fr]">
        <div className="space-y-5">
          <WeightProgressChart weighIns={weighIns} goalWeight={profile?.goal_weight_kg} />
          <WeightProjectionEstimator projection={projection} />
          <section className="rounded-2xl border border-stone-100 bg-white p-4 sm:p-5">
            <h2 className="mb-3 font-semibold text-stone-900">Pesajes registrados</h2>
            {weighIns.length === 0 ? (
              <p className="text-sm text-stone-500">Aún no tienes pesajes guardados.</p>
            ) : (
              <ul className="divide-y divide-stone-100">
                {[...weighIns].reverse().map((weighIn) => (
                  <li key={weighIn.id} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
                    <div className="flex items-center gap-3">
                      <span className="grid size-9 place-items-center rounded-xl bg-green-50 text-accent"><Scale size={17} /></span>
                      <div><p className="text-sm font-semibold text-stone-800">{weightFormat.format(weighIn.weight_kg)} kg</p><p className="text-xs text-stone-500">{weighIn.date}</p></div>
                    </div>
                    <div className="flex gap-2">
                      <button type="button" onClick={() => { setEditingWeighIn(weighIn); setEditorOpen(true) }} className="rounded-lg border border-stone-200 px-3 py-2 text-xs font-medium text-stone-600">Editar</button>
                      <button type="button" aria-label={`Eliminar pesaje del ${weighIn.date}`} onClick={() => handleDelete(weighIn)} className="grid size-9 place-items-center rounded-lg border border-stone-200 text-stone-500 hover:text-rose-700"><Trash2 size={15} /></button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>

        <section className="h-fit rounded-2xl border border-stone-100 bg-white p-4 sm:p-5">
          <div className="mb-4 flex items-start justify-between gap-3">
            <div><h2 className="font-semibold text-stone-900">{editingWeighIn ? 'Editar pesaje' : 'Nuevo pesaje'}</h2><p className="mt-1 text-xs text-stone-500">Registra el peso medido y su fecha.</p></div>
            {!editorOpen && <button type="button" onClick={() => { setEditingWeighIn(null); setEditorOpen(true) }} className="rounded-xl bg-energy px-3 py-2 text-xs font-semibold">+ Agregar</button>}
          </div>
          {(editorOpen || weighIns.length === 0) && (
            <WeighInForm
              key={editingWeighIn?.id || 'new'}
              weighIn={editingWeighIn}
              initialWeight={profile?.current_weight_kg}
              onSaved={handleSaved}
              onCancel={weighIns.length ? () => { setEditorOpen(false); setEditingWeighIn(null) } : undefined}
            />
          )}
          {profile?.current_weight_kg != null && <p className="mt-4 border-t border-stone-100 pt-3 text-xs text-stone-500">Peso actual del perfil: {weightFormat.format(profile.current_weight_kg)} kg</p>}
        </section>
      </div>
    </main>
  )
}
