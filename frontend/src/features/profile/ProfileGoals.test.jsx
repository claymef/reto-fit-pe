import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ProfileGoals } from './ProfileGoals'

describe('ProfileGoals', () => {
  it('no muestra metas calculadas mientras el perfil esté incompleto', () => {
    render(<ProfileGoals profile={{ is_complete: false }} />)

    expect(screen.getByText('Completa tu perfil para calcular tus metas')).toBeInTheDocument()
    expect(screen.queryByText(/Meta diaria/)).not.toBeInTheDocument()
  })

  it('presenta las metas calculadas al completar el perfil', () => {
    render(
      <ProfileGoals
        profile={{
          is_complete: true,
          daily_calorie_goal_kcal: 1800,
          protein_goal_g: 140,
          carbohydrate_goal_g: 180,
          fat_goal_g: 50,
          bmr_kcal: 1650,
          base_tdee_kcal: 2550,
        }}
      />,
    )

    expect(screen.getByText('Meta diaria')).toBeInTheDocument()
    expect(screen.getByText('Proteína')).toBeInTheDocument()
    expect(screen.getByText('Carbohidratos')).toBeInTheDocument()
    expect(screen.getByText('Grasas')).toBeInTheDocument()
  })
})
