import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { WarriorEmblem } from './WarriorEmblem'

describe('WarriorEmblem', () => {
  it.each([
    ['INCA', 'AUCA_RUNA', 'Inca', 'Bronce'],
    ['AZTEC', 'EAGLE_WARRIOR', 'Azteca', 'Plata'],
    ['NORSE', 'VALKYRIE', 'Nórdica', 'Oro'],
    ['ROME', 'CENTURION', 'Roma', 'Obsidiana'],
  ])('renders the %s warrior emblem and level frame', (civilization, archetype, label, frame) => {
    render(
      <WarriorEmblem
        civilization={civilization}
        archetype={archetype}
        level={frame === 'Bronce' ? 1 : frame === 'Plata' ? 5 : frame === 'Oro' ? 10 : 20}
      />,
    )
    expect(screen.getByRole('img', {
      name: new RegExp(`Emblema ${label}.*marco ${frame}`),
    })).toBeInTheDocument()
  })
})
