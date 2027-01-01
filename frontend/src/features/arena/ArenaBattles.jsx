import { useCallback, useEffect, useMemo, useState } from 'react'
import { ArrowLeft, ChevronDown, Clock3, Crown, RefreshCw, Shield, Swords, Trophy, Users, X } from 'lucide-react'
import api from '../../api/client'
import { MedalBadges } from './MedalShowcase'
import { BossEmblem } from './BossEmblem'
import { WarriorEmblem } from './WarriorEmblem'

const modes = [
  { value: 'DUEL_1V1', label: 'Duelo 1 vs 1', description: 'Un reto directo entre dos amigos.' },
  { value: 'COLISEUM_GROUP', label: 'Coliseo Grupal', description: 'Compite en una tabla de hasta 10 guerreros.' },
  { value: 'COOP_BOSS', label: 'Jefe Cooperativo', description: 'Suma esfuerzos para vencer a un jefe mitológico.' },
  { value: 'SQUAD_WAR', label: 'Guerra de Escuadrones', description: 'Equipos libres 1v3, 2v4 o 3v5; puntaje justo por promedio.' },
]
const metrics = [
  { value: 'ACTIVE_KCAL', label: 'Calorías de Entreno', description: 'Calorías activas registradas en tus entrenamientos.' },
  { value: 'CALORIE_PRECISION', label: 'Precisión Calórica', description: '100/50 puntos por acercarte a tu propia meta; menos de 1200 kcal no suma. Nunca se premia comer menos.' },
  { value: 'WORKOUT_MINUTES', label: 'Minutos de Gym', description: 'Minutos totales de ejercicio registrados.' },
  { value: 'CONSISTENCY_DAYS', label: 'Constancia Diaria', description: '100 puntos por cada día con comida o entrenamiento registrado.' },
]
const fallbackBosses = [
  { code: 'COLOSSUS', name: 'Coloso de Rodas', tier: 'BEAST', hp_multiplier: 1, is_unlocked: true },
  { code: 'MINOTAUR', name: 'Minotauro de Creta', tier: 'BEAST', hp_multiplier: 1.05, is_unlocked: true },
  { code: 'SPHINX', name: 'Esfinge de Giza', tier: 'BEAST', hp_multiplier: 1.1, is_unlocked: true },
]
const presets = [
  '¡A entrenar, no te quedes atrás!',
  '¡Buen ritmo, guerrero! Sigue así',
  '¡Te estoy alcanzando en la Arena!',
  '¡Un último golpe contra el Jefe!',
]
const modeNames = Object.fromEntries(modes.map(({ value, label }) => [value, label]))
const metricNames = Object.fromEntries(metrics.map(({ value, label }) => [value, label]))
const bossNames = {
  COLOSSUS: 'Coloso de Rodas',
  MINOTAUR: 'Minotauro de Creta',
  SPHINX: 'Esfinge de Giza',
  AMARU: 'Amaru de los Andes',
  CIPACTLI: 'Cipactli Primordial',
  FENRIR: 'Fenrir el Devorador',
  SUPAY: 'Supay / Inti de Fuego',
  HUITZILOPOCHTLI: 'Huitzilopochtli',
  ARES: 'Ares, Dios de la Guerra',
  RA_SUPREME: 'Ra Supremo',
}
const difficultyLabels = {
  WARRIOR: 'Guerrero',
  ELITE: 'Élite',
  TITAN: 'Titán',
}
const difficultyMultipliers = { WARRIOR: 1, ELITE: 1.35, TITAN: 1.7 }
const dailyReferences = {
  ACTIVE_KCAL: 450,
  WORKOUT_MINUTES: 45,
  CALORIE_PRECISION: { WARRIOR: 80, ELITE: 90, TITAN: 95 },
  CONSISTENCY_DAYS: { WARRIOR: 85, ELITE: 95, TITAN: 100 },
}
const civilizationNames = {
  ROME: 'Roma',
  GREECE: 'Grecia',
  EGYPT: 'Egipto',
  INCA: 'Inca',
  AZTEC: 'Azteca',
  NORSE: 'Nórdica',
}
const numberFormat = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 1 })

function errorMessage(error, fallback) {
  return error.response?.data?.error?.message || fallback
}

function suggestedBossTarget(metric, duration, participantCount, difficulty, boss) {
  const teamDays = duration * participantCount
  const bossMultiplier = Number(boss?.hp_multiplier) || 1
  if (metric === 'ACTIVE_KCAL' || metric === 'WORKOUT_MINUTES') {
    const dailyCap = metric === 'ACTIVE_KCAL' ? 900 : 120
    const dailyTarget = Math.min(
      dailyCap,
      dailyReferences[metric] * difficultyMultipliers[difficulty] * bossMultiplier,
    )
    return Math.ceil(dailyTarget * teamDays)
  }
  const dailyTarget = dailyReferences[metric][difficulty]
  return Math.min(100 * teamDays, Math.ceil(dailyTarget * bossMultiplier * teamDays))
}

function scoreUnit(metric) {
  if (metric === 'ACTIVE_KCAL') return 'kcal'
  if (metric === 'WORKOUT_MINUTES') return 'min'
  return 'pts'
}

