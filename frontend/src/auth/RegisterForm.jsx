import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, Mail, UserRound } from 'lucide-react'
import { AuthLayout } from './AuthLayout'
import { useAuth } from './useAuth'

export function RegisterForm() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [values, setValues] = useState({ full_name: '', email: '', password: '' })
  const [error, setError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setIsSubmitting(true)
    try {
      await register(values)
      navigate('/profile', { replace: true })
    } catch (requestError) {
      setError(requestError.message)
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <AuthLayout
      eyebrow="Un paso a la vez"
      title="Empieza con un plan que sí encaje contigo."
      description="Crea tu cuenta para guardar tus datos y hacer seguimiento de tu avance."
      footer={<>¿Ya tienes una cuenta? <Link className="ml-1 font-semibold text-[#176b49] hover:underline" to="/ingresar">Inicia sesión</Link></>}
    >
      <p className="text-xs font-bold uppercase tracking-[0.16em] text-[#258158]">Comienza hoy</p>
      <h2 className="mt-2 text-3xl font-semibold tracking-tight text-stone-900">Crea tu cuenta</h2>
      <p className="mt-2 text-sm leading-6 text-stone-500">Tus datos se mantienen privados y asociados a tu cuenta.</p>
      <form className="mt-8 space-y-5" onSubmit={handleSubmit}>
        <label className="block text-sm font-medium text-stone-700">
          Nombre completo
          <span className="relative mt-2 block">
            <UserRound className="absolute left-3.5 top-1/2 -translate-y-1/2 text-stone-400" size={18} />
            <input
              autoComplete="name"
              className="w-full rounded-xl border border-stone-200 bg-stone-50 py-3 pl-11 pr-4 outline-none transition focus:border-[#3d956a] focus:ring-4 focus:ring-green-900/5"
              type="text"
              required
              maxLength={200}
              value={values.full_name}
              onChange={(event) => setValues({ ...values, full_name: event.target.value })}
              placeholder="¿Cómo te llamas?"
            />
          </span>
        </label>
        <label className="block text-sm font-medium text-stone-700">
          Correo electrónico
          <span className="relative mt-2 block">
            <Mail className="absolute left-3.5 top-1/2 -translate-y-1/2 text-stone-400" size={18} />
            <input
              autoComplete="email"
              className="w-full rounded-xl border border-stone-200 bg-stone-50 py-3 pl-11 pr-4 outline-none transition focus:border-[#3d956a] focus:ring-4 focus:ring-green-900/5"
              type="email"
              required
              value={values.email}
              onChange={(event) => setValues({ ...values, email: event.target.value })}
              placeholder="tu@correo.com"
            />
          </span>
        </label>
        <label className="block text-sm font-medium text-stone-700">
          Contraseña
          <input
            autoComplete="new-password"
            className="mt-2 w-full rounded-xl border border-stone-200 bg-stone-50 px-4 py-3 outline-none transition focus:border-[#3d956a] focus:ring-4 focus:ring-green-900/5"
            type="password"
            minLength={8}
            required
            value={values.password}
            onChange={(event) => setValues({ ...values, password: event.target.value })}
            placeholder="Al menos 8 caracteres"
          />
        </label>
        {error && <p role="alert" className="rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</p>}
        <button className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#176b49] px-5 py-3.5 font-semibold text-white transition hover:bg-[#12583c] disabled:cursor-wait disabled:opacity-65" disabled={isSubmitting}>
          {isSubmitting ? 'Creando cuenta…' : 'Crear cuenta'} {!isSubmitting && <ArrowRight size={17} />}
        </button>
      </form>
    </AuthLayout>
  )
}
