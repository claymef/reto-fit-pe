import { useCallback, useEffect, useRef, useState } from 'react'
import { Check, Copy, Crown, Pencil, Send, Shield, Swords, Trophy, Users, X } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import api from '../../api/client'

const civilizations = [
  { value: 'ROME', label: 'Roma' },
  { value: 'GREECE', label: 'Grecia' },
  { value: 'EGYPT', label: 'Egipto' },
]
const archetypesByCivilization = {
  ROME: [
    { value: 'GLADIATOR', label: 'Gladiador' },
    { value: 'CENTURION', label: 'Centurión' },
  ],
  GREECE: [
    { value: 'SPARTAN', label: 'Espartano' },
    { value: 'ATHENA', label: 'Estratega de Atenea' },
  ],
  EGYPT: [
    { value: 'PHARAOH', label: 'Faraón' },
    { value: 'ANUBIS', label: 'Guardián de Anubis' },
  ],
}
const defaultArchetype = { ROME: 'GLADIATOR', GREECE: 'SPARTAN', EGYPT: 'PHARAOH' }
const civilizationNames = Object.fromEntries(
  civilizations.map(({ value, label }) => [value, label]),
)
const archetypeNames = Object.fromEntries(
  Object.values(archetypesByCivilization).flat().map(({ value, label }) => [value, label]),
)
const numberFormat = new Intl.NumberFormat('es-PE')

function messageFromError(error, fallback) {
  return error.response?.data?.error?.message || fallback
}

function WarriorEmblem({ civilization = 'ROME', archetype = 'GLADIATOR', size = 72 }) {
  const civilizationLabel = civilizationNames[civilization] || 'Roma'
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 100 100"
      role="img"
      aria-label={`Emblema ${civilizationLabel} ${archetypeNames[archetype] || ''}`.trim()}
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

function WarriorCustomizeDialog({ warrior, onClose, onSaved }) {
  const [values, setValues] = useState({
    display_name: warrior.display_name,
    civilization: warrior.civilization,
    archetype: warrior.archetype,
    battle_motto: warrior.battle_motto || '',
  })
  const [error, setError] = useState('')
  const [isSaving, setIsSaving] = useState(false)
  const availableArchetypes = archetypesByCivilization[values.civilization]

  function changeCivilization(event) {
    const civilization = event.target.value
    setValues((current) => ({
      ...current,
      civilization,
      archetype: defaultArchetype[civilization],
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

function WarriorCard({ warrior, onCustomize }) {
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
        <WarriorEmblem civilization={warrior.civilization} archetype={warrior.archetype} size={90} />
      </div>
      <div className="min-w-0 flex-1">
        <p className="arena-kicker">{civilizationNames[warrior.civilization]} · {archetypeNames[warrior.archetype]}</p>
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
    </section>
  )
}

function FriendCard({ friendship, onRemove }) {
  const warrior = friendship.warrior_profile
  return (
    <article className="arena-friend-card">
      <WarriorEmblem civilization={warrior.civilization} archetype={warrior.archetype} size={54} />
      <div className="min-w-0 flex-1">
        <h3>{warrior.display_name}</h3>
        <p>{civilizationNames[warrior.civilization]} · {archetypeNames[warrior.archetype]}</p>
        <p className="arena-friend-meta">Nivel {warrior.level} · {numberFormat.format(warrior.xp)} XP · Racha {warrior.active_streak_days ?? 0} días</p>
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
        <WarriorCard warrior={warrior} onCustomize={() => setIsEditing(true)} />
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
        <section className="arena-coming-soon">
          <span className="arena-coming-icon"><Trophy size={25} /></span>
          <p className="arena-kicker">Tu próxima hazaña</p>
          <h2>Las arenas se están preparando</h2>
          <p>
            Próximamente: Duelos 1 vs 1, Coliseo Grupal y Jefe Cooperativo.
            Agrega a tus amigos ahora para estar listo.
          </p>
          <button type="button" className="arena-primary-button" onClick={() => selectTab('friends')}>
            <Users size={16} /> Reunir a mi escuadrón
          </button>
        </section>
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
                    size={54}
                  />
                  <div className="min-w-0 flex-1">
                    <h3>{request.warrior_profile.display_name}</h3>
                    <p>{civilizationNames[request.warrior_profile.civilization]} · Nivel {request.warrior_profile.level}</p>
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
          onClose={() => setIsEditing(false)}
          onSaved={setWarrior}
        />
      )}
    </main>
  )
}
