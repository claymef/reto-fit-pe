import { useCallback, useEffect, useRef, useState } from 'react'
import { Check, Copy, Crown, Pencil, Send, Shield, Swords, Users, X } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import api from '../../api/client'
import { ArenaBattles } from './ArenaBattles'
import { MedalBadges, MedalShowcase } from './MedalShowcase'
import { PushSettings } from './PushSettings'
import { WarriorEmblem } from './WarriorEmblem'

const fallbackCivilizations = [
  { value: 'ROME', label: 'Roma', archetypes: [{ value: 'GLADIATOR', label: 'Gladiador' }, { value: 'CENTURION', label: 'Centurión' }] },
  { value: 'GREECE', label: 'Grecia', archetypes: [{ value: 'SPARTAN', label: 'Espartano' }, { value: 'ATHENA', label: 'Estratega de Atenea' }] },
  { value: 'EGYPT', label: 'Egipto', archetypes: [{ value: 'PHARAOH', label: 'Faraón' }, { value: 'ANUBIS', label: 'Guardián de Anubis' }] },
  { value: 'INCA', label: 'Inca', archetypes: [{ value: 'AUCA_RUNA', label: 'Guerrero Inca' }, { value: 'CHASQUI', label: 'Chasqui de los Andes' }] },
  { value: 'AZTEC', label: 'Azteca', archetypes: [{ value: 'EAGLE_WARRIOR', label: 'Guerrero Águila' }, { value: 'JAGUAR_WARRIOR', label: 'Guerrero Jaguar' }] },
  { value: 'NORSE', label: 'Nórdica', archetypes: [{ value: 'BERSERKER', label: 'Berserker' }, { value: 'VALKYRIE', label: 'Valquiria' }] },
]
const numberFormat = new Intl.NumberFormat('es-PE')
const PUSH_DISMISSED_KEY = 'retofit-arena-push-dismissed'

function messageFromError(error, fallback) {
  return error.response?.data?.error?.message || fallback
}

