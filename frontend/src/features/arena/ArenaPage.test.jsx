import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { BrowserRouter, MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../../api/client'
import { ArenaPage } from './ArenaPage'

vi.mock('../../api/client', () => ({
  default: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
}))

const { pushEnvironment } = vi.hoisted(() => ({
  pushEnvironment: { supported: false, subscribed: false, configured: false },
}))

vi.mock('./pushNotifications', () => ({
  getBrowserPushSubscription: vi.fn(() => Promise.resolve(
    pushEnvironment.subscribed ? { endpoint: 'https://push.example/subscription' } : null,
  )),
  subscribeBrowserPush: vi.fn(),
  supportsPushNotifications: () => pushEnvironment.supported,
  unsubscribeBrowserPush: vi.fn(),
}))

const warrior = {
  id: 1,
  friend_code: 'RF-7K9P2',
  display_name: 'Guerrera Uno',
  civilization: 'ROME',
  archetype: 'GLADIATOR',
  battle_motto: 'Constancia sobre perfección',
  xp: 1250,
  level: 2,
  rank_title: 'Legionario',
  xp_in_level: 250,
  xp_for_next_level: 1000,
  wins_count: 0,
}
const incomingRequest = {
  id: 42,
  status: 'PENDING',
  warrior_profile: {
    display_name: 'Guerrero Dos',
    civilization: 'GREECE',
    archetype: 'SPARTAN',
    level: 3,
    xp: 2400,
    active_streak_days: 4,
  },
}
const acceptedFriendship = {
  id: 12,
  user_id: 2,
  status: 'ACCEPTED',
  warrior_profile: {
    display_name: 'Guerrero Dos',
    civilization: 'GREECE',
    archetype: 'SPARTAN',
    level: 3,
    xp: 2400,
    active_streak_days: 4,
  },
}
const duelDetail = {
  id: 22,
  title: 'Reto de prueba',
  mode: 'DUEL_1V1',
  metric: 'ACTIVE_KCAL',
  status: 'ACTIVE',
  days_remaining: 4,
  boss: null,
  position: 1,
  viewer_participant_id: 101,
  participants: [
    {
      id: 101,
      user_id: 1,
      status: 'JOINED',
      score: 210,
      sessions_count: 2,
      is_winner: false,
      xp_earned: 0,
      warrior_profile: {
        display_name: 'Guerrera Uno',
        civilization: 'ROME',
        archetype: 'GLADIATOR',
        level: 2,
        xp: 1250,
        rank_title: 'Legionario',
      },
    },
    {
      id: 102,
      user_id: 2,
      status: 'JOINED',
      score: 80,
      sessions_count: 1,
      is_winner: false,
      xp_earned: 0,
      warrior_profile: acceptedFriendship.warrior_profile,
    },
  ],
  feed: [{
    id: 900,
    kind: 'PROGRESS_UPDATE',
    message: 'Guerrera Uno sumó +210 kcal.',
    points_delta: 210,
    created_at: '2027-01-01T10:00:00Z',
  }],
}
const battleSummary = {
  ...duelDetail,
  participants: duelDetail.participants,
  can_cancel: false,
}

describe('ArenaPage', () => {
  let friendLists
  let battles
  let battleDetail

  beforeEach(() => {
    vi.clearAllMocks()
    window.sessionStorage.removeItem('retofit-arena-push-dismissed')
    pushEnvironment.supported = false
    pushEnvironment.subscribed = false
    pushEnvironment.configured = false
    friendLists = {
      friends: [],
      incoming_requests: [incomingRequest],
      outgoing_requests: [],
    }
    battles = { invitations: [], active: [], completed: [] }
    battleDetail = duelDetail
    api.get.mockImplementation((path) => {
      if (path === '/arena/warrior/me') return Promise.resolve({ data: warrior })
      if (path === '/arena/friends') return Promise.resolve({ data: friendLists })
      if (path === '/arena/push/status') {
        return Promise.resolve({
          data: {
            configured: pushEnvironment.configured,
            public_key: 'public-vapid-key',
            preferences: { enabled: pushEnvironment.subscribed },
          },
        })
      }
      if (path === '/arena/battles') return Promise.resolve({ data: battles })
      if (path.startsWith('/arena/battles/')) return Promise.resolve({ data: battleDetail })
      return Promise.resolve({ data: {} })
    })
    api.patch.mockResolvedValue({
      data: { ...warrior, civilization: 'GREECE', archetype: 'SPARTAN' },
    })
    api.post.mockImplementation((path) => {
      if (path === '/arena/battles') {
        battles = { invitations: [], active: [battleSummary], completed: [] }
        return Promise.resolve({ data: { id: battleSummary.id } })
      }
      if (path === '/arena/battles/31/accept') {
        battles = { invitations: [], active: [battleSummary], completed: [] }
      }
      if (path.startsWith('/arena/battles/') && path.endsWith('/nudge')) {
        return Promise.resolve({ data: { message: 'El ánimo se envió.' } })
      }
      if (path === '/arena/friends/42/accept') {
        friendLists = {
          friends: [{ ...incomingRequest, status: 'ACCEPTED' }],
          incoming_requests: [],
          outgoing_requests: [],
        }
      }
      return Promise.resolve({ data: { message: 'Solicitud procesada.' } })
    })
  })

  function renderArena(path = '/arena') {
    return render(
      <MemoryRouter initialEntries={[path]}>
        <ArenaPage />
      </MemoryRouter>,
    )
  }

  it('renders warrior details and copies the friend code', async () => {
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText: vi.fn().mockResolvedValue(undefined) },
    })
    renderArena()

    expect(await screen.findByRole('heading', { name: 'Guerrera Uno' })).toBeInTheDocument()
    expect(screen.getByText('Nivel 2 · Legionario')).toBeInTheDocument()
    expect(screen.getByText(/Constancia sobre perfección/)).toBeInTheDocument()
    expect(screen.getByRole('progressbar', { name: 'Progreso de experiencia' })).toHaveAttribute('aria-valuenow', '250')

    fireEvent.click(screen.getByRole('button', { name: 'RF-7K9P2' }))
    await waitFor(() => expect(navigator.clipboard.writeText).toHaveBeenCalledWith('RF-7K9P2'))
    expect(await screen.findByRole('button', { name: 'Copiado' })).toBeInTheDocument()
  })

  it('edits civilization and archetype through the customization dialog', async () => {
    renderArena()
    await screen.findByRole('heading', { name: 'Guerrera Uno' })
    fireEvent.click(screen.getByRole('button', { name: 'Personalizar Guerrero' }))

    const dialog = screen.getByRole('dialog', { name: 'Personalizar Guerrero' })
    fireEvent.change(within(dialog).getByLabelText('Civilización'), {
      target: { value: 'GREECE' },
    })
    fireEvent.change(within(dialog).getByLabelText('Arquetipo'), {
      target: { value: 'SPARTAN' },
    })
    fireEvent.click(within(dialog).getByRole('button', { name: 'Guardar personalización' }))

    await waitFor(() => expect(api.patch).toHaveBeenCalledWith('/arena/warrior/me', {
      display_name: 'Guerrera Uno',
      civilization: 'GREECE',
      archetype: 'SPARTAN',
      battle_motto: 'Constancia sobre perfección',
    }))
    expect(await screen.findByText('Grecia · Espartano')).toBeInTheDocument()
  })

  it('offers the Inca, Aztec, and Norse archetypes from the server catalog', async () => {
    api.get.mockImplementation((path) => {
      if (path === '/arena/warrior/me') {
        return Promise.resolve({
          data: {
            ...warrior,
            civilization_options: [
              { value: 'ROME', label: 'Roma', archetypes: [{ value: 'GLADIATOR', label: 'Gladiador' }, { value: 'CENTURION', label: 'Centurión' }] },
              { value: 'INCA', label: 'Inca', archetypes: [{ value: 'AUCA_RUNA', label: 'Guerrero Inca' }, { value: 'CHASQUI', label: 'Chasqui de los Andes' }] },
              { value: 'AZTEC', label: 'Azteca', archetypes: [{ value: 'EAGLE_WARRIOR', label: 'Guerrero Águila' }, { value: 'JAGUAR_WARRIOR', label: 'Guerrero Jaguar' }] },
              { value: 'NORSE', label: 'Nórdica', archetypes: [{ value: 'BERSERKER', label: 'Berserker' }, { value: 'VALKYRIE', label: 'Valquiria' }] },
            ],
          },
        })
      }
      if (path === '/arena/friends') return Promise.resolve({ data: friendLists })
      if (path === '/arena/push/status') return Promise.resolve({ data: { configured: false } })
      if (path === '/arena/battles') return Promise.resolve({ data: battles })
      return Promise.resolve({ data: {} })
    })
    renderArena()
    await screen.findByRole('heading', { name: 'Guerrera Uno' })
    fireEvent.click(screen.getByRole('button', { name: 'Personalizar Guerrero' }))
    const dialog = screen.getByRole('dialog', { name: 'Personalizar Guerrero' })
    const civilization = within(dialog).getByLabelText('Civilización')
    const archetype = within(dialog).getByLabelText('Arquetipo')

    fireEvent.change(civilization, { target: { value: 'INCA' } })
    expect(within(dialog).getByRole('option', { name: 'Chasqui de los Andes' })).toBeInTheDocument()
    fireEvent.change(civilization, { target: { value: 'AZTEC' } })
    expect(within(dialog).getByRole('option', { name: 'Guerrero Águila' })).toBeInTheDocument()
    fireEvent.change(civilization, { target: { value: 'NORSE' } })
    expect(within(dialog).getByRole('option', { name: 'Valquiria' })).toBeInTheDocument()
    expect(archetype).toHaveValue('BERSERKER')
  })

  it('does not show an Arena Push prompt after the device is subscribed', async () => {
    pushEnvironment.supported = true
    pushEnvironment.subscribed = true
    pushEnvironment.configured = true
    renderArena()

    await screen.findByRole('heading', { name: 'Guerrera Uno' })
    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/arena/push/status'))
    expect(screen.queryByText('Recibe alertas importantes en tu dispositivo.')).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Notificaciones Push' })).not.toBeInTheDocument()
  })

  it('shows only a compact Push banner when enabled and hides it for the session on dismiss', async () => {
    pushEnvironment.supported = true
    pushEnvironment.configured = true
    renderArena()

    expect(await screen.findByText('Recibe alertas importantes en tu dispositivo.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Activar' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Notificaciones Push' })).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Ocultar aviso de notificaciones' }))
    expect(screen.queryByText('Recibe alertas importantes en tu dispositivo.')).not.toBeInTheDocument()
    expect(window.sessionStorage.getItem('retofit-arena-push-dismissed')).toBe('true')
  })

  it('renders the medal vitrine and its locked unlock requirements', async () => {
    api.get.mockImplementation((path) => {
      if (path === '/arena/warrior/me') {
        return Promise.resolve({
          data: {
            ...warrior,
            medals: [{
              code: 'FIRST_BLOOD',
              title: 'Primera sangre',
              tier: 'BRONZE',
              icon: 'swords',
              description: 'Completa tu primera Arena.',
            }],
            medal_catalog: [{
              code: 'FIRST_BLOOD',
              title: 'Primera sangre',
              tier: 'BRONZE',
              icon: 'swords',
              description: 'Completa tu primera Arena.',
              requirement: 'Completa una Arena de Batalla.',
            }, {
              code: 'DUELIST_VICTOR',
              title: 'Vencedor del duelo',
              tier: 'BRONZE',
              icon: 'crossed-swords',
              description: 'Gana tu primer Duelo.',
              requirement: 'Gana un Duelo 1 vs 1.',
            }],
            medals_summary: { unlocked: 1, total: 2 },
          },
        })
      }
      if (path === '/arena/friends') return Promise.resolve({ data: friendLists })
      if (path === '/arena/push/status') return Promise.resolve({ data: { configured: false } })
      if (path === '/arena/battles') return Promise.resolve({ data: battles })
      return Promise.resolve({ data: {} })
    })
    renderArena()

    expect(await screen.findByText('1 / 2 desbloqueadas')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Ver vitrina de medallas' }))
    expect(screen.getByText('Gana un Duelo 1 vs 1.')).toBeInTheDocument()
    expect(screen.getByText('Primera sangre')).toBeInTheDocument()
  })

  it('sends friend requests and accepts incoming requests', async () => {
    renderArena('/arena?tab=friends')
    await screen.findByRole('tabpanel', { name: 'Amigos y Escuadrón' })

    fireEvent.change(screen.getByRole('textbox', { name: 'Código de amigo' }), {
      target: { value: 'RF-2MABC' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Enviar solicitud' }))
    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/arena/friends/request', {
      friend_code: 'RF-2MABC',
    }))

    const requestCard = screen.getByText('Guerrero Dos').closest('article')
    fireEvent.click(within(requestCard).getByRole('button', { name: /Aceptar/ }))
    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/arena/friends/42/accept'))
    expect(await screen.findByRole('heading', { name: 'Tu escuadrón' })).toBeInTheDocument()
    expect(screen.getByText(/1 amigo/)).toBeInTheDocument()
  })

  it('creates a duel with a friend and opens its live detail', async () => {
    friendLists.friends = [acceptedFriendship]
    battles.active = [battleSummary]
    renderArena()
    await screen.findByRole('heading', { name: 'Arenas de Batalla' })
    fireEvent.click(screen.getByRole('button', { name: 'Crear Reto / Arena' }))

    const dialog = screen.getByRole('dialog', { name: 'Crear Reto / Arena' })
    fireEvent.change(within(dialog).getByLabelText('Nombre de la Arena'), {
      target: { value: 'Reto de prueba' },
    })
    fireEvent.click(within(dialog).getByRole('checkbox'))
    fireEvent.click(within(dialog).getByRole('button', { name: 'Crear Arena' }))

    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/arena/battles', {
      title: 'Reto de prueba',
      mode: 'DUEL_1V1',
      metric: 'ACTIVE_KCAL',
      duration_days: 7,
      friendship_ids: [acceptedFriendship.id],
    }))
    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/arena/battles/22'))
    expect(await screen.findByRole('heading', { name: 'Reto de prueba' })).toBeInTheDocument()
    expect(await screen.findByRole('region', { name: 'Marcador del duelo' })).toBeInTheDocument()
    expect(screen.getByText('Guerrera Uno sumó +210 kcal.')).toBeInTheDocument()
  })

  it('accepts a battle invitation and refreshes the active arena list', async () => {
    battles.invitations = [battleSummary]
    api.post.mockImplementation((path) => {
      if (path === '/arena/battles/22/accept') {
        battles = { invitations: [], active: [battleSummary], completed: [] }
      }
      return Promise.resolve({ data: { message: 'Te uniste a la Arena.' } })
    })
    renderArena()

    fireEvent.click(await screen.findByRole('button', { name: 'Aceptar Reto' }))
    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/arena/battles/22/accept'))
    expect(await screen.findByRole('heading', { name: 'Arenas Activas' })).toBeInTheDocument()
    expect(screen.queryByText('Invitación pendiente')).not.toBeInTheDocument()
  })

  it('lets an invited player accept from the linked battle detail', async () => {
    battleDetail = {
      ...duelDetail,
      participants: [
        { ...duelDetail.participants[0], status: 'INVITED' },
        duelDetail.participants[1],
      ],
    }
    api.post.mockImplementation((path) => {
      if (path === '/arena/battles/22/accept') {
        battleDetail = {
          ...duelDetail,
          participants: [
            { ...duelDetail.participants[0], status: 'JOINED' },
            duelDetail.participants[1],
          ],
        }
      }
      return Promise.resolve({ data: { message: 'Te uniste a la Arena.' } })
    })
    renderArena('/arena?battle=22')

    fireEvent.click(await screen.findByRole('button', { name: 'Aceptar Reto' }))
    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/arena/battles/22/accept'))
    expect(await screen.findByRole('status')).toHaveTextContent(
      'Aceptaste el reto. ¡La Arena está en vivo!',
    )
  })

  it('opens a battle from a Push deep link using arenaId', async () => {
    renderArena('/arena?arenaId=22')

    expect(await screen.findByRole('heading', { name: 'Reto de prueba' })).toBeInTheDocument()
    expect(await screen.findByRole('region', { name: 'Marcador del duelo' })).toBeInTheDocument()
    await waitFor(() => expect(api.get).toHaveBeenCalledWith('/arena/battles/22'))
  })

  it('removes the deep-link query from browser history after opening the battle', async () => {
    const originalUrl = window.location.href
    window.history.replaceState({}, '', '/arena?arenaId=22')
    const view = render(
      <BrowserRouter>
        <ArenaPage />
      </BrowserRouter>,
    )

    try {
      expect(await screen.findByRole('heading', { name: 'Reto de prueba' })).toBeInTheDocument()
      await waitFor(() => expect(window.location.search).toBe(''))
    } finally {
      view.unmount()
      window.history.replaceState({}, '', originalUrl)
    }
  })

  it('shows cooperative boss details and sends a nudge to the squad', async () => {
    battles.active = [{
      ...battleSummary,
      mode: 'COOP_BOSS',
      boss: {
        archetype: 'MINOTAUR',
        target_points: 500,
        damage_points: 180,
        remaining_points: 320,
        health_percent: 64,
      },
    }]
    battleDetail = {
      ...duelDetail,
      mode: 'COOP_BOSS',
      boss: {
        archetype: 'MINOTAUR',
        target_points: 500,
        damage_points: 180,
        remaining_points: 320,
        health_percent: 64,
      },
    }
    renderArena()
    fireEvent.click(await screen.findByRole('button', { name: 'Ver Arena' }))

    expect(await screen.findByRole('heading', { name: 'Minotauro de Creta' })).toBeInTheDocument()
    expect(screen.getByRole('progressbar', { name: 'Vida restante del jefe' })).toHaveAttribute('aria-valuenow', '64')
    fireEvent.click(screen.getByRole('button', { name: '¡Buen ritmo, guerrero! Sigue así' }))

    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/arena/battles/22/nudge', {
      message: '¡Buen ritmo, guerrero! Sigue así',
    }))
    expect(await screen.findByRole('status')).toHaveTextContent('¡Ánimo enviado!')
    expect(screen.getByText('Guerrera Uno sumó +210 kcal.')).toBeInTheDocument()
  })

  it('creates a scaled Titan challenge with a newly unlocked beast from the catalog', async () => {
    friendLists.friends = [acceptedFriendship]
    api.get.mockImplementation((path) => {
      if (path === '/arena/warrior/me') {
        return Promise.resolve({
          data: {
            ...warrior,
            boss_catalog: [
              { code: 'COLOSSUS', name: 'Coloso de Rodas', tier: 'BEAST', hp_multiplier: 1, is_unlocked: true },
              { code: 'AMARU', name: 'Amaru de los Andes', tier: 'BEAST', hp_multiplier: 1.08, is_unlocked: true },
              { code: 'SUPAY', name: 'Supay / Inti de Fuego', tier: 'GOD', hp_multiplier: 1.5, is_unlocked: false },
            ],
          },
        })
      }
      if (path === '/arena/friends') return Promise.resolve({ data: friendLists })
      if (path === '/arena/push/status') return Promise.resolve({ data: { configured: false } })
      if (path === '/arena/battles') return Promise.resolve({ data: battles })
      if (path.startsWith('/arena/battles/')) return Promise.resolve({ data: battleDetail })
      return Promise.resolve({ data: {} })
    })
    renderArena()
    fireEvent.click(await screen.findByRole('button', { name: 'Crear Reto / Arena' }))

    const dialog = screen.getByRole('dialog', { name: 'Crear Reto / Arena' })
    fireEvent.change(within(dialog).getByLabelText('Nombre de la Arena'), {
      target: { value: 'Reto de los Andes' },
    })
    fireEvent.click(within(dialog).getByRole('radio', { name: /Jefe Cooperativo/ }))
    const bossSelect = within(dialog).getByLabelText('Jefe mitológico')
    expect(within(bossSelect).getByRole('option', {
      name: 'Supay / Inti de Fuego · Bloqueado',
    })).toBeDisabled()
    fireEvent.change(bossSelect, { target: { value: 'AMARU' } })
    fireEvent.change(within(dialog).getByRole('combobox', { name: /Dificultad/ }), {
      target: { value: 'TITAN' },
    })
    fireEvent.click(within(dialog).getByRole('checkbox'))

    await waitFor(() => {
      expect(within(dialog).getByRole('spinbutton', {
        name: /Meta del jefe \(puntos\)/,
      })).toHaveValue(11567)
    })
    fireEvent.click(within(dialog).getByRole('button', { name: 'Crear Arena' }))

    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/arena/battles', {
      title: 'Reto de los Andes',
      mode: 'COOP_BOSS',
      metric: 'ACTIVE_KCAL',
      duration_days: 7,
      friendship_ids: [acceptedFriendship.id],
      boss_archetype: 'AMARU',
      difficulty: 'TITAN',
      boss_target_points: 11567,
    }))
  })

  it('creates an asymmetric squad war with teams assigned from the preview', async () => {
    const squadFriends = [
      acceptedFriendship,
      ...[3, 4, 5].map((id) => ({
        ...acceptedFriendship,
        id: id + 10,
        user_id: id,
        warrior_profile: {
          ...acceptedFriendship.warrior_profile,
          display_name: `Guerrero ${id}`,
        },
      })),
    ]
    friendLists.friends = squadFriends
    renderArena()
    fireEvent.click(await screen.findByRole('button', { name: 'Crear Reto / Arena' }))

    const dialog = screen.getByRole('dialog', { name: 'Crear Reto / Arena' })
    fireEvent.change(within(dialog).getByLabelText('Nombre de la Arena'), {
      target: { value: 'Reto de escuadrones' },
    })
    fireEvent.click(within(dialog).getByRole('radio', { name: /Guerra de Escuadrones/ }))
    fireEvent.change(within(dialog).getByLabelText('Escuadrón A · tú'), {
      target: { value: 'Legión Solar' },
    })
    fireEvent.change(within(dialog).getByLabelText('Escuadrón B'), {
      target: { value: 'Guardianes del Norte' },
    })
    fireEvent.change(within(dialog).getByRole('combobox', { name: 'Bando de Guerrero Dos' }), {
      target: { value: 'A' },
    })
    for (const displayName of ['Guerrero 3', 'Guerrero 4', 'Guerrero 5']) {
      fireEvent.change(within(dialog).getByRole('combobox', {
        name: `Bando de ${displayName}`,
      }), { target: { value: 'B' } })
    }

    expect(within(dialog).getByRole('status')).toHaveTextContent(
      '2 vs 3 · Batalla asimétrica — Puntuación por promedio · +25% XP al bando menor si gana',
    )
    fireEvent.click(within(dialog).getByRole('button', { name: 'Crear Arena' }))

    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/arena/battles', {
      title: 'Reto de escuadrones',
      mode: 'SQUAD_WAR',
      metric: 'ACTIVE_KCAL',
      duration_days: 7,
      team_a_name: 'Legión Solar',
      team_b_name: 'Guardianes del Norte',
      team_a_friend_ids: [2],
      team_b_friend_ids: [3, 4, 5],
    }))
  })

  it('renders squad averages, raw totals, underdog status, MVP, and scoped nudges', async () => {
    const squadParticipants = [
      { ...duelDetail.participants[0], user_id: 1, team: 'A', score: 100 },
      {
        ...duelDetail.participants[1],
        id: 102,
        user_id: 2,
        team: 'A',
        score: 80,
        warrior_profile: acceptedFriendship.warrior_profile,
      },
      {
        ...duelDetail.participants[1],
        id: 103,
        user_id: 3,
        team: 'B',
        score: 60,
        warrior_profile: {
          ...acceptedFriendship.warrior_profile,
          display_name: 'Guerrero Tres',
        },
      },
      {
        ...duelDetail.participants[1],
        id: 104,
        user_id: 4,
        team: 'B',
        score: 60,
        warrior_profile: {
          ...acceptedFriendship.warrior_profile,
          display_name: 'Guerrero Cuatro',
        },
      },
    ]
    battleDetail = {
      ...duelDetail,
      mode: 'SQUAD_WAR',
      viewer_participant_id: 101,
      participants: squadParticipants,
      squad_summary: {
        team_a: {
          code: 'A',
          name: 'Legión Carmesí',
          avg_score: 90,
          raw_total: 180,
          joined_count: 2,
          invited_count: 0,
          is_underdog: false,
          is_winner: false,
        },
        team_b: {
          code: 'B',
          name: 'Guardia Obsidiana',
          avg_score: 60,
          raw_total: 240,
          joined_count: 4,
          invited_count: 0,
          is_underdog: true,
          is_winner: false,
        },
        leading_team: 'A',
        mvp_user_id: 1,
        is_asymmetric: true,
        scoring_rule: 'average_per_active_warrior',
      },
    }
    renderArena('/arena?battle=22')

    expect(await screen.findByRole('heading', { name: 'Marcador de la batalla' })).toBeInTheDocument()
    expect(screen.getAllByText('Legión Carmesí')).toHaveLength(2)
    expect(screen.getByText(/180 kcal en total/)).toBeInTheDocument()
    expect(screen.getByText(/240 kcal en total/)).toBeInTheDocument()
    expect(screen.getByText('Desventaja numérica · +25% XP si gana')).toBeInTheDocument()
    expect(screen.getByText('MVP')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: '¡A entrenar, no te quedes atrás!' }))
    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/arena/battles/22/nudge', {
      message: '¡A entrenar, no te quedes atrás!',
      target_scope: 'ALLY_TEAM',
    }))
    await waitFor(() => {
      expect(screen.getByRole('button', { name: '¡Te estoy alcanzando en la Arena!' })).toBeEnabled()
    })
    fireEvent.click(screen.getByRole('button', { name: '¡Te estoy alcanzando en la Arena!' }))
    await waitFor(() => expect(api.post).toHaveBeenCalledWith('/arena/battles/22/nudge', {
      message: '¡Te estoy alcanzando en la Arena!',
      target_scope: 'ENEMY_TEAM',
    }))
  })
})
