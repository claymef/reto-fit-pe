import { useState } from 'react'
import api from '../../api/client'

function localDate() {
  return new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10)
}

export function WeighInForm({ weighIn, initialWeight, onSaved, onCancel }) {
  const [date, setDate] = useState(weighIn?.date || localDate())
  const [weight, setWeight] = useState(weighIn?.weight_kg ?? initialWeight ?? '')
  const [error, setError] = useState('')
  const [isSaving, setIsSaving] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setIsSaving(true)
    try {
      const payload = { date, weight_kg: Number(weight) }
      const { data } = weighIn
        ? await api.patch(`/weigh-ins/${weighIn.id}`, payload)
        : await api.post('/weigh-ins', payload)
      onSaved(data)
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudo guardar el pesaje. Revisa los datos e inténtalo nuevamente.')
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <form className="space-y-3" onSubmit={handleSubmit}>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="text-xs font-medium text-stone-600">
          Fecha del pesaje
          <input
            aria-label="Fecha del pesaje"
            className="mt-1.5 w-full rounded-xl border border-stone-200 bg-white px-3 py-2.5 text-sm"
            type="date"
            required
            value={date}
            onChange={(event) => setDate(event.target.value)}
          />
        </label>
        <label className="text-xs font-medium text-stone-600">
          Peso (kg)
          <input
            aria-label="Peso (kg)"
            className="mt-1.5 w-full rounded-xl border border-stone-200 bg-white px-3 py-2.5 text-sm"
            type="number"
            min="25"
            max="500"
            step="0.1"
            required
            value={weight}
            onChange={(event) => setWeight(event.target.value)}
          />
        </label>
      </div>
      {error && <p role="alert" className="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-700">{error}</p>}
      <div className="flex flex-wrap gap-2">
        <button disabled={isSaving} className="rounded-xl bg-[#176b49] px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-60">
          {isSaving ? 'Guardando…' : weighIn ? 'Guardar cambios' : 'Registrar pesaje'}
        </button>
        {onCancel && <button type="button" onClick={onCancel} className="rounded-xl border border-stone-200 px-4 py-2.5 text-sm text-stone-600">Cancelar</button>}
      </div>
    </form>
  )
}