function BattleCreateDialog({
  friends,
  bossCatalog,
  bossProgress,
  onClose,
  onCreated,
  onGoFriends,
}) {
  const [title, setTitle] = useState('')
  const [mode, setMode] = useState('DUEL_1V1')
  const [metric, setMetric] = useState('ACTIVE_KCAL')
  const [duration, setDuration] = useState(7)
  const [selectedFriendships, setSelectedFriendships] = useState([])
  const [teamAssignments, setTeamAssignments] = useState({})
  const [teamAName, setTeamAName] = useState('Legión Carmesí')
  const [teamBName, setTeamBName] = useState('Guardia Obsidiana')
  const bosses = bossCatalog?.length ? bossCatalog : fallbackBosses
  const [boss, setBoss] = useState('COLOSSUS')
  const [difficulty, setDifficulty] = useState('WARRIOR')
  const [bossTargetOverride, setBossTargetOverride] = useState(null)
  const [error, setError] = useState('')
  const [isSaving, setIsSaving] = useState(false)
  const invitedCount = selectedFriendships.length
  const maxFriends = mode === 'DUEL_1V1' ? 1 : 9
  const friendUserId = (friendship) => (
    friendship.user_id
    ?? friendship.warrior_profile.user_id
    ?? friendship.id
  )
  const teamAFriendIds = friends
    .filter((friendship) => teamAssignments[friendUserId(friendship)] === 'A')
    .map(friendUserId)
  const teamBFriendIds = friends
    .filter((friendship) => teamAssignments[friendUserId(friendship)] === 'B')
    .map(friendUserId)
  const teamACount = 1 + teamAFriendIds.length
  const teamBCount = teamBFriendIds.length
  const squadParticipantCount = teamACount + teamBCount
  const isSquadAsymmetric = teamACount !== teamBCount
  const selectedBoss = bosses.find((item) => item.code === boss) || fallbackBosses[0]
  const suggested = suggestedBossTarget(
    metric,
    duration,
    invitedCount + 1,
    difficulty,
    selectedBoss,
  )
  const targetKey = `${metric}-${duration}-${invitedCount}-${difficulty}-${boss}`
  const bossTarget = bossTargetOverride?.key === targetKey
    ? bossTargetOverride.value
    : suggested

  function toggleFriendship(id) {
    const next = selectedFriendships.includes(id)
      ? selectedFriendships.filter((value) => value !== id)
      : selectedFriendships.length < maxFriends
        ? [...selectedFriendships, id]
        : selectedFriendships
    setSelectedFriendships(next)
  }

  async function createBattle(event) {
    event.preventDefault()
    setError('')
    if (mode === 'SQUAD_WAR') {
      if (teamBFriendIds.length === 0) {
        setError('Asigna al menos un amigo al Escuadrón B.')
        return
      }
      if (squadParticipantCount < 3 || squadParticipantCount > 12) {
        setError('Una Guerra de Escuadrones necesita entre 3 y 12 participantes.')
        return
      }
    } else if (mode === 'DUEL_1V1' && selectedFriendships.length !== 1) {
      setError('Elige exactamente un amigo para el duelo.')
      return
    } else if (selectedFriendships.length < 1 || selectedFriendships.length > maxFriends) {
      setError(`Elige entre 1 y ${maxFriends} amigos.`)
      return
    }
    setIsSaving(true)
    try {
      const { data } = await api.post('/arena/battles', {
        title: title.trim(),
        mode,
        metric,
        duration_days: duration,
        ...(mode === 'SQUAD_WAR'
          ? {
            team_a_name: teamAName.trim(),
            team_b_name: teamBName.trim(),
            team_a_friend_ids: teamAFriendIds,
            team_b_friend_ids: teamBFriendIds,
          }
          : { friendship_ids: selectedFriendships }),
        ...(mode === 'COOP_BOSS'
          ? {
            boss_archetype: boss,
            difficulty,
            boss_target_points: Number(bossTarget),
          }
          : {}),
      })
      onCreated(data.id)
    } catch (requestError) {
      setError(errorMessage(requestError, 'No se pudo crear la Arena. Inténtalo nuevamente.'))
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <div
      className="arena-modal-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose()
      }}
    >
      <section
        className="arena-modal arena-battle-create-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="create-battle-heading"
      >
        <header className="arena-section-heading">
          <div className="flex min-w-0 flex-col gap-1">
            <p className="arena-kicker">Diseña tu desafío</p>
            <h2 id="create-battle-heading">Crear Reto / Arena</h2>
          </div>
          <button type="button" className="arena-icon-button" aria-label="Cerrar" onClick={onClose}>
            <X size={18} />
          </button>
        </header>
        <form className="arena-form" onSubmit={createBattle}>
          <label>
            Nombre de la Arena
            <input
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              maxLength={100}
              placeholder="El desafío de esta semana"
              required
            />
          </label>

          <fieldset className="arena-choice-fieldset">
            <legend>Elige el modo</legend>
            <div className="arena-mode-options">
              {modes.map((option) => (
                <label
                  className={`arena-mode-option ${mode === option.value ? 'is-selected' : ''}`}
                  key={option.value}
                >
                  <input
                    type="radio"
                    name="arena-mode"
                    value={option.value}
                    checked={mode === option.value}
                    onChange={() => setMode(option.value)}
                  />
                  <span>{option.label}</span>
                  <small>{option.description}</small>
                </label>
              ))}
            </div>
          </fieldset>

          <label>
            Métrica del reto
            <select
              value={metric}
              onChange={(event) => {
                setMetric(event.target.value)
              }}
            >
              {metrics.map((option) => (
                <option key={option.value} value={option.value}>{option.label}</option>
              ))}
            </select>
            <small className="arena-field-hint">
              {metrics.find((option) => option.value === metric)?.description}
            </small>
          </label>

          <label>
            Duración
            <select
              value={duration}
              onChange={(event) => {
                setDuration(Number(event.target.value))
              }}
            >
              {[3, 7, 14, 30].map((days) => (
                <option value={days} key={days}>{days} días</option>
              ))}
            </select>
          </label>

          {mode === 'COOP_BOSS' && (
            <div className="arena-boss-fields">
              <label>
                Jefe mitológico
                <select value={boss} onChange={(event) => setBoss(event.target.value)}>
                  {bosses.map((item) => (
                    <option
                      value={item.code}
                      key={item.code}
                      disabled={!item.is_unlocked}
                    >
                      {item.name}{item.is_unlocked ? '' : ' · Bloqueado'}
                    </option>
                  ))}
                </select>
                {bossProgress?.boss_victories_count != null && (
                  <small className="arena-field-hint">
                    {bossProgress.gods_unlocked
                      ? 'Jefes Nivel Dios desbloqueados.'
                      : `Desbloqueo Nivel Dios: ${bossProgress.boss_victories_count} victorias · ${bossProgress.gods_unlock_remaining} restantes.`}
                  </small>
                )}
              </label>
              <label>
                Dificultad
                <select
                  value={difficulty}
                  onChange={(event) => setDifficulty(event.target.value)}
                >
                  {Object.entries(difficultyLabels).map(([value, label]) => (
                    <option value={value} key={value}>{label}</option>
                  ))}
                </select>
                <small className="arena-field-hint">
                  La dificultad escala la meta y la experiencia ganada.
                </small>
              </label>
              <label>
                Meta del jefe (puntos)
                <input
                  type="number"
                  min="1"
                  max="10000000"
                  value={bossTarget}
                  onChange={(event) => setBossTargetOverride({
                    key: targetKey,
                    value: event.target.value,
                  })}
                  required
                />
                <small className="arena-field-hint">
                  Sugerida para {invitedCount + 1} guerreros: {numberFormat.format(suggested)} puntos. Puedes ajustarla.
                </small>
              </label>
            </div>
          )}

          {mode === 'SQUAD_WAR' && (
            <section className="arena-squad-setup" aria-label="Configuración de escuadrones">
              <div className="arena-squad-name-fields">
                <label>
                  Escuadrón A · tú
                  <input
                    value={teamAName}
                    onChange={(event) => setTeamAName(event.target.value)}
                    maxLength={50}
                    required
                  />
                </label>
                <label>
                  Escuadrón B
                  <input
                    value={teamBName}
                    onChange={(event) => setTeamBName(event.target.value)}
                    maxLength={50}
                    required
                  />
                </label>
              </div>
              <p className="arena-squad-preview" role="status">
                <strong>{teamACount} vs {teamBCount}</strong>
                {' · '}
                {isSquadAsymmetric ? 'Batalla asimétrica — ' : ''}
                Puntuación por promedio · +25% XP al bando menor si gana
              </p>
            </section>
          )}

          <fieldset className="arena-choice-fieldset">
            <legend>
              {mode === 'SQUAD_WAR'
                ? `Asigna amigos · ${teamACount} vs ${teamBCount}`
                : `Invita amigos (${invitedCount}/${maxFriends})`}
            </legend>
            {friends.length === 0 ? (
              <div className="arena-empty-state">
                <p>Primero necesitas amigos en tu escuadrón para iniciar una Arena.</p>
                <button type="button" className="arena-secondary-button" onClick={onGoFriends}>
                  <Users size={15} /> Ir a Amigos y Escuadrón
                </button>
              </div>
            ) : (
              <div className="arena-friend-picker">
                {friends.map((friendship) => {
                  const warrior = friendship.warrior_profile
                  const checked = selectedFriendships.includes(friendship.id)
                  const assignment = teamAssignments[friendUserId(friendship)] || ''
                  return (
                    <div
                      className={mode === 'SQUAD_WAR'
                        ? 'arena-squad-picker-row'
                        : 'arena-friend-picker-wrapper'}
                      key={friendship.id}
                    >
                      {mode === 'SQUAD_WAR' ? (
                        <>
                          <WarriorEmblem
                            civilization={warrior.civilization}
                            archetype={warrior.archetype}
                            level={warrior.level}
                            size={42}
                          />
                          <span>
                            <strong>{warrior.display_name}</strong>
                            <small>{civilizationNames[warrior.civilization] || warrior.civilization} · Nivel {warrior.level}</small>
                          </span>
                          <select
                            aria-label={`Bando de ${warrior.display_name}`}
                            value={assignment}
                            onChange={(event) => setTeamAssignments((current) => ({
                              ...current,
                              [friendUserId(friendship)]: event.target.value,
                            }))}
                          >
                            <option value="">— No entra</option>
                            <option value="A">Bando A</option>
                            <option value="B">Bando B</option>
                          </select>
                        </>
                      ) : (
                        <label className="arena-friend-picker-option">
                          <input
                            type="checkbox"
                            checked={checked}
                            disabled={!checked && invitedCount >= maxFriends}
                            onChange={() => toggleFriendship(friendship.id)}
                          />
                          <WarriorEmblem
                            civilization={warrior.civilization}
                            archetype={warrior.archetype}
                            level={warrior.level}
                            size={42}
                          />
                          <span>
                            <strong>{warrior.display_name}</strong>
                            <small>{civilizationNames[warrior.civilization] || warrior.civilization} · Nivel {warrior.level}</small>
                          </span>
                        </label>
                      )}
                    </div>
                  )
                })}
              </div>
            )}
          </fieldset>

          {error && <p className="arena-error" role="alert">{error}</p>}
          <div className="arena-dialog-actions">
            <button type="button" className="arena-secondary-button" onClick={onClose}>Cancelar</button>
            <button
              type="submit"
              className="arena-primary-button"
              disabled={isSaving || friends.length === 0}
            >
              {isSaving ? 'Creando…' : 'Crear Arena'}
            </button>
          </div>
        </form>
      </section>
    </div>
  )
}

