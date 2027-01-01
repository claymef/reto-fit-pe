import { useId, useState } from 'react'
import { CalendarCheck, Crown, Flame, Medal, Shield, Star, Swords, Target } from 'lucide-react'

const tierNames = {
  BRONZE: 'Bronce',
  SILVER: 'Plata',
  GOLD: 'Oro',
  MYTHIC: 'Mítico',
}
const icons = {
  swords: Swords,
  'crossed-swords': Swords,
  laurel: Crown,
  beast: Shield,
  crown: Crown,
  flame: Flame,
  target: Target,
  'calendar-check': CalendarCheck,
  star: Star,
  medal: Medal,
}

function MedalToken({ medal, locked = false, compact = false }) {
  const Icon = icons[medal.icon] || Medal
  const tier = medal.tier || 'BRONZE'
  const gradientId = `arena-medal-${useId().replaceAll(':', '')}`
  return (
    <span
      className={`arena-medal-token arena-medal-token--${tier.toLowerCase()} ${locked ? 'is-locked' : ''} ${compact ? 'is-compact' : ''}`}
      role="img"
      aria-label={`${medal.title}, ${tierNames[tier] || tier}${locked ? ', bloqueada' : ''}`}
      title={`${medal.title} · ${tierNames[tier] || tier}`}
    >
      <svg className="arena-medal-token-art" viewBox="0 0 48 52" aria-hidden="true">
        <defs>
          <linearGradient id={gradientId} x1="0" x2="1" y1="0" y2="1">
            <stop offset="0" className="arena-medal-gradient-light" />
            <stop offset="0.52" className="arena-medal-gradient-main" />
            <stop offset="1" className="arena-medal-gradient-shadow" />
          </linearGradient>
        </defs>
        <path d="m13 29-8 18 13-4 6 8 5-18m6-4 8 18-13-4-6 8-5-18" fill={`url(#${gradientId})`} />
        <circle cx="24" cy="21" r="17" fill={`url(#${gradientId})`} stroke="currentColor" strokeWidth="2" />
        <circle cx="24" cy="21" r="12.5" fill="none" stroke="currentColor" strokeOpacity=".55" />
      </svg>
      <Icon className="arena-medal-token-icon" size={compact ? 12 : 17} aria-hidden="true" />
    </span>
  )
}

export function MedalBadges({ medals = [] }) {
  if (!medals.length) return null
  return (
    <div className="arena-medal-badges" role="group" aria-label="Medallas destacadas">
      {medals.slice(0, 3).map((medal) => (
        <MedalToken key={medal.code} medal={medal} compact />
      ))}
    </div>
  )
}

export function MedalShowcase({ medals = [], catalog = [], summary }) {
  const [isOpen, setIsOpen] = useState(false)
  const unlockedCodes = new Set(medals.map((medal) => medal.code))

  return (
    <section className="arena-medal-showcase" aria-label="Medallas de honor">
      <div className="arena-medal-showcase-preview">
        <div>
          <p className="arena-kicker">Honores de batalla</p>
          <p className="arena-medal-count">
            {summary?.unlocked ?? medals.length} / {summary?.total ?? catalog.length} desbloqueadas
          </p>
        </div>
        <div className="arena-medal-badges">
          {medals.slice(0, 3).map((medal) => (
            <MedalToken key={medal.code} medal={medal} compact />
          ))}
          {medals.length === 0 && <span className="arena-medal-empty">Aún sin medallas</span>}
        </div>
      </div>
      <button
        type="button"
        className="arena-medal-toggle"
        aria-expanded={isOpen}
        onClick={() => setIsOpen((open) => !open)}
      >
        {isOpen ? 'Ocultar vitrina de medallas' : 'Ver vitrina de medallas'}
      </button>
      {isOpen && (
        <div className="arena-medal-catalog">
          {catalog.map((medal) => {
            const unlocked = unlockedCodes.has(medal.code)
            return (
              <article
                className={`arena-medal-catalog-item ${unlocked ? 'is-unlocked' : 'is-locked'}`}
                key={medal.code}
              >
                <MedalToken medal={medal} locked={!unlocked} />
                <div>
                  <h3>{medal.title}</h3>
                  <p>{unlocked ? medal.description : medal.requirement}</p>
                  <span>{tierNames[medal.tier] || medal.tier}</span>
                </div>
                {unlocked && <span className="arena-medal-earned">Obtenida</span>}
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}
