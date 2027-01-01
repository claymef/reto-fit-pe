import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Activity, LogOut, Save, UserRound } from 'lucide-react'
import { useAuth } from '../../auth/useAuth'
import { PushSettings } from '../arena/PushSettings'
import { ProfileGoals } from './ProfileGoals'

const activityLevels = [
  ['sedentario', 'Sedentario'],
  ['ligero', 'Ligero'],
  ['moderado', 'Moderado'],
  ['intenso', 'Intenso'],
]

const fields = [
  { name: 'full_name', label: 'Nombre completo', type: 'text', required: true, span: true },
  { name: 'sex', label: 'Sexo para el cálculo', type: 'select', required: true, options: [['hombre', 'Hombre'], ['mujer', 'Mujer']] },
  { name: 'age', label: 'Edad', type: 'number', suffix: 'años', min: 18, max: 120, required: true },
  { name: 'height_cm', label: 'Talla', type: 'number', suffix: 'cm', min: 100, max: 250, step: 0.1, required: true },
  { name: 'current_weight_kg', label: 'Peso actual', type: 'number', suffix: 'kg', min: 25, max: 500, step: 0.1, required: true },
  { name: 'goal_weight_kg', label: 'Peso meta', type: 'number', suffix: 'kg', min: 25, max: 500, step: 0.1, required: true },
  { name: 'profession', label: 'Profesión u ocupación', type: 'text', required: true },
  { name: 'work_activity_level', label: 'Actividad en tu jornada', type: 'select', required: true, options: activityLevels },
  { name: 'gym_days_per_week', label: 'Días de gimnasio por semana', type: 'number', min: 0, max: 7, required: true },
]

function initialValues(profile) {
  return {
    full_name: profile?.full_name || '',
    sex: profile?.sex || '',
    age: profile?.age ?? '',
    height_cm: profile?.height_cm ?? '',
    current_weight_kg: profile?.current_weight_kg ?? '',
    goal_weight_kg: profile?.goal_weight_kg ?? '',
    profession: profile?.profession || '',
    work_activity_level: profile?.work_activity_level || '',
    gym_days_per_week: profile?.gym_days_per_week ?? '',
    allergies_restrictions: profile?.allergies_restrictions || '',
    routine_notes: profile?.routine_notes || '',
    exercise_calorie_mode: profile?.exercise_calorie_mode || 'FIXED',
  }
}

function ProfileField({ field, value, onChange }) {
  const inputClass = 'mt-2 w-full rounded-xl border border-stone-200 bg-white px-3.5 py-3 text-sm text-stone-800 outline-none transition focus-accent'
  return (
    <label className={`block text-sm font-medium text-stone-700 ${field.span ? 'sm:col-span-2' : ''}`}>
      {field.label}
      {field.type === 'select' ? (
        <select className={inputClass} required={field.required} value={value} onChange={(event) => onChange(field.name, event.target.value)}>
          <option value="" disabled>Selecciona una opción</option>
          {field.options.map(([optionValue, label]) => <option key={optionValue} value={optionValue}>{label}</option>)}
        </select>
      ) : (
        <span className="relative block">
          <input
            className={`${inputClass} ${field.suffix ? 'pr-14' : ''}`}
            type={field.type}
            required={field.required}
            min={field.min}
            max={field.max}
            step={field.step}
            maxLength={field.name === 'full_name' ? 200 : undefined}
            value={value}
            onChange={(event) => onChange(field.name, event.target.value)}
          />
          {field.suffix && <span className="pointer-events-none absolute right-3.5 top-1/2 -translate-y-1/2 text-xs font-normal text-stone-400">{field.suffix}</span>}
        </span>
      )}
    </label>
  )
}