function ArenaCard({ arena, invitation, onOpen, onInviteAction, onCancel }) {
  const joined = arena.participants.filter((participant) => participant.status === 'JOINED')
  const winners = joined.filter((participant) => participant.is_winner)
  const viewer = arena.participants.find(
    (participant) => participant.id === arena.viewer_participant_id,
  )
  const boss = arena.boss
  const statusLabel = invitation
    ? 'Invitación pendiente'
    : arena.status === 'ACTIVE'
      ? 'En vivo'
      : arena.status === 'PENDING'
        ? 'Pendiente'
        : arena.status === 'COMPLETED'
          ? 'Finalizada'
          : 'Cancelada'
  return (
    <article className={`arena-battle-card ${invitation ? 'arena-battle-card--invitation' : ''}`}>
      <div className="arena-battle-card-main">
        <div className="arena-battle-card-icon">
          {arena.mode === 'COOP_BOSS' ? <Shield size={20} /> : <Swords size={20} />}
        </div>
        <div className="min-w-0 flex-1">
          <div className="arena-battle-card-badges">
            <span className="arena-mode-badge">{modeNames[arena.mode]}</span>
            <span className={`arena-status-badge arena-status-badge--${invitation ? 'pending' : arena.status.toLowerCase()}`}>
              {statusLabel}
            </span>
            <span className="arena-mode-badge arena-mode-badge--metric">{metricNames[arena.metric]}</span>
            {arena.mode === 'SQUAD_WAR' && arena.squad_summary && (
              <span className="arena-mode-badge arena-squad-badge">
                Escuadrones · {arena.squad_summary.team_a.joined_count} vs {arena.squad_summary.team_b.joined_count}
              </span>
            )}
            {arena.mode === 'COOP_BOSS' && arena.difficulty && (
              <span className="arena-mode-badge arena-difficulty-badge">
                {difficultyLabels[arena.difficulty] || arena.difficulty}
              </span>
            )}
            {arena.boss_tier === 'GOD' && (
              <span className="arena-boss-tier-badge arena-boss-tier-badge--god">Nivel Dios</span>
            )}
          </div>
          <h3>{arena.title}</h3>
          <p className="arena-battle-card-meta">
            {arena.status === 'ACTIVE' && (
              <>{arena.days_remaining} {arena.days_remaining === 1 ? 'día' : 'días'} restantes{' · '}</>
            )}
            {arena.status === 'PENDING' && !invitation && <>Esperando que el rival acepte · </>}
            {joined.length} {joined.length === 1 ? 'guerrero unido' : 'guerreros unidos'}
          </p>
          {arena.status === 'COMPLETED' && (
            <p className="arena-battle-result">
              {arena.mode === 'COOP_BOSS'
                ? winners.length > 0 ? 'Jefe derrotado por el escuadrón' : 'El jefe resistió'
                : winners.length > 1
                  ? 'Empate'
                  : winners.length === 1
                    ? `Ganador: ${winners[0].warrior_profile.display_name}`
                    : 'Sin ganador'}
              {' · '}Tu recompensa: +{viewer?.xp_earned || 0} XP
            </p>
          )}
          {arena.position != null && !invitation && (
            <p className="arena-battle-position">
              Tu puesto: <strong>#{arena.position}</strong>
            </p>
          )}
          {boss && (
            <div className="arena-boss-mini">
              <span>{boss.name || bossNames[boss.archetype]} · {numberFormat.format(boss.damage_points)} / {numberFormat.format(boss.target_points)} pts</span>
              <span className="arena-boss-health-track">
                <span style={{ width: `${boss.health_percent}%` }} />
              </span>
            </div>
          )}
          {arena.squad_summary && (
            <div className="arena-squad-card-summary">
              <div>
                <strong>{arena.squad_summary.team_a.name}</strong>
                <span>{numberFormat.format(arena.squad_summary.team_a.avg_score)} prom. · {numberFormat.format(arena.squad_summary.team_a.raw_total)} total</span>
              </div>
              <span aria-hidden="true">VS</span>
              <div>
                <strong>{arena.squad_summary.team_b.name}</strong>
                <span>{numberFormat.format(arena.squad_summary.team_b.avg_score)} prom. · {numberFormat.format(arena.squad_summary.team_b.raw_total)} total</span>
              </div>
            </div>
          )}
        </div>
      </div>
      <div className="arena-battle-card-actions">
        {invitation ? (
          <>
            <button
              type="button"
              className="arena-primary-button"
              onClick={() => onInviteAction(arena.id, 'accept')}
            >
              Aceptar Reto
            </button>
            <button
              type="button"
              className="arena-secondary-button"
              onClick={() => onInviteAction(arena.id, 'decline')}
            >
              Rechazar
            </button>
          </>
        ) : (
          <>
            <button type="button" className="arena-secondary-button" onClick={() => onOpen(arena.id)}>
              Ver Arena
            </button>
            {arena.can_cancel && (
              <button
                type="button"
                className="arena-icon-button"
                aria-label={`Cancelar ${arena.title}`}
                onClick={() => onCancel(arena.id)}
              >
                <X size={16} />
              </button>
            )}
          </>
        )}
      </div>
    </article>
  )
}