function WarriorCustomizeDialog({ warrior, civilizations, onClose, onSaved }) {
  const [values, setValues] = useState({
    display_name: warrior.display_name,
    civilization: warrior.civilization,
    archetype: warrior.archetype,
    battle_motto: warrior.battle_motto || '',
  })
  const [error, setError] = useState('')
  const [isSaving, setIsSaving] = useState(false)
  const selectedCivilization = civilizations.find(({ value }) => value === values.civilization)
    || civilizations[0]
  const availableArchetypes = selectedCivilization.archetypes || []
  const selectedArchetype = availableArchetypes.find(({ value }) => value === values.archetype)

  function changeCivilization(event) {
    const civilization = event.target.value
    const nextCivilization = civilizations.find((item) => item.value === civilization)
    setValues((current) => ({
      ...current,
      civilization,
      archetype: nextCivilization?.archetypes?.[0]?.value || '',
    }))
  }

  async function saveWarrior(event) {
    event.preventDefault()
    setError('')
    setIsSaving(true)
    try {
      const { data } = await api.patch('/arena/warrior/me', values)
      onSaved(data)
      onClose()
    } catch (requestError) {
      setError(messageFromError(requestError, 'No se pudo guardar tu guerrero.'))
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <div className="arena-modal-backdrop" onMouseDown={(event) => {
      if (event.target === event.currentTarget) onClose()
    }}>
      <section
        className="arena-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="customize-warrior-heading"
      >
        <header className="arena-section-heading">
          <div className="flex min-w-0 flex-col gap-1">
            <p className="arena-kicker">Tu identidad</p>
            <h2 id="customize-warrior-heading">Personalizar Guerrero</h2>
          </div>
          <button type="button" className="arena-icon-button" aria-label="Cerrar" onClick={onClose}>
            <X size={18} />
          </button>
        </header>
        <form className="arena-form" onSubmit={saveWarrior}>
          <label>
            Nombre de guerrero
            <input
              value={values.display_name}
              onChange={(event) => setValues({ ...values, display_name: event.target.value })}
              maxLength={80}
              required
            />
          </label>
          <label>
            Civilización
            <select value={values.civilization} onChange={changeCivilization}>
              {civilizations.map(({ value, label }) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
          </label>
          <label>
            Arquetipo
            <select
              value={values.archetype}
              onChange={(event) => setValues({ ...values, archetype: event.target.value })}
            >
              {availableArchetypes.map(({ value, label }) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
            {selectedArchetype?.description && (
              <small className="arena-field-hint">{selectedArchetype.description}</small>
            )}
          </label>
          <label>
            Lema de batalla
            <input
              value={values.battle_motto}
              onChange={(event) => setValues({ ...values, battle_motto: event.target.value })}
              maxLength={80}
              placeholder="Constancia sobre perfección"
            />
          </label>
          {error && <p className="arena-error" role="alert">{error}</p>}
          <button className="arena-primary-button" type="submit" disabled={isSaving}>
            {isSaving ? 'Guardando…' : 'Guardar personalización'}
          </button>
        </form>
      </section>
    </div>
  )
}

function WarriorCard({ warrior, onCustomize, civilizationNames, archetypeNames }) {
  const [copied, setCopied] = useState(false)
  const [copyError, setCopyError] = useState('')
  const copyTimer = useRef(null)

  useEffect(() => () => {
    if (copyTimer.current != null) window.clearTimeout(copyTimer.current)
  }, [])

  async function copyFriendCode() {
    setCopyError('')
    try {
      await navigator.clipboard.writeText(warrior.friend_code)
      setCopied(true)
      if (copyTimer.current != null) window.clearTimeout(copyTimer.current)
      copyTimer.current = window.setTimeout(() => setCopied(false), 1800)
    } catch {
      setCopyError('No se pudo copiar el código. Selecciónalo para copiarlo manualmente.')
    }
  }

  const xpProgress = Math.max(
    0,
    Math.min(100, (warrior.xp_in_level / warrior.xp_for_next_level) * 100),
  )

  return (
    <section className="arena-warrior-card">
      <div className="arena-warrior-emblem">
        <WarriorEmblem civilization={warrior.civilization} archetype={warrior.archetype} level={warrior.level} size={90} />
      </div>
      <div className="min-w-0 flex-1">
        <p className="arena-kicker">{civilizationNames[warrior.civilization] || warrior.civilization} · {archetypeNames[warrior.archetype] || warrior.archetype}</p>
        <h2 className="arena-warrior-name">{warrior.display_name}</h2>
        <p className="arena-rank"><Crown size={15} /> Nivel {warrior.level} · {warrior.rank_title}</p>
        <div className="arena-xp-track" role="progressbar" aria-label="Progreso de experiencia" aria-valuenow={warrior.xp_in_level} aria-valuemin={0} aria-valuemax={warrior.xp_for_next_level}>
          <span style={{ width: `${xpProgress}%` }} />
        </div>
        <p className="arena-xp-copy">{numberFormat.format(warrior.xp_in_level)} / {numberFormat.format(warrior.xp_for_next_level)} XP al siguiente nivel</p>
        {warrior.battle_motto && <p className="arena-motto">“{warrior.battle_motto}”</p>}
      </div>
      <div className="arena-warrior-actions">
        <button type="button" className="arena-secondary-button" onClick={onCustomize}>
          <Pencil size={15} /> Personalizar Guerrero
        </button>
        <button type="button" className="arena-code-button" onClick={copyFriendCode}>
          {copied ? <Check size={16} /> : <Copy size={16} />}
          <span>{copied ? 'Copiado' : warrior.friend_code}</span>
        </button>
        {copyError && <p className="arena-error" role="alert">{copyError}</p>}
      </div>
      <MedalShowcase
        medals={warrior.medals || []}
        catalog={warrior.medal_catalog || []}
        summary={warrior.medals_summary}
      />
    </section>
  )
}

function FriendCard({ friendship, onRemove, civilizationNames, archetypeNames }) {
  const warrior = friendship.warrior_profile
  return (
    <article className="arena-friend-card">
      <WarriorEmblem civilization={warrior.civilization} archetype={warrior.archetype} level={warrior.level} size={54} />
      <div className="min-w-0 flex-1">
        <h3>{warrior.display_name}</h3>
        <p>{civilizationNames[warrior.civilization] || warrior.civilization} · {archetypeNames[warrior.archetype] || warrior.archetype}</p>
        <p className="arena-friend-meta">Nivel {warrior.level} · {numberFormat.format(warrior.xp)} XP · Racha {warrior.active_streak_days ?? 0} días</p>
        <MedalBadges medals={warrior.featured_medals || []} />
      </div>
      {onRemove && (
        <button type="button" className="arena-icon-button" aria-label={`Eliminar a ${warrior.display_name}`} onClick={() => onRemove(friendship.id)}>
          <X size={16} />
        </button>
      )}
    </article>
  )
}

export function ArenaPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [selectedBattleId, setSelectedBattleId] = useState(null)
  const handledDeepLink = useRef(null)
  const activeTab = searchParams.get('tab') === 'friends' ? 'friends' : 'battles'
  const [warrior, setWarrior] = useState(null)
  const [friendLists, setFriendLists] = useState({
    friends: [],
    incoming_requests: [],
    outgoing_requests: [],
  })
  const [friendCode, setFriendCode] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [isEditing, setIsEditing] = useState(false)
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')
  const [pushDismissed, setPushDismissed] = useState(() => {
    try {
      return window.sessionStorage.getItem(PUSH_DISMISSED_KEY) === 'true'
    } catch {
      return false
    }
  })

  const civilizations = warrior?.civilization_options || fallbackCivilizations
  const civilizationNames = Object.fromEntries(
    civilizations.map(({ value, label }) => [value, label]),
  )
  const archetypeNames = Object.fromEntries(
    civilizations.flatMap(({ archetypes }) => (archetypes || []).map(({ value, label }) => [value, label])),
  )

  const loadFriends = useCallback(async () => {
    const { data } = await api.get('/arena/friends')
    setFriendLists(data)
  }, [])

  const loadArena = useCallback(async () => {
    setError('')
    try {
      const [warriorResponse] = await Promise.all([
        api.get('/arena/warrior/me'),
        loadFriends(),
      ])
      setWarrior(warriorResponse.data)
    } catch (requestError) {
      setError(messageFromError(requestError, 'No se pudo cargar tu Arena. Inténtalo nuevamente.'))
    } finally {
      setIsLoading(false)
    }
  }, [loadFriends])

  useEffect(() => {
    const timerId = window.setTimeout(() => {
      void loadArena()
    }, 0)
    return () => window.clearTimeout(timerId)
  }, [loadArena])

  useEffect(() => {
    const battleId = searchParams.get('arenaId') || searchParams.get('battle')
    if (!battleId) {
      handledDeepLink.current = null
      return
    }
    if (handledDeepLink.current !== battleId) {
      handledDeepLink.current = battleId
      setSelectedBattleId(battleId)
      const url = new URL(window.location.href)
      const browserBattleId = url.searchParams.get('arenaId') || url.searchParams.get('battle')
      if (browserBattleId === battleId) {
        url.searchParams.delete('arenaId')
        url.searchParams.delete('battle')
        if (url.searchParams.get('tab') === 'arena') url.searchParams.delete('tab')
        window.history.replaceState(
          window.history.state,
          '',
          `${url.pathname}${url.search}${url.hash}`,
        )
      }
    }
  }, [searchParams])

  async function sendFriendRequest(event) {
    event.preventDefault()
    setError('')
    setFeedback('')
    try {
      const { data } = await api.post('/arena/friends/request', {
        friend_code: friendCode.trim(),
      })
      setFriendCode('')
      setFeedback(data.message)
      await loadFriends()
    } catch (requestError) {
      setError(messageFromError(requestError, 'No se pudo enviar la solicitud.'))
    }
  }

  async function handleFriendAction(path, successMessage) {
    setError('')
    setFeedback('')
    try {
      await api.post(path)
      await loadFriends()
      setFeedback(successMessage)
    } catch (requestError) {
      setError(messageFromError(requestError, 'No se pudo actualizar la solicitud.'))
    }
  }

  async function removeFriend(friendshipId) {
    setError('')
    try {
      await api.delete(`/arena/friends/${friendshipId}`)
      await loadFriends()
    } catch (requestError) {
      setError(messageFromError(requestError, 'No se pudo eliminar la amistad.'))
    }
  }

  function selectTab(tab) {
    setSelectedBattleId(null)
    setSearchParams(tab === 'friends' ? { tab: 'friends' } : {}, { replace: true })
  }

  if (isLoading) {
    return <main className="module-page arena-page" role="status" aria-label="Cargando Arena"><div className="skeleton skeleton-block" /></main>
  }

  return (
    <main className="module-page arena-page">
      <header className="arena-page-heading">
        <div>
          <p className="arena-kicker">Reto · Constancia · Comunidad</p>
          <h1>Arena</h1>
          <p>Prepara tu escuadrón y construye tu legado, un hábito a la vez.</p>
        </div>
        <span className="arena-heading-icon"><Shield size={24} /></span>
      </header>

      {error && <p className="arena-error arena-feedback" role="alert">{error}</p>}
      {feedback && <p className="arena-success arena-feedback" role="status">{feedback}</p>}
      {warrior && (
        <WarriorCard
          warrior={warrior}
          civilizationNames={civilizationNames}
          archetypeNames={archetypeNames}
          onCustomize={() => setIsEditing(true)}
        />
      )}
      {!pushDismissed && (
        <PushSettings
          compact
          onDismiss={() => {
            setPushDismissed(true)
            try {
              window.sessionStorage.setItem(PUSH_DISMISSED_KEY, 'true')
            } catch {
              // Session dismissal remains local to this mounted view if storage is unavailable.
            }
          }}
        />
      )}

      <div className="arena-tabs" role="tablist" aria-label="Secciones de Arena">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'battles'}
          onClick={() => selectTab('battles')}
        >
          <Swords size={16} /> Arenas de Batalla
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'friends'}
          onClick={() => selectTab('friends')}
        >
          <Users size={16} /> Amigos y Escuadrón
          {friendLists.incoming_requests.length > 0 && (
            <span className="arena-request-count">{friendLists.incoming_requests.length}</span>
          )}
        </button>
      </div>

      {activeTab === 'battles' ? (
        <ArenaBattles
          friends={friendLists.friends}
          bossCatalog={warrior?.boss_catalog || []}
          bossProgress={warrior}
          battleId={selectedBattleId || searchParams.get('battle') || searchParams.get('arenaId')}
          onOpenBattle={(arenaId) => setSelectedBattleId(String(arenaId))}
          onCloseBattle={() => {
            setSelectedBattleId(null)
            const nextParams = new URLSearchParams(searchParams)
            nextParams.delete('battle')
            nextParams.delete('arenaId')
            setSearchParams(nextParams)
          }}
          onGoFriends={() => selectTab('friends')}
        />
      ) : (
        <section className="arena-friends-section" role="tabpanel" aria-label="Amigos y Escuadrón">
          <form className="arena-request-form" onSubmit={sendFriendRequest}>
            <div className="flex min-w-0 flex-col gap-1">
              <h2>Agregar amigo</h2>
              <p>Ingresa su código RF para enviarle una solicitud.</p>
            </div>
            <div className="arena-request-input-row">
              <input
                aria-label="Código de amigo"
                placeholder="RF-7K9P2"
                value={friendCode}
                onChange={(event) => setFriendCode(event.target.value)}
                maxLength={32}
                required
              />
              <button type="submit" className="arena-primary-button">
                <Send size={15} /> Enviar solicitud
              </button>
            </div>
          </form>

          {friendLists.incoming_requests.length > 0 && (
            <section className="arena-list-section" aria-labelledby="incoming-friends-heading">
              <h2 id="incoming-friends-heading">Solicitudes recibidas</h2>
              {friendLists.incoming_requests.map((request) => (
                <article className="arena-friend-card" key={request.id}>
                  <WarriorEmblem
                    civilization={request.warrior_profile.civilization}
                    archetype={request.warrior_profile.archetype}
                    level={request.warrior_profile.level}
                    size={54}
                  />
                  <div className="min-w-0 flex-1">
                    <h3>{request.warrior_profile.display_name}</h3>
                    <p>{civilizationNames[request.warrior_profile.civilization] || request.warrior_profile.civilization} · Nivel {request.warrior_profile.level}</p>
                    <MedalBadges medals={request.warrior_profile.featured_medals || []} />
                  </div>
                  <div className="arena-request-actions">
                    <button
                      type="button"
                      className="arena-primary-button"
                      onClick={() => handleFriendAction(
                        `/arena/friends/${request.id}/accept`,
                        'Solicitud aceptada.',
                      )}
                    >
                      <Check size={15} /> Aceptar
                    </button>
                    <button
                      type="button"
                      className="arena-secondary-button"
                      onClick={() => handleFriendAction(
                        `/arena/friends/${request.id}/decline`,
                        'Solicitud rechazada.',
                      )}
                    >
                      Rechazar
                    </button>
                  </div>
                </article>
              ))}
            </section>
          )}

          {friendLists.outgoing_requests.length > 0 && (
            <section className="arena-list-section" aria-labelledby="outgoing-friends-heading">
              <h2 id="outgoing-friends-heading">Solicitudes enviadas</h2>
              {friendLists.outgoing_requests.map((request) => (
                <FriendCard
                  key={request.id}
                  friendship={request}
                  civilizationNames={civilizationNames}
                  archetypeNames={archetypeNames}
                />
              ))}
            </section>
          )}

          <section className="arena-list-section" aria-labelledby="friends-heading">
            <header className="arena-section-heading">
              <div className="flex min-w-0 flex-col gap-1">
                <h2 id="friends-heading">Tu escuadrón</h2>
                <p>{friendLists.friends.length} {friendLists.friends.length === 1 ? 'amigo' : 'amigos'}</p>
              </div>
            </header>
            {friendLists.friends.length === 0 ? (
              <p className="arena-empty-state">Aún no tienes amigos en tu escuadrón. Comparte tu código para comenzar.</p>
            ) : (
              friendLists.friends.map((friendship) => (
                <FriendCard
                  key={friendship.id}
                  friendship={friendship}
                  civilizationNames={civilizationNames}
                  archetypeNames={archetypeNames}
                  onRemove={removeFriend}
                />
              ))
            )}
          </section>
        </section>
      )}

      {isEditing && warrior && (
        <WarriorCustomizeDialog
          warrior={warrior}
          civilizations={civilizations}
          onClose={() => setIsEditing(false)}
          onSaved={setWarrior}
        />
      )}
    </main>
  )
}
