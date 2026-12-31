import { useEffect, useId, useRef, useState } from 'react'
import { Barcode, Camera, Pencil, Search, Trash2, X } from 'lucide-react'
import api from '../../api/client'

const nutrientFields = [
  { name: 'calories_kcal', label: 'Calorías (kcal)', required: true },
  { name: 'protein_g', label: 'Proteínas (g)', required: true },
  { name: 'fat_g', label: 'Grasas (g)', required: true },
  { name: 'carbs_g', label: 'Carbohidratos (g)', required: true },
  { name: 'sugars_g', label: 'Azúcares (g)' },
  { name: 'fiber_g', label: 'Fibra (g)' },
  { name: 'sodium_mg', label: 'Sodio (mg)' },
]
const format = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 1 })

async function createScanner(elementId) {
  const { Html5Qrcode, Html5QrcodeSupportedFormats } = await import('html5-qrcode')
  return new Html5Qrcode(elementId, {
    verbose: false,
    formatsToSupport: [
      Html5QrcodeSupportedFormats.EAN_13,
      Html5QrcodeSupportedFormats.EAN_8,
      Html5QrcodeSupportedFormats.UPC_A,
      Html5QrcodeSupportedFormats.UPC_E,
    ],
  })
}

function emptyDraft(barcode = '') {
  return {
    name: '',
    barcode,
    brand: '',
    source_type: 'USER_CUSTOM',
    input_mode: 'per_100g',
    serving_grams: '30',
    default_portion_grams: '100',
    default_portion_label: '100 g/ml',
    calories_kcal: '0',
    protein_g: '0',
    fat_g: '0',
    carbs_g: '0',
    sugars_g: '',
    fiber_g: '',
    sodium_mg: '',
  }
}

function draftFromFood(food) {
  return {
    ...emptyDraft(food.barcode || ''),
    ...food,
    source_type: food.source_type || 'OPEN_FOOD_FACTS',
    input_mode: 'per_100g',
    serving_grams: String(food.default_portion_grams || 30),
    default_portion_grams: String(food.default_portion_grams || 100),
    calories_kcal: String(food.calories_kcal ?? 0),
    protein_g: String(food.protein_g ?? 0),
    fat_g: String(food.fat_g ?? 0),
    carbs_g: String(food.carbs_g ?? 0),
    sugars_g: food.sugars_g == null ? '' : String(food.sugars_g),
    fiber_g: food.fiber_g == null ? '' : String(food.fiber_g),
    sodium_mg: food.sodium_mg == null ? '' : String(food.sodium_mg),
  }
}

function numericValue(value) {
  return value === '' ? null : Number(value)
}

