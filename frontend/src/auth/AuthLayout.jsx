import { HeartPulse } from 'lucide-react'

export function AuthLayout({ children, eyebrow, title, description, footer }) {
  return (
    <main className="mx-auto flex min-h-screen max-w-6xl items-center px-4 py-8 sm:px-8">
      <section className="auth-card mx-auto grid w-full overflow-hidden rounded-[2rem] bg-white md:grid-cols-[0.9fr_1.1fr]">
        <aside className="auth-hero relative hidden min-h-[620px] flex-col justify-between overflow-hidden p-10 md:flex">
          <div className="absolute -right-20 -top-20 h-72 w-72 rounded-full border-[38px] border-white/5" />
          <div className="absolute -bottom-28 -left-20 h-80 w-80 rounded-full border-[46px] border-lime-200/10" />
          <a href="/ingresar" className="relative flex items-center gap-3 text-lg font-bold tracking-tight">
            <span className="grid size-10 place-items-center rounded-2xl bg-energy text-energy-contrast"><HeartPulse size={22} /></span>
            RetoFit <span className="text-lime-200">PE</span>
          </a>
          <div className="relative max-w-sm">
            <p className="mb-4 text-xs font-bold uppercase tracking-[0.2em] text-lime-200">{eyebrow}</p>
            <h1 className="text-4xl font-semibold leading-tight tracking-tight">{title}</h1>
            <p className="mt-5 text-base leading-7 text-white/75">{description}</p>
          </div>
          <p className="relative text-xs text-white/55">Hábitos sostenibles, progreso real.</p>
        </aside>
        <div className="px-6 py-10 sm:px-12 md:px-14 md:py-14">
          <a href="/ingresar" className="mb-10 inline-flex items-center gap-2 font-bold text-accent md:hidden">
            <HeartPulse size={21} /> RetoFit PE
          </a>
          <div className="mx-auto max-w-md">
            {children}
            {footer && <div className="mt-7 border-t border-stone-100 pt-5 text-center text-sm text-stone-500">{footer}</div>}
          </div>
        </div>
      </section>
    </main>
  )
}
