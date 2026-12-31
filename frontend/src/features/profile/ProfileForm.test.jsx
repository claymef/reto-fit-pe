import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ProfileForm } from './ProfileForm'

const { mockUpdateProfile, mockLogout } = vi.hoisted(() => ({
  mockUpdateProfile: vi.fn(),
  mockLogout: vi.fn(),
}))

vi.mock('../../auth/useAuth', () => ({
  useAuth: () => ({ updateProfile: mockUpdateProfile, logout: mockLogout }),
}))

const profile = {
  full_name: 'Persona de prueba',
  sex: 'mujer',
  age: 30,
  height_cm: 165,
  current_weight_kg: 70,
  goal_weight_kg: 65,
  profession: 'Docente',
  work_activity_level: 'ligero',
  gym_days_per_week: 2,
  allergies_restrictions: 'Maní',
  routine_notes: 'Entrena por las tardes.',
  is_complete: true,
  daily_calorie_goal_kcal: 1600,
  protein_goal_g: 140,
  carbohydrate_goal_g: 150,
  fat_goal_g: 44,
  bmr_kcal: 1450,
  base_tdee_kcal: 2000,
}

describe('ProfileForm', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockUpdateProfile.mockRejectedValue(
      new Error('No se pudo guardar el perfil. Inténtalo nuevamente.'),
    )
  })

  it('mantiene los campos contextuales y muestra el error en español', async () => {
    const { container } = render(
      <MemoryRouter>
        <ProfileForm profile={profile} />
      </MemoryRouter>,
    )

    expect(screen.getByLabelText('Alergias o restricciones')).toHaveValue('Maní')
    expect(screen.getByLabelText('Cuéntanos sobre tu rutina')).toHaveValue(
      'Entrena por las tardes.',
    )
    fireEvent.submit(container.querySelector('form'))

    await waitFor(() => expect(mockUpdateProfile).toHaveBeenCalled())
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'No se pudo guardar el perfil. Inténtalo nuevamente.',
    )
  })
})