export function BarcodeFoodModal({ onAddFood, onRegisterFoodNow }) {
  const generatedId = useId().replaceAll(':', '')
  const readerId = `barcode-reader-${generatedId}`
  const scannerRef = useRef(null)
  const [barcode, setBarcode] = useState('')
  const [lookup, setLookup] = useState(null)
  const [localGrams, setLocalGrams] = useState('100')
  const [localPortionMode, setLocalPortionMode] = useState('standard')
  const [draft, setDraft] = useState(null)
  const [ownProducts, setOwnProducts] = useState([])
  const [isCameraOn, setIsCameraOn] = useState(false)
  const [isLookingUp, setIsLookingUp] = useState(false)
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState('')

  async function stopScanner() {
    const scanner = scannerRef.current
    scannerRef.current = null
    if (!scanner) return
    try {
      if (scanner.isScanning) await scanner.stop()
    } catch {
      setError('No se pudo detener la cámara de forma normal.')
    } finally {
      try {
        scanner.clear()
      } catch {
        setError('No se pudo liberar completamente la cámara.')
      }
      setIsCameraOn(false)
    }
  }

  useEffect(() => () => {
    const scanner = scannerRef.current
    scannerRef.current = null
    if (!scanner) return
    const clear = () => scanner.clear()
    if (scanner.isScanning) scanner.stop().then(clear).catch(clear)
    else clear()
  }, [])

  useEffect(() => {
    api.get('/nutrition/foods', {
      params: { type: 'packaged', limit: 50, offset: 0 },
    })
      .then(({ data }) => setOwnProducts(data.results.filter((food) => food.can_edit)))
      .catch((requestError) => {
        setError(requestError.response?.data?.error?.message || 'No se pudieron cargar tus productos.')
      })
  }, [])

  async function refreshOwnProducts() {
    try {
      const { data } = await api.get('/nutrition/foods', {
        params: { type: 'packaged', limit: 50, offset: 0 },
      })
      setOwnProducts(data.results.filter((food) => food.can_edit))
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudieron actualizar tus productos.')
    }
  }

  async function findBarcode(value = barcode) {
    const sanitized = value.replace(/[^0-9]/g, '')
    setBarcode(sanitized)
    setError('')
    setLookup(null)
    if (sanitized.length < 8 || sanitized.length > 14) {
      setError('El código debe contener entre 8 y 14 dígitos.')
      return
    }
    setIsLookingUp(true)
    try {
      const { data } = await api.get(`/nutrition/foods/barcode/${encodeURIComponent(sanitized)}`)
      setLookup(data)
      if (data.status === 'found_local') {
        setLocalGrams(String(data.food.default_portion_grams || 100))
        setLocalPortionMode('standard')
        setDraft(null)
      } else if (data.status === 'found_external') {
        setDraft(draftFromFood(data.food))
        setLocalGrams(String(data.food.default_portion_grams || 100))
        setLocalPortionMode('standard')
      } else {
        setDraft(emptyDraft(data.barcode))
      }
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudo consultar el código de barras.')
    } finally {
      setIsLookingUp(false)
    }
  }

  async function startCamera() {
    setError('')
    let scanner
    try {
      scanner = await createScanner(readerId)
      scannerRef.current = scanner
      await scanner.start(
        { facingMode: 'environment' },
        { fps: 10, qrbox: { width: 280, height: 120 } },
        (decodedText) => {
          stopScanner()
          findBarcode(decodedText)
        },
        () => {},
      )
      setIsCameraOn(true)
    } catch {
      scannerRef.current = null
      scanner?.clear()
      setError('No se pudo iniciar la cámara. Revisa los permisos o usa una foto del código.')
    }
  }

  async function scanImage(file) {
    if (!file) return
    setError('')
    let scanner
    try {
      scanner = await createScanner(readerId)
      scannerRef.current = scanner
      const decodedText = await scanner.scanFile(file, true)
      scanner.clear()
      scannerRef.current = null
      await findBarcode(decodedText)
    } catch {
      scanner?.clear()
      scannerRef.current = null
      setError('No se reconoció un código de barras en esa imagen.')
    }
  }

  function setLocalPortion(mode) {
    setLocalPortionMode(mode)
    if (!lookup?.food) return
    const standard = Number(lookup.food.default_portion_grams || 100)
    if (mode === 'half') setLocalGrams(String(standard / 2))
    if (mode === 'standard') setLocalGrams(String(standard))
  }

  async function registerLocalNow(food) {
    setIsSaving(true)
    setError('')
    try {
      await onRegisterFoodNow(food, Number(localGrams))
    } catch {
      setError('No se pudo registrar el producto como comida.')
    } finally {
      setIsSaving(false)
    }
  }

  function updateDraft(field, value) {
    setDraft((current) => ({ ...current, [field]: value }))
  }

  function changeInputMode(nextMode) {
    setDraft((current) => {
      if (!current || current.input_mode === nextMode) return current
      const portion = Number(current.serving_grams)
        || Number(current.default_portion_grams)
        || 100
      const factor = nextMode === 'per_serving' ? portion / 100 : 100 / portion
      return {
        ...current,
        input_mode: nextMode,
        ...Object.fromEntries(nutrientFields.map(({ name }) => [
          name,
          current[name] === '' ? '' : String((Number(current[name]) || 0) * factor),
        ])),
      }
    })
  }

  async function saveProduct(registerNow = false) {
    if (!draft?.name.trim()) {
      setError('Ingresa el nombre del producto.')
      return
    }
    setIsSaving(true)
    setError('')
    const isPerServing = draft.input_mode === 'per_serving'
    const portionGrams = isPerServing
      ? Number(draft.serving_grams)
      : Number(draft.default_portion_grams)
    if (!Number.isFinite(portionGrams) || portionGrams <= 0) {
      setError('Indica una porción mayor a cero gramos o mililitros.')
      setIsSaving(false)
      return
    }
    const payload = {
      name: draft.name.trim(),
      barcode: draft.barcode || null,
      brand: draft.brand,
      input_mode: draft.input_mode,
      source_type: draft.source_type || 'USER_CUSTOM',
      ...(isPerServing ? { serving_grams: portionGrams } : {}),
      default_portion_grams: portionGrams,
      default_portion_label: draft.default_portion_label,
      ...Object.fromEntries(nutrientFields.map(({ name }) => [name, numericValue(draft[name])])),
    }
    try {
      const response = draft.id
        ? await api.patch(`/nutrition/foods/custom/${draft.id}`, payload)
        : await api.post('/nutrition/foods/custom', payload)
      await refreshOwnProducts()
      if (registerNow) {
        await onRegisterFoodNow(response.data, portionGrams)
      }
      setDraft(null)
      setLookup(null)
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudo guardar el producto.')
    } finally {
      setIsSaving(false)
    }
  }

  async function removeProduct(food) {
    if (!window.confirm(`¿Eliminar “${food.name}” de Mis Empaquetados?`)) return
    setError('')
    try {
      await api.delete(`/nutrition/foods/custom/${food.id}`)
      await refreshOwnProducts()
    } catch (requestError) {
      setError(requestError.response?.data?.error?.message || 'No se pudo eliminar el producto.')
    }
  }

  const factor = draft?.input_mode === 'per_serving' && Number(draft.serving_grams) > 0
    ? 100 / Number(draft.serving_grams)
    : 1

  return (
    <section className="space-y-4 rounded-2xl border border-stone-100 bg-white p-3">
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={isCameraOn ? stopScanner : startCamera}
          className="inline-flex items-center gap-2 rounded-xl bg-[#176b49] px-3 py-2 text-xs font-semibold text-white"
        >
          <Camera size={15} /> {isCameraOn ? 'Detener cámara' : 'Escanear con cámara'}
        </button>
        <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-stone-200 px-3 py-2 text-xs font-semibold text-stone-700">
          <Barcode size={15} /> Subir foto
          <input
            type="file"
            accept="image/*"
            aria-label="Subir foto del código de barras"
            className="sr-only"
            onChange={(event) => scanImage(event.target.files?.[0])}
          />
        </label>
        <button type="button" onClick={() => { setDraft(emptyDraft()); setLookup(null) }} className="rounded-xl border border-stone-200 px-3 py-2 text-xs font-semibold text-stone-700">
          Crear producto manual
        </button>
      </div>

      <div id={readerId} className="overflow-hidden rounded-xl" />

      <form
        onSubmit={(event) => { event.preventDefault(); findBarcode() }}
        className="flex gap-2"
      >
        <label className="sr-only" htmlFor={`${readerId}-manual`}>Código de barras</label>
        <input
          id={`${readerId}-manual`}
          inputMode="numeric"
          autoComplete="off"
          value={barcode}
          onChange={(event) => setBarcode(event.target.value)}
          placeholder="Ingresa el código de barras"
          className="min-w-0 flex-1 rounded-xl border border-stone-200 px-3 py-2.5 text-sm"
        />
        <button disabled={isLookingUp} className="inline-flex items-center gap-1.5 rounded-xl bg-stone-100 px-3 py-2 text-xs font-semibold text-stone-700 disabled:opacity-50">
          <Search size={14} /> {isLookingUp ? 'Buscando…' : 'Buscar'}
        </button>
      </form>

      {lookup?.status === 'found_local' && (
        <article className="rounded-xl border border-green-100 bg-green-50 p-3">
          <p className="text-xs font-semibold text-[#176b49]">Producto encontrado en tu catálogo</p>
          <p className="mt-1 text-sm font-semibold text-stone-800">{lookup.food.name}</p>
          <p className="mt-1 text-xs text-stone-600">
            {format.format(lookup.food.calories_kcal)} kcal / 100 g · {lookup.food.brand || 'Sin marca'}
          </p>
          <label className="mt-3 flex items-center gap-2 text-xs text-stone-600">
            Cantidad
            <select
              aria-label={`Porción de ${lookup.food.name}`}
              value={localPortionMode}
              onChange={(event) => setLocalPortion(event.target.value)}
              className="max-w-36 rounded-lg border border-stone-200 px-2 py-1.5"
            >
              <option value="half">½ porción</option>
              <option value="standard">Porción estándar</option>
              <option value="custom">Gramos exactos</option>
            </select>
            <input
              type="number"
              aria-label="Cantidad en g/ml"
              min="0.1"
              step="0.1"
              value={localGrams}
              onChange={(event) => { setLocalPortionMode('custom'); setLocalGrams(event.target.value) }}
              className="w-24 rounded-lg border border-stone-200 px-2 py-1.5"
            />
            g/ml
          </label>
          <div className="mt-3 flex flex-wrap gap-2">
            <button type="button" onClick={() => onAddFood({ ...lookup.food, default_portion_grams: Number(localGrams) })} className="rounded-lg bg-[#176b49] px-3 py-2 text-xs font-semibold text-white">Agregar a la comida</button>
            <button type="button" disabled={isSaving} onClick={() => registerLocalNow(lookup.food)} className="rounded-lg border border-green-200 px-3 py-2 text-xs font-semibold text-[#176b49] disabled:opacity-50">Registrar comida ahora</button>
          </div>
        </article>
      )}
      {lookup?.status === 'found_external' && (
        <p className="rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-800">
          Encontrado en Open Food Facts. Revisa la información nutricional antes de guardarlo en Mis Empaquetados.
        </p>
      )}
      {lookup?.status === 'not_found' && (
        <p className="rounded-xl bg-stone-50 px-3 py-2 text-xs text-stone-600">
          No encontramos el producto. Completa la etiqueta nutricional para guardarlo manualmente.
        </p>
      )}

      {draft && (
        <div className="space-y-3 rounded-xl border border-stone-100 bg-stone-50 p-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-stone-800">{draft.id ? 'Editar producto' : 'Datos del producto'}</h3>
            <button type="button" aria-label="Cerrar formulario de producto" onClick={() => setDraft(null)} className="grid size-7 place-items-center rounded-lg text-stone-400 hover:bg-white">
              <X size={15} />
            </button>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="text-xs font-medium text-stone-600">
              Producto
              <input required maxLength="200" value={draft.name} onChange={(event) => updateDraft('name', event.target.value)} className="mt-1 w-full rounded-lg border border-stone-200 bg-white px-2.5 py-2 text-sm" />
            </label>
            <label className="text-xs font-medium text-stone-600">
              Marca
              <input maxLength="120" value={draft.brand} onChange={(event) => updateDraft('brand', event.target.value)} className="mt-1 w-full rounded-lg border border-stone-200 bg-white px-2.5 py-2 text-sm" />
            </label>
            <label className="text-xs font-medium text-stone-600">
              Código de barras
              <input inputMode="numeric" value={draft.barcode} onChange={(event) => updateDraft('barcode', event.target.value)} className="mt-1 w-full rounded-lg border border-stone-200 bg-white px-2.5 py-2 text-sm" />
            </label>
            <label className="text-xs font-medium text-stone-600">
              Valores de la etiqueta
              <select value={draft.input_mode} onChange={(event) => changeInputMode(event.target.value)} className="mt-1 w-full rounded-lg border border-stone-200 bg-white px-2.5 py-2 text-sm">
                <option value="per_100g">Por 100 g/ml</option>
                <option value="per_serving">Por porción</option>
              </select>
            </label>
          </div>
          {draft.input_mode === 'per_serving' ? (
            <label className="block text-xs font-medium text-stone-600">
              Tamaño de porción (g/ml)
              <input required type="number" min="0.1" step="0.1" value={draft.serving_grams} onChange={(event) => updateDraft('serving_grams', event.target.value)} className="mt-1 w-full rounded-lg border border-stone-200 bg-white px-2.5 py-2 text-sm" />
            </label>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="text-xs font-medium text-stone-600">
                Porción habitual (g/ml)
                <input type="number" min="0.1" step="0.1" value={draft.default_portion_grams} onChange={(event) => updateDraft('default_portion_grams', event.target.value)} className="mt-1 w-full rounded-lg border border-stone-200 bg-white px-2.5 py-2 text-sm" />
              </label>
              <label className="text-xs font-medium text-stone-600">
                Etiqueta de porción
                <input maxLength="120" value={draft.default_portion_label} onChange={(event) => updateDraft('default_portion_label', event.target.value)} placeholder="1 paquete (38 g)" className="mt-1 w-full rounded-lg border border-stone-200 bg-white px-2.5 py-2 text-sm" />
              </label>
            </div>
          )}
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {nutrientFields.map(({ name, label, required }) => (
              <label key={name} className="text-[11px] font-medium text-stone-600">
                {label}
                <input
                  required={required}
                  type="number"
                  min="0"
                  step="0.01"
                  value={draft[name]}
                  onChange={(event) => updateDraft(name, event.target.value)}
                  className="mt-1 w-full rounded-lg border border-stone-200 bg-white px-2 py-2 text-xs"
                />
              </label>
            ))}
          </div>
          <p className="rounded-lg bg-white px-3 py-2 text-xs text-stone-600">
            Vista previa por 100 g/ml: {format.format((Number(draft.calories_kcal) || 0) * factor)} kcal · P {format.format((Number(draft.protein_g) || 0) * factor)} g · C {format.format((Number(draft.carbs_g) || 0) * factor)} g · G {format.format((Number(draft.fat_g) || 0) * factor)} g · Azúcares {format.format((Number(draft.sugars_g) || 0) * factor)} g
          </p>
          <div className="flex flex-wrap gap-2">
            <button type="button" disabled={isSaving} onClick={() => saveProduct(false)} className="rounded-lg bg-[#176b49] px-3 py-2 text-xs font-semibold text-white disabled:opacity-50">
              {isSaving ? 'Guardando…' : draft.id ? 'Actualizar producto' : 'Guardar en catálogo'}
            </button>
            <button type="button" disabled={isSaving} onClick={() => saveProduct(true)} className="rounded-lg border border-green-200 px-3 py-2 text-xs font-semibold text-[#176b49] disabled:opacity-50">
              Guardar y registrar ahora
            </button>
          </div>
        </div>
      )}

      {error && <p role="alert" className="rounded-xl bg-rose-50 px-3 py-2.5 text-xs text-rose-700">{error}</p>}

      <div className="space-y-2 border-t border-stone-100 pt-3">
        <h3 className="text-sm font-semibold text-stone-800">Mis Empaquetados</h3>
        {ownProducts.map((food) => (
          <article key={food.id} className="flex items-center gap-2 rounded-xl border border-stone-100 p-3">
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-semibold text-stone-800">{food.name}</p>
              <p className="mt-1 text-[11px] text-stone-500">
                {food.brand || 'Sin marca'} · {format.format(food.calories_kcal)} kcal / 100 g/ml
              </p>
            </div>
            <button type="button" aria-label={`Editar ${food.name}`} onClick={() => setDraft(draftFromFood(food))} className="grid size-8 place-items-center rounded-lg text-stone-400 hover:bg-stone-100"><Pencil size={14} /></button>
            <button type="button" aria-label={`Eliminar ${food.name}`} onClick={() => removeProduct(food)} className="grid size-8 place-items-center rounded-lg text-stone-400 hover:bg-rose-50 hover:text-rose-600"><Trash2 size={14} /></button>
            <button type="button" onClick={() => onAddFood(food)} className="rounded-lg bg-green-50 px-2.5 py-1.5 text-xs font-semibold text-[#176b49]">Agregar</button>
          </article>
        ))}
        {!ownProducts.length && <p className="text-xs text-stone-500">Tus productos guardados aparecerán aquí.</p>}
      </div>
    </section>
  )
}
