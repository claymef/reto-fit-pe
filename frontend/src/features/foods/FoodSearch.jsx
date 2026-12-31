import { useEffect, useState } from 'react'
import { Search } from 'lucide-react'
import api from '../../api/client'
import { FoodResult } from './FoodResult'

export function FoodSearch({ onSelect, type = 'ingredient' }) {
  const [query, setQuery] = useState('')
  const [groupCode, setGroupCode] = useState('')
  const [dishCategory, setDishCategory] = useState('')
  const [offset, setOffset] = useState(0)
  const [foods, setFoods] = useState([])
  const [count, setCount] = useState(0)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    const timer = window.setTimeout(async () => {
      setIsLoading(true)
      setError('')
      try {
        const { data } = await api.get('/nutrition/foods', {
          params: {
            q: query.trim(),
            limit: 12,
            offset,
            type,
            ...(groupCode ? { group_code: groupCode } : {}),
            ...(type === 'prepared' && dishCategory ? { dish_category: dishCategory } : {}),
          },
          signal: controller.signal,
        })
        setFoods((current) => offset ? [...current, ...data.results] : data.results)
        setCount(data.count)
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
  }, [dishCategory, groupCode, offset, query, type])

  return (
    <section className="overflow-hidden rounded-2xl border border-stone-100 bg-white">
      <label className="relative block border-b border-stone-100">
        <Search className="absolute left-4 top-1/2 -translate-y-1/2 text-stone-400" size={18} />
        <input
          type="search"
          value={query}
          onChange={(event) => { setQuery(event.target.value); setOffset(0) }}
          placeholder="Busca un alimento peruano…"
          aria-label="Buscar alimentos"
          className="w-full bg-white py-3.5 pl-11 pr-4 text-sm outline-none placeholder:text-stone-400"
        />
      </label>
      <div className="flex flex-wrap gap-2 border-b border-stone-100 px-3 py-2">
        <label className="text-[11px] text-stone-500">
          Grupo
          <select
            aria-label="Filtrar por grupo"
            value={groupCode}
            onChange={(event) => { setGroupCode(event.target.value); setOffset(0) }}
            className="ml-1 rounded-lg border border-stone-200 bg-white px-2 py-1 text-xs text-stone-700"
          >
            <option value="">Todos</option>
            {['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'J', 'K', 'L', 'Q', 'S', 'T', 'U'].map((code) => (
              <option key={code} value={code}>{code}</option>
            ))}
          </select>
        </label>
        {type === 'prepared' && (
          <label className="text-[11px] text-stone-500">
            Tipo de plato
            <select
              aria-label="Filtrar por categoría del plato"
              value={dishCategory}
              onChange={(event) => { setDishCategory(event.target.value); setOffset(0) }}
              className="ml-1 rounded-lg border border-stone-200 bg-white px-2 py-1 text-xs text-stone-700"
            >
              <option value="">Todos</option>
              <option value="ENTRADAS">Entradas</option>
              <option value="SEGUNDOS">Segundos</option>
            </select>
          </label>
        )}
      </div>
      <div className="max-h-72 overflow-y-auto">
        {isLoading && <div role="status" aria-label="Buscando alimentos" className="space-y-3 px-4 py-5"><div className="skeleton skeleton-line" /><div className="skeleton skeleton-line w-2/3" /><div className="skeleton skeleton-line w-4/5" /></div>}
        {!isLoading && error && <p role="alert" className="px-4 py-5 text-center text-xs text-rose-700">{error}</p>}
        {!isLoading && !error && foods.length === 0 && (
          <p className="px-4 py-5 text-center text-xs text-stone-500">No encontramos alimentos. Prueba con otro nombre.</p>
        )}
        {!isLoading && !error && foods.map((food) => (
          <FoodResult key={food.id} food={food} onSelect={onSelect} />
        ))}
        {!isLoading && !error && offset + 12 < count && (
          <button
            type="button"
            onClick={() => setOffset((current) => current + 12)}
            className="w-full px-4 py-3 text-xs font-semibold text-[#176b49] hover:bg-green-50"
          >
            Cargar más
          </button>
        )}
      </div>
    </section>
  )
}