function SquadWarBoard({ arena, participants }) {
  const summary = arena.squad_summary
  if (!summary) return null

  const totalAverage = summary.team_a.avg_score + summary.team_b.avg_score
  const teamAWidth = totalAverage > 0
    ? (summary.team_a.avg_score / totalAverage) * 100
    : 50
  const teams = [
    { code: 'A', details: summary.team_a },
    { code: 'B', details: summary.team_b },
  ]

  return (
    <section className="arena-squad-board" aria-labelledby="arena-squad-board-heading">
      <header className="arena-squad-board-heading">
        <div>
          <p className="arena-kicker">Guerra de Escuadrones · promedio por guerrero</p>
          <h3 id="arena-squad-board-heading">Marcador de la batalla</h3>
        </div>
        {summary.leading_team && (
          <span className={`arena-squad-leading arena-squad-leading--${summary.leading_team.toLowerCase()}`}>
            Lidera: {summary.leading_team === 'A' ? summary.team_a.name : summary.team_b.name}
          </span>
        )}
      </header>
      <div className="arena-squad-scoreboard">
        {teams.map(({ code, details }) => (
          <article
            className={`arena-squad-scorecard arena-squad-scorecard--${code.toLowerCase()} ${details.is_winner ? 'is-winner' : ''}`}
            key={code}
          >
            <div className="arena-squad-scorecard-title">
              <span>Escuadrón {code}</span>
              {details.is_winner && <strong>Victoria</strong>}
            </div>
            <h4>{details.name}</h4>
            <strong className="arena-squad-average">
              {numberFormat.format(details.avg_score)}
              <small>promedio</small>
            </strong>
            <p>
              {details.joined_count} {details.joined_count === 1 ? 'activo' : 'activos'}
              {' · '}{numberFormat.format(details.raw_total)} {scoreUnit(arena.metric)} en total
            </p>
            {summary.is_asymmetric && details.is_underdog && (
              <span className="arena-squad-underdog">
                Desventaja numérica · +25% XP si gana
              </span>
            )}
          </article>
        ))}
      </div>
      <div
        className="arena-squad-tug-track"
        role="img"
        aria-label={`Promedio: ${summary.team_a.name} ${numberFormat.format(summary.team_a.avg_score)} a ${summary.team_b.name} ${numberFormat.format(summary.team_b.avg_score)}`}
      >
        <span className="arena-squad-tug-team-a" style={{ width: `${teamAWidth}%` }} />
      </div>
      <div className="arena-squad-rosters">
        {teams.map(({ code, details }) => {
          const roster = participants
            .filter((participant) => (
              participant.team === code && participant.status !== 'DECLINED'
            ))
            .sort((left, right) => right.score - left.score || left.id - right.id)
          return (
            <section
              className={`arena-squad-roster arena-squad-roster--${code.toLowerCase()}`}
              aria-labelledby={`squad-roster-${code}`}
              key={code}
            >
              <header>
                <h4 id={`squad-roster-${code}`}>{details.name}</h4>
                <span>{details.joined_count} activos · {details.invited_count} invitados</span>
              </header>
              {roster.map((participant) => {
                const warrior = participant.warrior_profile
                const isMvp = participant.user_id === summary.mvp_user_id
                return (
                  <article className="arena-squad-roster-player" key={participant.id}>
                    <WarriorEmblem
                      civilization={warrior.civilization}
                      archetype={warrior.archetype}
                      level={warrior.level}
                      size={42}
                    />
                    <div className="min-w-0 flex-1">
                      <strong>{warrior.display_name}</strong>
                      <small>
                        Nivel {warrior.level}
                        {participant.status === 'INVITED' ? ' · Invitado' : ''}
                      </small>
                    </div>
                    {isMvp && <span className="arena-squad-mvp">MVP</span>}
                    <strong className="arena-squad-player-score">
                      {numberFormat.format(participant.score)} {scoreUnit(arena.metric)}
                    </strong>
                  </article>
                )
              })}
              {roster.length === 0 && (
                <p className="arena-squad-roster-empty">Aún no hay guerreros en este escuadrón.</p>
              )}
            </section>
          )
        })}
      </div>
    </section>
  )
}

