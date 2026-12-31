import { Flame, HeartPulse, Wheat } from 'lucide-react'

const numberFormat = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 0 })

function GoalCard({ icon: Icon, label, value, unit, tone }) {
  return (
    <div className="rounded-2xl border border-stone-100 bg-stone-50 p-4">
      <span className={`mb-3 grid size-9 place-items-center rounded-xl ${tone}`}><Icon size={18} /></span>
      <p className="text-xs font-medium text-stone-500">{label}</p>
      <p className="mt-1 text-xl font-semibold text-stone-900">{numberFormat.format(value)} <span className="text-xs font-medium text-stone-500">{unit}</span></p>
    </div>
  )
}

export function ProfileGoals({ profile }) {
  if (!profile?.is_complete) {
    return (
      <div className="rounded-2xl border border-dashed border-stone-300 bg-stone-50 p-5">
        <p className="font-semibold text-stone-800">Completa tu perfil para calcular tus metas</p>
        <p className="mt-1 text-sm leading-6 text-stone-500">Tus objetivos de energía y macronutrientes aparecerán aquí.</p>
      </div>
    )
  }

  return (
    <section aria-label="Metas calculadas">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <GoalCard icon={Flame} label="Meta diaria" value={profile.daily_calorie_goal_kcal} unit="kcal" tone="bg-orange-100 text-orange-700" />
        <GoalCard icon={HeartPulse} label="Proteína" value={profile.protein_goal_g} unit="g" tone="bg-rose-100 text-rose-700" />
        <GoalCard icon={Wheat} label="Carbohidratos" value={profile.carbohydrate_goal_g} unit="g" tone="bg-amber-100 text-amber-700" />
        <GoalCard icon={Flame} label="Grasas" value={profile.fat_goal_g} unit="g" tone="bg-lime-100 text-lime-800" />
      </div>
      <p className="mt-3 text-xs leading-5 text-stone-500">
        TMB {numberFormat.format(profile.bmr_kcal)} kcal · GET base {numberFormat.format(profile.base_tdee_kcal)} kcal.
        La meta considera el déficit acordado y el piso diario de seguridad.
      </p>
    </section>
  )
}
