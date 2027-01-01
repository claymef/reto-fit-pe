import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { BossEmblem } from './BossEmblem'

describe('BossEmblem', () => {
  it.each([
    'COLOSSUS',
    'MINOTAUR',
    'SPHINX',
    'AMARU',
    'CIPACTLI',
    'FENRIR',
    'SUPAY',
    'HUITZILOPOCHTLI',
    'ARES',
    'RA_SUPREME',
  ])('renders the %s boss illustration', (archetype) => {
    render(<BossEmblem archetype={archetype} name={`Boss ${archetype}`} />)

    expect(screen.getByRole('img', { name: `Boss ${archetype}` })).toBeInTheDocument()
  })

  it('distinguishes god-tier bosses with a visual aura class', () => {
    render(<BossEmblem archetype="ARES" tier="GOD" />)

    expect(screen.getByRole('img', { name: 'ARES' })).toHaveClass('arena-boss-emblem--god')
  })
})