function BattleDetail({ arenaId, onBack }) {
  const [arena, setArena] = useState(null)
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')
  const [isRefreshing, setIsRefreshing] = useState(false)
  const [targetParticipant, setTargetParticipant] = useState('all')
  const [isSendingNudge, setIsSendingNudge] = useState(false)

  const refresh = useCallback(async (showSpinner = false) => {
    if (showSpinner) setIsRefreshing(true)
    try {
      const { data } = await api.get(`/arena/battles/${arenaId}`)
      setArena(data)
      setError('')
    } catch (requestError) {
      setError(errorMessage(requestError, 'No se pudo actualizar la Arena.'))
    } finally {
      if (showSpinner) setIsRefreshing(false)
    }
  }, [arenaId])

  useEffect(() => {
    let intervalId = null
    const startPolling = () => {
      if (intervalId !== null) return
      void refresh()
      intervalId = window.setInterval(() => {
        void refresh()
      }, 15_000)
    }
    const handleVisibilityChange = () => {
      if (document.visibilityState === 'visible') {
        startPolling()
      } else if (intervalId !== null) {
        window.clearInterval(intervalId)
        intervalId = null
      }
    }
    const firstRefreshId = window.setTimeout(handleVisibilityChange, 0)
    document.addEventListener('visibilitychange', handleVisibilityChange)
    return () => {
      window.clearTimeout(firstRefreshId)
      if (intervalId !== null) window.clearInterval(intervalId)
      document.removeEventListener('visibilitychange', handleVisibilityChange)
    }
  }, [refresh])

  const joined = useMemo(
    () => arena?.participants.filter((participant) => participant.status === 'JOINED') || [],
    [arena],
  )
  const viewer = arena?.participants.find(
    (participant) => participant.id === arena.viewer_participant_id,
  )
  const rival = joined.find((participant) => participant.id !== viewer?.id)
  const maxScore = Math.max(1, ...joined.map((participant) => participant.score))

  async function sendNudge(message, targetScope = 'ALL') {
    setError('')
    setFeedback('')
    setIsSendingNudge(true)
    try {
      await api.post(`/arena/battles/${arenaId}/nudge`, {
        message,
        ...(arena.mode === 'SQUAD_WAR' && targetScope !== 'ALL'
          ? { target_scope: targetScope }
          : {}),
        ...(targetParticipant !== 'all'
          ? { target_participant_id: Number(targetParticipant) }
          : {}),
      })
      setFeedback('¡Ánimo enviado!')
      await refresh()
    } catch (requestError) {
      setError(errorMessage(requestError, 'No se pudo enviar el ánimo.'))
    } finally {
      setIsSendingNudge(false)
    }
  }

  async function respondToInvitation(action) {
    setError('')
    try {
      await api.post(`/arena/battles/${arenaId}/${action}`)
      if (action === 'decline') {
        await onBack()
        return
      }
      setFeedback('Aceptaste el reto. ¡La Arena está en vivo!')
      await refresh()
    } catch (requestError) {
      setError(errorMessage(requestError, 'No se pudo responder a la invitación.'))
    }
  }

  if (!arena) {
    return (
      <section className="arena-battle-detail">
        <button type="button" className="arena-secondary-button" onClick={onBack}>
          <ArrowLeft size={16} /> Volver a Arenas
        </button>
        {error
          ? <p className="arena-error arena-feedback" role="alert">{error}</p>
          : <p role="status" className="arena-detail-loading">Cargando Arena…</p>}
      </section>
    )
  }

  return (
    <section className="arena-battle-detail">
      <header className="arena-detail-header">
        <button type="button" className="arena-secondary-button" onClick={onBack}>
          <ArrowLeft size={16} /> Volver
        </button>
        <div className="arena-detail-heading">
          <div className="arena-battle-card-badges arena-detail-badges">
            <span className="arena-mode-badge">{modeNames[arena.mode]}</span>
            <span className="arena-mode-badge arena-mode-badge--metric">{metricNames[arena.metric]}</span>
            {arena.difficulty && (
              <span className="arena-mode-badge arena-difficulty-badge">
                {difficultyLabels[arena.difficulty] || arena.difficulty}
              </span>
            )}
            {arena.boss_tier === 'GOD' && (
              <span className="arena-boss-tier-badge arena-boss-tier-badge--god">Nivel Dios</span>
            )}
          </div>
          <h2>{arena.title}</h2>
          <p className={`arena-status-badge arena-detail-status arena-status-badge--${arena.status.toLowerCase()}`}>
            {arena.status === 'ACTIVE'
              ? <><span className="arena-live-dot" /> En vivo · {arena.days_remaining} {arena.days_remaining === 1 ? 'día' : 'días'} restantes</>
              : arena.status === 'PENDING'
                ? 'Esperando respuesta del rival'
                : arena.status === 'COMPLETED'
                  ? 'Arena finalizada'
                  : 'Arena cancelada'}
          </p>
        </div>
        <button
          type="button"
          className="arena-icon-button"
          aria-label="Actualizar Arena"
          disabled={isRefreshing}
          onClick={() => refresh(true)}
        >
          <RefreshCw size={17} className={isRefreshing ? 'animate-spin' : ''} />
        </button>
      </header>

      {error && <p className="arena-error arena-feedback" role="alert">{error}</p>}
      {feedback && <p className="arena-success arena-feedback" role="status">{feedback}</p>}
      {viewer?.status === 'INVITED' && (
        <section className="arena-invitation-response">
          <p>Te invitaron a participar en esta Arena.</p>
          <div>
            <button
              type="button"
              className="arena-primary-button"
              onClick={() => respondToInvitation('accept')}
            >
              Aceptar Reto
            </button>
            <button
              type="button"
              className="arena-secondary-button"
              onClick={() => respondToInvitation('decline')}
            >
              Rechazar
            </button>
          </div>
        </section>
      )}

      {arena.mode === 'DUEL_1V1' && (
        <section className="arena-versus-card" aria-label="Marcador del duelo">
          {[viewer, rival].map((participant, index) => participant ? (
            <article className={`arena-versus-player ${index === 0 ? 'arena-versus-player--left' : ''}`} key={participant.id}>
              <WarriorEmblem
                civilization={participant.warrior_profile.civilization}
                archetype={participant.warrior_profile.archetype}
                level={participant.warrior_profile.level}
                size={76}
              />
              <p>{participant.warrior_profile.display_name}</p>
              <small>Nivel {participant.warrior_profile.level}</small>
              <MedalBadges medals={participant.warrior_profile.featured_medals || []} />
              <strong>{numberFormat.format(participant.score)} <small>{scoreUnit(arena.metric)}</small></strong>
              <span className="arena-score-track">
                <span style={{ width: `${(participant.score / maxScore) * 100}%` }} />
              </span>
            </article>
          ) : (
            <article className="arena-versus-player arena-versus-waiting" key={`waiting-${index}`}>
              <Users size={32} />
              <p>Esperando rival</p>
            </article>
          ))}
          <span className="arena-versus-label">VS</span>
        </section>
      )}

      {arena.mode === 'COLISEUM_GROUP' && (
        <section className="arena-leaderboard" aria-labelledby="arena-leaderboard-heading">
          <h3 id="arena-leaderboard-heading"><Trophy size={18} /> Tabla del Coliseo</h3>
          {arena.participants.map((participant) => {
            const rank = participant.status === 'JOINED'
              ? 1 + joined.filter((other) => other.score > participant.score).length
              : null
            return (
              <article className="arena-leaderboard-row" key={participant.id}>
                <span className={`arena-medal ${rank === 1 ? 'arena-medal--1' : ''}`}>
                  {rank == null ? '—' : `#${rank}`}
                </span>
              <WarriorEmblem
                civilization={participant.warrior_profile.civilization}
                archetype={participant.warrior_profile.archetype}
                level={participant.warrior_profile.level}
                size={46}
              />
              <div className="min-w-0 flex-1">
                <strong>{participant.warrior_profile.display_name}</strong>
                <small>
                  {civilizationNames[participant.warrior_profile.civilization]
                    || participant.warrior_profile.civilization}
                  {' · '}Nivel {participant.warrior_profile.level}
                </small>
                <MedalBadges medals={participant.warrior_profile.featured_medals || []} />
                <span className="arena-score-track">
                  <span style={{ width: `${(participant.score / maxScore) * 100}%` }} />
                </span>
              </div>
              <strong className="arena-leaderboard-score">
                {participant.status === 'JOINED'
                  ? `${numberFormat.format(participant.score)} ${scoreUnit(arena.metric)}`
                  : 'Invitado'}
              </strong>
              </article>
            )
          })}
        </section>
      )}

      {arena.mode === 'COOP_BOSS' && (
        <section className="arena-boss-card" aria-labelledby="arena-boss-heading">
          <div className="arena-boss-art">
            <BossEmblem
              archetype={arena.boss.archetype}
              name={arena.boss.name || bossNames[arena.boss.archetype]}
              tier={arena.boss.tier || arena.boss_tier}
              size={104}
            />
          </div>
          <div className="arena-boss-details">
            <p className="arena-kicker">
              Jefe cooperativo · {arena.boss.tier === 'GOD' ? 'Nivel Dios' : 'Bestia'}
            </p>
            <h3 id="arena-boss-heading">{arena.boss.name || bossNames[arena.boss.archetype]}</h3>
            {arena.boss.title_epithet && <p className="arena-boss-epithet">{arena.boss.title_epithet}</p>}
            {arena.boss.lore_short && <p>{arena.boss.lore_short}</p>}
            <p>{numberFormat.format(arena.boss.remaining_points)} de {numberFormat.format(arena.boss.target_points)} puntos de vida restantes</p>
            {arena.difficulty_target && (
              <p className="arena-boss-target-hint">
                Meta diaria sugerida: {numberFormat.format(arena.difficulty_target.daily)} {arena.difficulty_target.unit} por guerrero · {difficultyLabels[arena.difficulty]}
              </p>
            )}
            <div
              className="arena-boss-health-track arena-boss-health-track--large"
              role="progressbar"
              aria-label="Vida restante del jefe"
              aria-valuenow={Math.round(arena.boss.health_percent)}
              aria-valuemin={0}
              aria-valuemax={100}
            >
              <span style={{ width: `${arena.boss.health_percent}%` }} />
            </div>
            <p className="arena-boss-damage">
              Daño del escuadrón: {numberFormat.format(arena.boss.damage_points)} / {numberFormat.format(arena.boss.target_points)}
            </p>
          </div>
          <div className="arena-boss-contributions">
            {joined.map((participant) => (
              <article key={participant.id}>
                <WarriorEmblem
                  civilization={participant.warrior_profile.civilization}
                  archetype={participant.warrior_profile.archetype}
                  level={participant.warrior_profile.level}
                  size={42}
                />
                <span>{participant.warrior_profile.display_name}</span>
                <MedalBadges medals={participant.warrior_profile.featured_medals || []} />
                <strong>{numberFormat.format(participant.score)} {scoreUnit(arena.metric)}</strong>
              </article>
            ))}
          </div>
        </section>
      )}

      {arena.mode === 'SQUAD_WAR' && (
        <SquadWarBoard arena={arena} participants={arena.participants} />
      )}

      {arena.status === 'ACTIVE' && joined.length > 1 && (
        <section className="arena-nudge-panel" aria-labelledby="arena-nudge-heading">
          <div className="arena-section-heading">
            <div>
              <p className="arena-kicker">Un toque basta</p>
              <h3 id="arena-nudge-heading">Barra de aliento</h3>
            </div>
            {arena.mode !== 'SQUAD_WAR' && (
              <select
                aria-label="Destinatario del ánimo"
                value={targetParticipant}
                onChange={(event) => setTargetParticipant(event.target.value)}
              >
                <option value="all">Toda la escuadra</option>
                {joined.filter((participant) => participant.id !== viewer?.id).map((participant) => (
                  <option value={participant.id} key={participant.id}>
                    {participant.warrior_profile.display_name}
                  </option>
                ))}
              </select>
            )}
          </div>
          {arena.mode === 'SQUAD_WAR' ? (
            <div className="arena-squad-nudge-groups">
              <section>
                <h4>Alentar a mi escuadrón</h4>
                {presets.slice(0, 2).map((preset) => (
                  <button
                    type="button"
                    className="arena-nudge-chip"
                    key={preset}
                    disabled={isSendingNudge}
                    onClick={() => sendNudge(preset, 'ALLY_TEAM')}
                  >
                    {preset}
                  </button>
                ))}
              </section>
              <section>
                <h4>Provocar al rival</h4>
                {presets.slice(2).map((preset) => (
                  <button
                    type="button"
                    className="arena-nudge-chip"
                    key={preset}
                    disabled={isSendingNudge}
                    onClick={() => sendNudge(preset, 'ENEMY_TEAM')}
                  >
                    {preset}
                  </button>
                ))}
              </section>
            </div>
          ) : (
            <div className="arena-nudge-presets">
              {presets.map((preset) => (
                <button
                  type="button"
                  className="arena-nudge-chip"
                  key={preset}
                  disabled={isSendingNudge}
                  onClick={() => sendNudge(preset)}
                >
                  {preset}
                </button>
              ))}
            </div>
          )}
          <p className="arena-field-hint">Puedes enviar un ánimo por Arena cada 15 minutos.</p>
        </section>
      )}

      {arena.feed?.length > 0 && (
        <section className="arena-feed" aria-labelledby="arena-feed-heading">
          <h3 id="arena-feed-heading"><Clock3 size={18} /> Feed de Batalla</h3>
          <ol>
            {arena.feed.map((event) => (
              <li key={event.id} className={`arena-feed-event arena-feed-event--${event.kind.toLowerCase()}`}>
                <span className="arena-feed-marker" />
                <div>
                  <p>{event.message}</p>
                  <time dateTime={event.created_at}>
                    {new Intl.DateTimeFormat('es-PE', {
                      dateStyle: 'medium',
                      timeStyle: 'short',
                    }).format(new Date(event.created_at))}
                  </time>
                </div>
              </li>
            ))}
          </ol>
        </section>
      )}

      {arena.status === 'COMPLETED' && (
        <section className="arena-finished-summary" role="status">
          <Crown size={20} />
          <p>
            {arena.participants.some((participant) => participant.is_winner)
              ? `XP ganado: ${numberFormat.format(viewer?.xp_earned || 0)}`
              : 'Arena finalizada. Sigue sumando constancia para el próximo reto.'}
          </p>
        </section>
      )}
    </section>
  )
}

