import { useId } from 'react'

const bossSymbols = {
  COLOSSUS: (
    <>
      <path d="M25 35 50 21l25 14v23c0 18-11 30-25 40C36 88 25 76 25 58Z" />
      <path d="m35 45 15-9 15 9v14L50 71 35 59Z" />
      <path d="M42 52h5m6 0h5M45 62h10" className="arena-boss-emblem-detail" />
    </>
  ),
  MINOTAUR: (
    <>
      <path d="m35 43-15-19 2 32 15 7m28-20 15-19-2 32-15 7" />
      <path d="m34 43 16-12 16 12v23L50 82 34 66Z" />
      <path d="M42 53h4m8 0h4M45 67l5 3 5-3" className="arena-boss-emblem-detail" />
    </>
  ),
  SPHINX: (
    <>
      <path d="M32 39 50 24l18 15v20L50 81 32 59Z" />
      <path d="m32 42-9 12 9 2m36-14 9 12-9 2M42 52h5m6 0h5M45 66h10" className="arena-boss-emblem-detail" />
      <path d="M40 31v36m10-43v54m10-47v36" className="arena-boss-emblem-detail" />
    </>
  ),
  AMARU: (
    <>
      <path d="M28 66c4-17 13-27 28-29l12-15 5 19 11 8-17 3c-3 15-14 25-32 31l-9-5 13-9Z" />
      <path d="m34 43-12-9 17 2m22 12 12 10m-29 14 9 9" className="arena-boss-emblem-detail" />
      <circle cx="65" cy="43" r="2" className="arena-boss-emblem-eye" />
    </>
  ),
  CIPACTLI: (
    <>
      <path d="M22 39 50 25l28 14-7 14 7 11-28 15-28-15 7-11Z" />
      <path d="m30 47 20-10 20 10-20 9Zm0 10 20 12 20-12" className="arena-boss-emblem-detail" />
      <path d="m39 60 4 5m5-3 3 5m5-5 4 3m4-5 3 2" className="arena-boss-emblem-teeth" />
    </>
  ),
  FENRIR: (
    <>
      <path d="m29 43-9-18 25 12 7-9 7 9 21-12-8 22-4 24-19 17-19-17Z" />
      <path d="m39 52 7 2m8 0 7-2m-11 7 5 4-5 3m-9 9 9-4 9 4" className="arena-boss-emblem-detail" />
      <path d="m28 69-8 8m52-8 8 8" className="arena-boss-emblem-detail" />
    </>
  ),
  SUPAY: (
    <>
      <path d="M50 18c4 15 20 20 18 39-1 16-10 27-18 38-9-10-19-20-19-36 0-13 9-21 12-35 5 9 7 13 7 19 8-8 7-17 0-25Z" />
      <path d="M50 52c7 9 7 16 0 25-7-8-7-16 0-25Z" className="arena-boss-emblem-detail" />
      <path d="M36 67 27 72m37-5 9 5" className="arena-boss-emblem-detail" />
    </>
  ),
  HUITZILOPOCHTLI: (
    <>
      <path d="M50 26c11 9 19 21 17 34-2 14-10 24-17 34-8-10-16-20-17-34-1-13 6-25 17-34Z" />
      <path d="m50 37 2 14 13 7-13 3-2 16-3-16-13-3 13-7Z" className="arena-boss-emblem-detail" />
      <path d="M38 31 25 23l8 17m29-9 13-8-8 17" className="arena-boss-emblem-detail" />
    </>
  ),
  ARES: (
    <>
      <path d="M28 39 50 24l22 15v20c0 16-10 26-22 35-12-9-22-19-22-35Z" />
      <path d="M50 24V12l-8 13m8-13 8 13M37 48h9m8 0h9M43 69l7 4 7-4" className="arena-boss-emblem-detail" />
    </>
  ),
  RA_SUPREME: (
    <>
      <circle cx="50" cy="51" r="27" />
      <circle cx="50" cy="51" r="17" className="arena-boss-emblem-detail" />
      <path d="M50 12v10m0 58v10M11 51h10m58 0h10M22 23l7 7m42 42 7 7m0-56-7 7m-42 42-7 7" className="arena-boss-emblem-detail" />
      <path d="M39 54c5-7 17-7 22 0-5 6-17 6-22 0Z" className="arena-boss-emblem-eye" />
      <circle cx="50" cy="54" r="3" className="arena-boss-emblem-detail" />
    </>
  ),
}

export function BossEmblem({ archetype, name, tier = 'BEAST', size = 96 }) {
  const gradientId = useId().replace(/:/g, '')
  return (
    <svg
      className={`arena-boss-emblem arena-boss-emblem--${tier.toLowerCase()}`}
      viewBox="0 0 100 100"
      width={size}
      height={size}
      role="img"
      aria-label={name || archetype}
    >
      <defs>
        <linearGradient id={`${gradientId}-metal`} x1="0" x2="1" y1="0" y2="1">
          <stop offset="0" stopColor="var(--arena-boss-highlight)" />
          <stop offset=".52" stopColor="var(--arena-boss-metal)" />
          <stop offset="1" stopColor="var(--arena-boss-shadow)" />
        </linearGradient>
        <radialGradient id={`${gradientId}-core`}>
          <stop offset="0" stopColor="var(--surface)" />
          <stop offset="1" stopColor="var(--surface-inset)" />
        </radialGradient>
      </defs>
      <circle className="arena-boss-emblem-backdrop" cx="50" cy="50" r="47" fill={`url(#${gradientId}-core)`} />
      <circle className="arena-boss-emblem-ring" cx="50" cy="50" r="43" />
      <g className="arena-boss-emblem-symbol" fill={`url(#${gradientId}-metal)`} stroke="var(--arena-boss-outline)" strokeWidth="2.5" strokeLinejoin="round">
        {bossSymbols[archetype] || bossSymbols.COLOSSUS}
      </g>
      <path className="arena-boss-emblem-highlight" d="M20 33a34 34 0 0 1 57-10" />
    </svg>
  )
}

