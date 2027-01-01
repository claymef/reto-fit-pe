const civilizations = {
  ROME: 'Roma',
  GREECE: 'Grecia',
  EGYPT: 'Egipto',
}
const archetypes = {
  GLADIATOR: 'Gladiador',
  CENTURION: 'Centurión',
  SPARTAN: 'Espartano',
  ATHENA: 'Estratega de Atenea',
  PHARAOH: 'Faraón',
  ANUBIS: 'Guardián de Anubis',
}

export function WarriorEmblem({
  civilization = 'ROME',
  archetype = 'GLADIATOR',
  size = 72,
}) {
  const civilizationLabel = civilizations[civilization] || civilizations.ROME
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 100 100"
      role="img"
      aria-label={`Emblema ${civilizationLabel} ${archetypes[archetype] || ''}`.trim()}
      className="shrink-0"
    >
      <path
        d="M50 5 88 20v27c0 23-15 39-38 49C27 86 12 70 12 47V20L50 5Z"
        fill="var(--surface-soft)"
        stroke="var(--carbs)"
        strokeWidth="3"
      />
      <path
        d="M50 13 80 25v22c0 18-11 31-30 40-19-9-30-22-30-40V25l30-12Z"
        fill="none"
        stroke="var(--energy-border)"
        strokeWidth="1.5"
      />
      {civilization === 'ROME' && (
        <>
          <g fill="none" stroke="var(--training)" strokeLinecap="round" strokeLinejoin="round" strokeWidth="4">
            <path d="M30 56c0-15 8-25 20-25s20 10 20 25H30Z" />
            <path d="M25 57h50M38 31l-4-9m14 8V18m14 12 5-9M43 57v9m14-9v9" />
          </g>
          {archetype === 'CENTURION' && (
            <path d="M37 31c2-9 7-14 13-16 6 2 11 7 13 16M50 18v12" fill="none" stroke="var(--carbs)" strokeLinecap="round" strokeWidth="3" />
          )}
        </>
      )}
      {civilization === 'GREECE' && (
        <>
          <g fill="none" stroke="var(--protein)" strokeLinecap="round" strokeLinejoin="round" strokeWidth="4">
            <path d="M29 61c2-17 10-28 21-28s19 11 21 28H29Z" />
            <path d="M25 61h50M50 32V20m-8 9c0-7 3-12 8-15 5 3 8 8 8 15M36 69c5 4 9 6 14 6s9-2 14-6" />
          </g>
          {archetype === 'ATHENA' && (
            <g fill="none" stroke="var(--carbs)" strokeLinecap="round" strokeWidth="2.5">
              <path d="M28 37c5-7 10-11 16-13m-11 8-3-7m8 3 2-8m-7 18-7-2m43 1c-5-7-10-11-16-13m11 8 3-7m-8 3-2-8m7 18 7-2" />
            </g>
          )}
        </>
      )}
      {civilization === 'EGYPT' && (
        <>
          <g fill="none" stroke="var(--protein)" strokeLinecap="round" strokeLinejoin="round" strokeWidth="3.5">
            <path d="M25 50c15-17 35-17 50 0-15 17-35 17-50 0Z" />
            <circle cx="50" cy="50" r="7" />
            <path d="M31 43 23 36m46 7 8-7M38 65l-4 8m28-8 4 8" />
          </g>
          {archetype === 'ANUBIS' && (
            <path d="m38 41-7-13 15 9m16 4 7-13-15 9" fill="none" stroke="var(--carbs)" strokeLinecap="round" strokeLinejoin="round" strokeWidth="3" />
          )}
          {archetype === 'PHARAOH' && (
            <path d="M44 38c0-9 3-14 6-16 3 2 6 7 6 16m-6-16v-7" fill="none" stroke="var(--carbs)" strokeLinecap="round" strokeLinejoin="round" strokeWidth="3" />
          )}
        </>
      )}
      <circle cx="50" cy="84" r="3" fill="var(--carbs)" />
    </svg>
  )
}