export function ArenaBattles({
  friends,
  bossCatalog,
  bossProgress,
  battleId,
  onOpenBattle,
  onCloseBattle,
  onGoFriends,
}) {
  const [battles, setBattles] = useState({ invitations: [], active: [], completed: [] })
  const [isLoading, setIsLoading] = useState(true)
  const [isCreating, setIsCreating] = useState(false)
  const [showCompleted, setShowCompleted] = useState(false)
  const [error, setError] = useState('')

  const loadBattles = useCallback(async () => {
    setError('')
    try {
      const { data } = await api.get('/arena/battles')
      setBattles({
        invitations: data.invitations || [],
        active: data.active || [],
        completed: data.completed || [],
      })
    } catch (requestError) {
      setError(errorMessage(requestError, 'No se pudieron cargar las Arenas.'))
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    if (battleId) return undefined
    const timerId = window.setTimeout(() => {
      void loadBattles()
    }, 0)
    return () => window.clearTimeout(timerId)
  }, [battleId, loadBattles])

  async function handleInvitation(arenaId, action) {
    setError('')
    try {
      await api.post(`/arena/battles/${arenaId}/${action}`)
      await loadBattles()
    } catch (requestError) {
      setError(errorMessage(requestError, 'No se pudo responder a la invitación.'))
    }
  }

  async function cancelBattle(arenaId) {
    setError('')
    try {
      await api.post(`/arena/battles/${arenaId}/cancel`)
      await loadBattles()
    } catch (requestError) {
      setError(errorMessage(requestError, 'No se pudo cancelar la Arena.'))
    }
  }

  async function createdBattle(arenaId) {
    setIsCreating(false)
    await loadBattles()
    onOpenBattle(arenaId)
  }

  function backToBattles() {
    onCloseBattle()
  }

  if (battleId) {
    return (
      <BattleDetail
        key={battleId}
        arenaId={battleId}
        onBack={backToBattles}
      />
    )
  }

  return (
    <section className="arena-battles-section" aria-label="Arenas de Batalla">
      <header className="arena-battle-list-heading">
        <div>
          <p className="arena-kicker">Desafíos que suman hábitos</p>
          <h2>Arenas de Batalla</h2>
        </div>
        <button type="button" className="arena-primary-button" onClick={() => setIsCreating(true)}>
          <Swords size={16} /> Crear Reto / Arena
        </button>
      </header>
      {error && <p className="arena-error arena-feedback" role="alert">{error}</p>}
      {isLoading ? (
        <p className="arena-detail-loading" role="status">Cargando tus Arenas…</p>
      ) : (
        <>
          {battles.invitations.length > 0 && (
            <section className="arena-list-section" aria-labelledby="battle-invitations-heading">
              <h3 id="battle-invitations-heading">Invitaciones recibidas</h3>
              {battles.invitations.map((arena) => (
                <ArenaCard
                  key={arena.id}
                  arena={arena}
                  invitation
                  onInviteAction={handleInvitation}
                  onOpen={onOpenBattle}
                  onCancel={cancelBattle}
                />
              ))}
            </section>
          )}
          <section className="arena-list-section" aria-labelledby="active-battles-heading">
            <h3 id="active-battles-heading">Arenas Activas</h3>
            {battles.active.length > 0 ? (
              battles.active.map((arena) => (
                <ArenaCard
                  key={arena.id}
                  arena={arena}
                  onOpen={onOpenBattle}
                  onInviteAction={handleInvitation}
                  onCancel={cancelBattle}
                />
              ))
            ) : (
              <div className="arena-empty-state arena-battles-empty">
                <span className="arena-coming-icon"><Trophy size={23} /></span>
                <h3>Tu próxima hazaña empieza aquí</h3>
                <p>Invita a tus amigos a un duelo, reúne un Coliseo o enfréntense a un jefe mitológico.</p>
              </div>
            )}
          </section>
          {battles.completed.length > 0 && (
            <section className="arena-list-section arena-completed-section">
              <button
                type="button"
                className="arena-completed-toggle"
                aria-expanded={showCompleted}
                onClick={() => setShowCompleted((shown) => !shown)}
              >
                <span>Batallas Finalizadas ({battles.completed.length})</span>
                <ChevronDown size={18} className={showCompleted ? 'rotate-180' : ''} />
              </button>
              {showCompleted && battles.completed.map((arena) => (
                <ArenaCard
                  key={arena.id}
                  arena={arena}
                  onOpen={onOpenBattle}
                  onInviteAction={handleInvitation}
                  onCancel={cancelBattle}
                />
              ))}
            </section>
          )}
        </>
      )}
      {isCreating && (
        <BattleCreateDialog
          friends={friends}
          bossCatalog={bossCatalog}
          bossProgress={bossProgress}
          onClose={() => setIsCreating(false)}
          onCreated={createdBattle}
          onGoFriends={() => {
            setIsCreating(false)
            onGoFriends()
          }}
        />
      )}
    </section>
  )
}
