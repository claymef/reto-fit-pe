import { useId } from 'react'

const civilizations = {
  ROME: {
    label: 'Roma',
    colors: ['#9e2535', '#e7b852', '#57212b'],
  },
  GREECE: {
    label: 'Grecia',
    colors: ['#244c78', '#d2a75a', '#182d49'],
  },
  EGYPT: {
    label: 'Egipto',
    colors: ['#178f8e', '#e2bd58', '#155251'],
  },
  INCA: {
    label: 'Inca',
    colors: ['#b65b35', '#ecc66b', '#365e50'],
  },
  AZTEC: {
    label: 'Azteca',
    colors: ['#277665', '#e1b552', '#243c37'],
  },
  NORSE: {
    label: 'Nórdica',
    colors: ['#5b839c', '#d2dce2', '#263d51'],
  },
}

const archetypes = {
  GLADIATOR: 'Gladiador',
  CENTURION: 'Centurión',
  SPARTAN: 'Espartano',
  ATHENA: 'Estratega de Atenea',
  PHARAOH: 'Faraón',
  ANUBIS: 'Guardián de Anubis',
  AUCA_RUNA: 'Guerrero Inca',
  CHASQUI: 'Chasqui de los Andes',
  EAGLE_WARRIOR: 'Guerrero Águila',
  JAGUAR_WARRIOR: 'Guerrero Jaguar',
  BERSERKER: 'Berserker',
  VALKYRIE: 'Valquiria',
}

