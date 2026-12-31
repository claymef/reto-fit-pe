import { useEffect, useState } from 'react'
import { Search } from 'lucide-react'
import api from '../../api/client'
import { FoodResult } from './FoodResult'

export function FoodSearch({ onSelect }) {
  const [query, setQuery] = useState('')
  const [foods, setFoods] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    const timer = window.setTimeout(async () => {
      setIsLoading(true)
      setError('')
      try {
        const { data } = await api.get('/foods', {
          params: { q: query.trim(), limit: 12 },
          signal: controller.signal,
        })
        setFoods(data.results)
      } catch (requestError) {
        if (requestError.code !== 'ERR_CANCELED') {
          setError(requestError.response?.data?.error?.message || 'No se pudo buscar alimentos. Inténtalo nuevamente.')
        }
      } finally {
        if (!controller.signal.aborted) setIsLoading(false)
      }
    }, 250)

    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [query])

  return (
    <section className="overflow-hidden rounded-2xl border border-stone-100 bg-white">
      <label className="relative block border-b border-stone-100">
        <Search className="absolute left-4 top-1/2 -translate-y-1/2 text-stone-400" size={18} />
        <input
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Busca un alimento peruano…"
          aria-label="Buscar alimentos"
          className="w-full bg-white py-3.5 pl-11 pr-4 text-sm outline-none placeholder:text-stone-400"
        />
      </label>
      <div className="max-h-72 overflow-y-auto">
        {isLoading && <p className="px-4 py-5 text-center text-xs text-stone-500">Buscando en el catálogo…</p>}
        {!isLoading && error && <p role="alert" className="px-4 py-5 text-center text-xs text-rose-700">{error}</p>}
        {!isLoading && !error && foods.length === 0 && (
          <p className="px-4 py-5 text-center text-xs text-stone-500">No encontramos alimentos. Prueba con otro nombre.</p>
        )}
        {!isLoading && !error && foods.map((food) => (
          <FoodResult key={food.id} food={food} onSelect={onSelect} />
        ))}
      </div>
    </section>
  )
}