export function ProfileForm({ profile }) {
  const { updateProfile, logout } = useAuth()
  const navigate = useNavigate()
  const [values, setValues] = useState(() => initialValues(profile))
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [isSaving, setIsSaving] = useState(false)
  const [isLoggingOut, setIsLoggingOut] = useState(false)
  const [showPushSettings, setShowPushSettings] = useState(false)

  function updateValue(name, value) {
    setValues((current) => ({ ...current, [name]: value }))
    setSuccess('')
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setSuccess('')
    setIsSaving(true)
    const numericFields = ['age', 'height_cm', 'current_weight_kg', 'goal_weight_kg', 'gym_days_per_week']
    const payload = { ...values }
    numericFields.forEach((field) => { payload[field] = Number(payload[field]) })
    try {
      await updateProfile(payload)
      setSuccess('Tu perfil y tus metas se actualizaron correctamente.')
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setIsSaving(false)
    }
  }

  async function handleLogout() {
    setIsLoggingOut(true)
    try {
      await logout()
      navigate('/ingresar', { replace: true })
    } catch {
      setError('No se pudo cerrar la sesión con el servidor. Inténtalo nuevamente.')
      setIsLoggingOut(false)
    }
  }

  return (
    <main className="mx-auto min-h-screen max-w-6xl px-4 py-5 sm:px-8 sm:py-8">
      <header className="page-brand-header mb-7 flex items-center justify-between gap-4">
        <Link to="/profile" className="flex items-center gap-3">
          <span className="grid size-11 place-items-center rounded-2xl bg-energy"><Activity size={21} /></span>
          <span>
            <span className="block text-base font-bold tracking-tight text-stone-900">RetoFit PE</span>
            <span className="block text-xs text-stone-500">Tu progreso, a tu ritmo</span>
          </span>
        </Link>
        <div className="flex items-center gap-2">
          <Link to="/" className="rounded-xl border border-stone-200 bg-white px-3.5 py-2.5 text-sm font-medium text-stone-600 transition hover:border-stone-300 hover:text-stone-900">Panel diario</Link>
          <button
            type="button"
            onClick={handleLogout}
            disabled={isLoggingOut}
            className="inline-flex items-center gap-2 rounded-xl border border-stone-200 bg-white px-3.5 py-2.5 text-sm font-medium text-stone-600 transition hover:border-stone-300 hover:text-stone-900 disabled:opacity-60"
          >
            <LogOut size={16} /><span className="hidden sm:inline">{isLoggingOut ? 'Saliendo…' : 'Cerrar sesión'}</span>
          </button>
        </div>
      </header>

      <section className="mb-6 overflow-hidden rounded-[1.75rem] bg-hero-surface p-6 text-white sm:p-8">
        <p className="text-xs font-bold uppercase tracking-[0.17em] text-lime-200">Tu punto de partida</p>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight sm:text-3xl">Hola, {profile?.full_name || 'bienvenido'} <span aria-hidden="true">🌿</span></h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-white/75">Cuéntanos un poco sobre ti. Usaremos esta información para personalizar tus metas y recomendaciones.</p>
      </section>

      <div className="grid gap-6 lg:grid-cols-[1.3fr_0.7fr]">
        <section className="rounded-[1.75rem] border border-stone-100 bg-white p-5 shadow-sm sm:p-7">
          <div className="mb-6 flex items-start gap-3">
            <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-green-50 text-accent"><UserRound size={19} /></span>
            <div>
              <h2 className="font-semibold text-stone-900">Tu perfil</h2>
              <p className="mt-1 text-xs leading-5 text-stone-500">Tus datos personales se mantienen privados en tu cuenta.</p>
            </div>
          </div>
          <form onSubmit={handleSubmit}>
            <div className="mb-5 rounded-2xl border border-stone-100 bg-stone-50 p-4">
              <label className="block text-sm font-medium text-stone-700" htmlFor="exercise-calorie-mode">
                Calorías de ejercicio en meta diaria
              </label>
              <select
                id="exercise-calorie-mode"
                className="mt-2 w-full rounded-xl border border-stone-200 bg-white px-3.5 py-3 text-sm text-stone-800 outline-none transition focus-accent"
                value={values.exercise_calorie_mode}
                onChange={(event) => updateValue('exercise_calorie_mode', event.target.value)}
              >
                <option value="FIXED">Meta fija — 0% (Recomendado para déficit y recomposición)</option>
                <option value="HALF">Conservador — 50%</option>
                <option value="FULL">Dinámico — 100%</option>
              </select>
              <p className="mt-2 text-xs leading-5 text-stone-500">
                Fija mantiene tu presupuesto de comida sin sumar el ejercicio. 50% o 100% elevan temporalmente la meta efectiva.
              </p>
            </div>
            <div className="grid gap-x-4 gap-y-4 sm:grid-cols-2">
              {fields.map((field) => <ProfileField key={field.name} field={field} value={values[field.name]} onChange={updateValue} />)}
            </div>
            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              <label className="block text-sm font-medium text-stone-700">
                Alergias o restricciones
                <textarea className="mt-2 min-h-24 w-full resize-y rounded-xl border border-stone-200 bg-white px-3.5 py-3 text-sm outline-none transition focus-accent" maxLength={2000} value={values.allergies_restrictions} onChange={(event) => updateValue('allergies_restrictions', event.target.value)} placeholder="Por ejemplo: maní, lactosa o ninguna" />
              </label>
              <label className="block text-sm font-medium text-stone-700">
                Cuéntanos sobre tu rutina
                <textarea className="mt-2 min-h-24 w-full resize-y rounded-xl border border-stone-200 bg-white px-3.5 py-3 text-sm outline-none transition focus-accent" maxLength={4000} value={values.routine_notes} onChange={(event) => updateValue('routine_notes', event.target.value)} placeholder="Horarios, actividades y detalles que debamos considerar" />
              </label>
            </div>
            {error && <p role="alert" className="mt-5 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</p>}
            {success && <p role="status" className="mt-5 rounded-xl bg-green-50 px-4 py-3 text-sm text-green-800">{success}</p>}
            <button disabled={isSaving} className="mt-6 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-energy px-5 py-3.5 text-sm font-semibold transition hover-energy disabled:cursor-wait disabled:opacity-65 sm:w-auto">
              <Save size={17} /> {isSaving ? 'Guardando…' : 'Guardar perfil'}
            </button>
          </form>
        </section>

        <aside className="space-y-5">
          <section className="rounded-[1.75rem] border border-stone-100 bg-white p-5 shadow-sm sm:p-6">
            <h2 className="font-semibold text-stone-900">Metas para ti</h2>
            <p className="mb-5 mt-1 text-xs leading-5 text-stone-500">Se calculan automáticamente cuando guardas tu perfil.</p>
            <ProfileGoals profile={profile} />
          </section>
          <section className="profile-note rounded-2xl p-5">
            <p className="text-sm font-semibold text-stone-800">Un proceso sostenible</p>
            <p className="mt-2 text-xs leading-5 text-stone-600">Las metas son una guía general. Escucha a tu cuerpo y consulta con un profesional de salud para recibir orientación personalizada.</p>
          </section>
          <section className="profile-device-notifications">
            <div>
              <h2>Notificaciones del dispositivo</h2>
              <p>Administra alertas Push, preferencias y notificaciones de prueba.</p>
            </div>
            <button
              type="button"
              className="profile-device-notifications-toggle"
              aria-expanded={showPushSettings}
              onClick={() => setShowPushSettings((visible) => !visible)}
            >
              {showPushSettings ? 'Ocultar configuración' : 'Configurar notificaciones'}
            </button>
            {showPushSettings && <PushSettings />}
          </section>
        </aside>
      </div>
    </main>
  )
}