function WarriorSymbol({ civilization, archetype, light, shade }) {
  if (civilization === 'ROME') {
    return (
      <g strokeLinejoin="round">
        <path d="M32 37Q50 15 68 37l4 24H28z" fill={light} stroke={shade} strokeWidth="2" />
        <path d="M31 38h38M28 61h44l-5 8H33z" fill={shade} stroke={light} strokeWidth="2" />
        <path d="M37 34Q50 25 63 34" fill="none" stroke="#fff1bc" strokeWidth="2" />
        <path d="M49 19Q43 10 46 7q6 0 7 11 2-10 8-10 2 7-5 13" fill={archetype === 'CENTURION' ? light : '#e5c071'} stroke={shade} strokeWidth="1.5" />
        <path d="m43 44 7 5 7-5m-7 5v13m-11-3 4 9m18-9-4 9" fill="none" stroke="#f8e3ae" strokeWidth="2" />
        <circle cx="34" cy="48" r="2" fill="#f7d67d" />
        <circle cx="66" cy="48" r="2" fill="#f7d67d" />
      </g>
    )
  }
  if (civilization === 'GREECE') {
    return (
      <g strokeLinejoin="round">
        <path d="M27 37Q50 13 73 37l-4 26H31z" fill={light} stroke={shade} strokeWidth="2" />
        <path d="M24 37Q50 17 76 37M29 36Q50 27 71 36" fill="none" stroke={archetype === 'ATHENA' ? '#d9c17b' : '#9d3542'} strokeWidth="5" />
        <path d="M33 46h13l4 8 4-8h13l-2 17H35z" fill={shade} stroke="#e8ca86" strokeWidth="2" />
        <path d="M50 54v19m-6-10h12" fill="none" stroke="#f2d89e" strokeWidth="2.5" />
        {archetype === 'ATHENA' ? (
          <g fill="none" stroke="#c7a354" strokeWidth="2">
            <path d="M30 45Q18 32 23 25m3 10-7-2m10 8-7 1m39 3Q82 32 77 25m-3 10 7-2m-10 8 7 1" />
          </g>
        ) : <path d="M50 26Q40 14 43 9q7 1 7 13 2-12 9-13 3 8-6 17" fill="#a83442" stroke="#e8c978" strokeWidth="1.5" />}
      </g>
    )
  }
  if (civilization === 'EGYPT') {
    return archetype === 'ANUBIS' ? (
      <g strokeLinejoin="round">
        <path d="m37 39-12-25 21 13 4 7m13 5 12-25-21 13-4 7" fill={shade} stroke={light} strokeWidth="2.5" />
        <path d="M34 38Q50 26 66 38l-4 25-12 9-12-9z" fill={light} stroke={shade} strokeWidth="2" />
        <path d="m39 48 7 2m8 0 7-2m-11 5v10l-7 7h14l-7-7" fill="none" stroke="#f6e1a1" strokeWidth="2.5" />
        <circle cx="42" cy="48" r="2" fill="#f6e1a1" />
        <circle cx="58" cy="48" r="2" fill="#f6e1a1" />
      </g>
    ) : (
      <g strokeLinejoin="round">
        <path d="M31 33Q50 17 69 33l-4 11H35z" fill={light} stroke={shade} strokeWidth="2" />
        <path d="M32 37 22 49l10 17 9-8m27-21 10 12-10 17-9-8" fill={shade} stroke="#f3d37a" strokeWidth="2" />
        <path d="M37 41h26l-3 23-10 8-10-8z" fill={light} stroke={shade} strokeWidth="2" />
        <path d="m38 46 7 4m17-4-7 4m-5-1v9l-5 4h10l-5-4m-7 9 7 5 7-5" fill="none" stroke="#f9edc9" strokeWidth="2.5" />
        <path d="M48 30q2-9 7-8l-1 10" fill={light} stroke="#e8bd52" strokeWidth="2" />
        <circle cx="42" cy="50" r="2" fill={shade} />
        <circle cx="58" cy="50" r="2" fill={shade} />
      </g>
    )
  }
  if (civilization === 'INCA') {
    return archetype === 'CHASQUI' ? (
      <g strokeLinejoin="round">
        <path d="M50 23 58 34h12v12l10 8-10 8v12H58l-8 10-8-10H30V62l-10-8 10-8V34h12z" fill={light} stroke={shade} strokeWidth="3" />
        <path d="M50 35v27M37 48h26M42 40l16 16m0-16L42 56" stroke="#fff0b7" strokeWidth="2" />
        <circle cx="50" cy="54" r="7" fill={shade} stroke="#f0c868" strokeWidth="2" />
        <circle cx="50" cy="54" r="2" fill="#fff1bf" />
      </g>
    ) : (
      <g strokeLinejoin="round">
        <path d="M50 14v14m-17-7 9 12m-18 2 15 4m-13 12 14-1m27-29-9 12m18 2-15 4m13 12-14-1" stroke="#f4cf70" strokeWidth="3" />
        <path d="M31 38Q50 27 69 38l-4 13H35z" fill={light} stroke={shade} strokeWidth="2" />
        <path d="M36 42h28l-3 13-11 8-11-8z" fill={shade} stroke="#f2d080" strokeWidth="2" />
        <path d="M36 36q14-13 28 0" fill="none" stroke="#e4b458" strokeWidth="5" />
        <path d="M50 42v14m-7-7h14" stroke="#fff0bf" strokeWidth="2.5" />
        <path d="M39 59q11 9 22 0" fill="none" stroke="#f2d080" strokeWidth="2" />
      </g>
    )
  }
  if (civilization === 'AZTEC') {
    return archetype === 'JAGUAR_WARRIOR' ? (
      <g strokeLinejoin="round">
        <path d="m36 36-10-15 18 7m20 8 10-15-18 7" fill={light} stroke="#e6c05d" strokeWidth="2.5" />
        <path d="M31 39Q50 26 69 39l-4 23-15 12-15-12z" fill={shade} stroke="#d8ae4a" strokeWidth="2" />
        <path d="m37 46 9 2m8 0 9-2m-20 11 7 5 7-5" fill="none" stroke="#f2cf72" strokeWidth="2.5" />
        <path d="M50 40v9m-7 9-5 4m24-4 5 4" stroke="#f2cf72" strokeWidth="2" />
        <g fill="#e1bd65">
          <circle cx="37" cy="42" r="1.5" /><circle cx="63" cy="42" r="1.5" />
          <circle cx="34" cy="53" r="1.5" /><circle cx="66" cy="53" r="1.5" />
          <circle cx="42" cy="66" r="1.5" /><circle cx="58" cy="66" r="1.5" />
        </g>
      </g>
    ) : (
      <g strokeLinejoin="round">
        <path d="M50 32 44 11l12 18 4-24 5 27 15-17-10 24" fill={light} stroke="#f1ca68" strokeWidth="2" />
        <path d="M50 26q-8-10-15-7 5 11 15 15m0-8q8-10 15-7-5 11-15 15" fill="#c94c37" stroke="#e9c565" strokeWidth="2" />
        <path d="M31 39Q50 28 69 39l-4 24-15 10-15-10z" fill={shade} stroke="#e0b955" strokeWidth="2" />
        <path d="m37 48 9 2m8 0 9-2m-20 12 7-4 7 4m-7-12v8" fill="none" stroke="#f3d27a" strokeWidth="2.5" />
      </g>
    )
  }
  return archetype === 'VALKYRIE' ? (
    <g strokeLinejoin="round">
      <path d="M39 42Q19 37 17 20q16 4 28 16m16 6Q81 37 83 20 67 24 55 36" fill={light} stroke="#dbeaf2" strokeWidth="2" />
      <path d="M50 13q-2 12 0 21m-5-16-5 12m15-12 5 12" stroke={shade} strokeWidth="2" />
      <path d="M33 39Q50 29 67 39l-4 23-13 12-13-12z" fill={light} stroke={shade} strokeWidth="2" />
      <path d="M38 40Q50 32 62 40m-23 9 7 2m8 0 7-2m-11 3v12m-7 3 7 5 7-5" fill="none" stroke="#f1f5f7" strokeWidth="2.5" />
      <path d="M34 46 24 40m42 6 10-6" stroke="#c8dce8" strokeWidth="2" />
    </g>
  ) : (
    <g strokeLinejoin="round">
      <path d="m34 44-16-18 5 25 12 5m31-12 16-18-5 25-12 5" fill={light} stroke="#d6e5ed" strokeWidth="3" />
      <path d="M27 33 17 17m7 23L13 28m53 5 10-16m-7 23 11-12" stroke="#e3c272" strokeWidth="3" />
      <path d="M33 39Q50 26 67 39l-4 24-13 12-13-12z" fill={light} stroke={shade} strokeWidth="2" />
      <path d="M37 42h26M40 49l7 2m6 0 7-2m-10 4v11m-7 3 7 5 7-5" fill="none" stroke="#f6f7ed" strokeWidth="2.5" />
      <path d="M42 33q8-10 16 0" fill="none" stroke="#e3c272" strokeWidth="4" />
    </g>
  )
}

function frameForLevel(level) {
  if (level >= 20) return { color: '#b8c2d0', label: 'Obsidiana' }
  if (level >= 10) return { color: '#e6b94e', label: 'Oro' }
  if (level >= 5) return { color: '#c4d2de', label: 'Plata' }
  return { color: '#c88a5c', label: 'Bronce' }
}

export function WarriorEmblem({
  civilization = 'ROME',
  archetype = 'GLADIATOR',
  level = 1,
  size = 72,
}) {
  const civilizationInfo = civilizations[civilization] || civilizations.ROME
  const [main, highlight, shade] = civilizationInfo.colors
  const ids = `warrior-${useId().replaceAll(':', '')}`
  const frame = frameForLevel(level)
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 100 100"
      role="img"
      aria-label={`Emblema ${civilizationInfo.label} ${archetypes[archetype] || ''}, marco ${frame.label}`}
      className="shrink-0 arena-warrior-emblem-svg"
    >
      <defs>
        <linearGradient id={`${ids}-metal`} x1="0" x2="1" y1="0" y2="1">
          <stop offset="0" stopColor={highlight} />
          <stop offset=".5" stopColor={main} />
          <stop offset="1" stopColor={shade} />
        </linearGradient>
        <linearGradient id={`${ids}-rim`} x1="0" x2="0.9" y1="0" y2="1">
          <stop offset="0" stopColor="#fff4cc" stopOpacity=".9" />
          <stop offset=".45" stopColor={frame.color} />
          <stop offset="1" stopColor={shade} />
        </linearGradient>
      </defs>
      <path
        d="M50 4 89 19v27c0 25-15 41-39 50C26 87 11 71 11 46V19L50 4Z"
        fill={`url(#${ids}-rim)`}
        stroke={frame.color}
        strokeWidth="3"
      />
      <path
        d="M50 11 82 23v23c0 20-12 34-32 43-20-9-32-23-32-43V23l32-12Z"
        fill={`url(#${ids}-metal)`}
        stroke="#fff1c7"
        strokeOpacity=".62"
        strokeWidth="1.5"
      />
      <path d="M50 16 76 26v20c0 17-10 29-26 37-16-8-26-20-26-37V26l26-10Z" fill="none" stroke="#101720" strokeOpacity=".4" />
      <path d="M50 18v62" stroke="#fff1c7" strokeOpacity=".18" />
      <WarriorSymbol
        civilization={civilizationInfo === civilizations.ROME ? 'ROME' : civilization}
        archetype={archetype}
        light={main}
        shade={shade}
      />
      <path d="m50 82 3 4-3 4-3-4z" fill={frame.color} stroke="#fff4d0" strokeWidth="1" />
      <circle cx="24" cy="26" r="2" fill={frame.color} />
      <circle cx="76" cy="26" r="2" fill={frame.color} />
    </svg>
  )
}
