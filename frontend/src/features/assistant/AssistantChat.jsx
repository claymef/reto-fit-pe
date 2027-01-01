import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Activity, ArrowLeft, Bot, Check, Menu, MessageSquarePlus, Pencil, Send, Trash2, UserRound, X } from 'lucide-react'
import api from '../../api/client'

function errorMessage(error, fallback) {
  return error.response?.data?.error?.message || fallback
}

function renderInline(text, keyPrefix) {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, index) => (
    part.startsWith('**') && part.endsWith('**')
      ? <strong key={`${keyPrefix}-${index}`}>{part.slice(2, -2)}</strong>
      : part
  ))
}

function AssistantContent({ content }) {
  const blocks = []
  let listItems = []
  const flushList = () => {
    if (!listItems.length) return
    blocks.push(
      <ul key={`list-${blocks.length}`} className="my-2 list-disc space-y-1 pl-5">
        {listItems.map((line, index) => <li key={index}>{renderInline(line, `item-${blocks.length}-${index}`)}</li>)}
      </ul>,
    )
    listItems = []
  }

  content.split('\n').forEach((line) => {
    const listMatch = line.match(/^\s*[-*]\s+(.+)/)
    if (listMatch) {
      listItems.push(listMatch[1])
      return
    }
    flushList()
    if (line.trim()) {
      blocks.push(<p key={`line-${blocks.length}`}>{renderInline(line, `line-${blocks.length}`)}</p>)
    }
  })
  flushList()
  return <div className="assistant-message-content space-y-2">{blocks}</div>
}

export function AssistantChat() {
  const [message, setMessage] = useState('')
  const [messages, setMessages] = useState([])
  const [sessions, setSessions] = useState([])
  const [selectedSessionId, setSelectedSessionId] = useState(null)
  const [editingSessionId, setEditingSessionId] = useState(null)
  const [titleDraft, setTitleDraft] = useState('')
  const [error, setError] = useState('')
  const [isLoadingSessions, setIsLoadingSessions] = useState(true)
  const [isLoadingMessages, setIsLoadingMessages] = useState(false)
  const [isSending, setIsSending] = useState(false)
  const [busySessionId, setBusySessionId] = useState(null)
  const [isCreatingSession, setIsCreatingSession] = useState(false)
  const [isSidebarOpen, setIsSidebarOpen] = useState(false)
  const textareaRef = useRef(null)

  useEffect(() => {
    let active = true
    async function loadSessions() {
      try {
        const { data } = await api.get('/assistant/sessions')
        if (active) setSessions(data.results)
      } catch (requestError) {
        if (active) setError(errorMessage(requestError, 'No se pudo cargar el historial de conversaciones.'))
      } finally {
        if (active) setIsLoadingSessions(false)
      }
    }
    loadSessions()
    return () => { active = false }
  }, [])

  async function handleSelectSession(session) {
    if (isLoadingMessages || isSending) return
    setError('')
    setSelectedSessionId(session.id)
    setMessages([])
    setIsSidebarOpen(false)
    setIsLoadingMessages(true)
    try {
      const { data } = await api.get(`/assistant/sessions/${session.id}/messages`)
      setMessages(data.results)
      setSessions((current) => current.map((item) => item.id === session.id ? data.session : item))
    } catch (requestError) {
      setError(errorMessage(requestError, 'No se pudo cargar esta conversación.'))
    } finally {
      setIsLoadingMessages(false)
    }
  }

  async function handleCreateSession() {
    setError('')
    setIsCreatingSession(true)
    try {
      const { data } = await api.post('/assistant/sessions', {})
      setSessions((current) => [data, ...current])
      setSelectedSessionId(data.id)
      setMessages([])
      setEditingSessionId(null)
      setIsSidebarOpen(false)
    } catch (requestError) {
      setError(errorMessage(requestError, 'No se pudo crear una conversación.'))
    } finally {
      setIsCreatingSession(false)
    }
  }

  function startRename(session) {
    setError('')
    setEditingSessionId(session.id)
    setTitleDraft(session.title)
  }

  async function handleRenameSession(event, session) {
    event.preventDefault()
    const title = titleDraft.trim()
    if (!title || busySessionId != null) return
    setError('')
    setBusySessionId(session.id)
    try {
      const { data } = await api.patch(`/assistant/sessions/${session.id}`, { title })
      setSessions((current) => current.map((item) => item.id === session.id ? data : item))
      setEditingSessionId(null)
    } catch (requestError) {
      setError(errorMessage(requestError, 'No se pudo renombrar la conversación.'))
    } finally {
      setBusySessionId(null)
    }
  }

  async function handleDeleteSession(session) {
    setError('')
    setBusySessionId(session.id)
    try {
      await api.delete(`/assistant/sessions/${session.id}`)
      setSessions((current) => current.filter((item) => item.id !== session.id))
      if (selectedSessionId === session.id) {
        setSelectedSessionId(null)
        setMessages([])
      }
      if (editingSessionId === session.id) setEditingSessionId(null)
    } catch (requestError) {
      setError(errorMessage(requestError, 'No se pudo eliminar la conversación.'))
    } finally {
      setBusySessionId(null)
    }
  }

  async function handleSubmit(event) {
    event.preventDefault()
    const submittedMessage = message.trim()
    if (!submittedMessage || isSending) return
    setError('')
    setIsSending(true)
    try {
      let sessionId = selectedSessionId
      if (sessionId == null) {
        const { data: session } = await api.post('/assistant/sessions', {})
        sessionId = session.id
        setSelectedSessionId(sessionId)
        setSessions((current) => [session, ...current])
      }
      const { data } = await api.post(`/assistant/sessions/${sessionId}/messages`, {
        message: submittedMessage,
      })
      setMessages((current) => [...current, ...data.messages])
      setSessions((current) => [
        data.session,
        ...current.filter((session) => session.id !== data.session.id),
      ])
      setMessage('')
      setEditingSessionId(null)
      textareaRef.current?.focus()
    } catch (requestError) {
      setError(errorMessage(requestError, 'No se pudo enviar tu consulta. Inténtalo nuevamente.'))
    } finally {
      setIsSending(false)
    }
  }

  const selectedSession = sessions.find((session) => session.id === selectedSessionId)

  return (
    <main className="assistant-page mx-auto flex min-h-screen max-w-6xl flex-col px-4 py-5 sm:px-8 sm:py-8">
      <header className="page-brand-header mb-6 flex items-center justify-between gap-3">
        <Link to="/" className="flex items-center gap-3">
          <span className="grid size-11 place-items-center rounded-2xl bg-[#176b49] text-white"><Activity size={21} /></span>
          <span><span className="block text-base font-bold text-stone-900">RetoFit PE</span><span className="block text-xs text-stone-500">Asistente personal</span></span>
        </Link>
        <div className="flex items-center gap-2">
          <button type="button" onClick={() => setIsSidebarOpen((open) => !open)} aria-label="Menú de conversaciones" aria-expanded={isSidebarOpen} className="grid size-10 place-items-center rounded-xl border border-stone-200 bg-white text-stone-600 lg:hidden">
            {isSidebarOpen ? <X size={17} /> : <Menu size={17} />}
          </button>
          <Link to="/" className="inline-flex items-center gap-2 rounded-xl border border-stone-200 bg-white px-3 py-2.5 text-sm text-stone-600"><ArrowLeft size={16} /> Panel diario</Link>
        </div>
      </header>

      <section className="assistant-intro mb-5 rounded-[1.75rem] bg-[#174b36] p-5 text-white sm:p-7">
        <p className="text-xs font-bold uppercase tracking-[0.17em] text-lime-200">Ideas para tu día</p>
        <h1 className="mt-2 text-2xl font-semibold sm:text-3xl">Conversemos sobre tu progreso</h1>
        <p className="mt-2 text-sm text-white/75">Las respuestas usan tu perfil, alergias, rutina y resumen de hoy.</p>
      </section>

      <div className="assistant-layout grid flex-1 gap-4 lg:grid-cols-[17rem_minmax(0,1fr)]">
        <aside aria-label="Historial de conversaciones" className={`assistant-history ${isSidebarOpen ? 'block' : 'hidden'} rounded-[1.5rem] border border-stone-100 bg-white p-3 shadow-sm lg:block`}>
          <div className="mb-3 flex items-center justify-between gap-2 px-1">
            <h2 className="text-sm font-semibold text-stone-800">Tus conversaciones</h2>
            <button type="button" onClick={handleCreateSession} disabled={isCreatingSession || isLoadingSessions || isSending} aria-label="Nuevo chat" className="inline-flex items-center gap-1.5 rounded-lg bg-[#176b49] px-2.5 py-2 text-xs font-semibold text-white disabled:opacity-50">
              <MessageSquarePlus size={14} /> Nuevo chat
            </button>
          </div>
          {isLoadingSessions ? (
            <div role="status" aria-label="Cargando historial" className="space-y-2 px-2 py-4"><div className="skeleton skeleton-line" /><div className="skeleton skeleton-line w-2/3" /></div>
          ) : sessions.length === 0 ? (
            <p className="px-2 py-4 text-xs leading-5 text-stone-500">Aún no tienes conversaciones guardadas.</p>
          ) : (
            <ul className="space-y-1">
              {sessions.map((session) => (
                <li key={session.id} className={`rounded-xl p-1 ${selectedSessionId === session.id ? 'bg-green-50' : 'hover:bg-stone-50'}`}>
                  {editingSessionId === session.id ? (
                    <form onSubmit={(event) => handleRenameSession(event, session)} className="flex items-center gap-1">
                      <input autoFocus aria-label="Nuevo título" maxLength={120} value={titleDraft} onChange={(event) => setTitleDraft(event.target.value)} className="min-w-0 flex-1 rounded-lg border border-stone-200 px-2 py-2 text-xs" />
                      <button type="submit" disabled={!titleDraft.trim() || busySessionId === session.id} aria-label="Guardar título" className="grid size-8 place-items-center rounded-lg text-green-700 hover:bg-green-100"><Check size={15} /></button>
                      <button type="button" onClick={() => setEditingSessionId(null)} aria-label="Cancelar cambio de título" className="grid size-8 place-items-center rounded-lg text-stone-500 hover:bg-stone-100"><X size={15} /></button>
                    </form>
                  ) : (
                    <div className="flex items-center gap-1">
                      <button type="button" onClick={() => handleSelectSession(session)} disabled={isLoadingMessages || isSending} aria-label={`Abrir ${session.title}`} className="min-w-0 flex-1 truncate rounded-lg px-2 py-2 text-left text-xs font-medium text-stone-700 disabled:opacity-50">
                        {session.title}
                      </button>
                      <button type="button" onClick={() => startRename(session)} disabled={busySessionId != null} aria-label={`Renombrar ${session.title}`} className="grid size-8 shrink-0 place-items-center rounded-lg text-stone-400 hover:bg-stone-100 hover:text-stone-700"><Pencil size={14} /></button>
                      <button type="button" onClick={() => handleDeleteSession(session)} disabled={busySessionId != null} aria-label={`Eliminar ${session.title}`} className="grid size-8 shrink-0 place-items-center rounded-lg text-stone-400 hover:bg-rose-50 hover:text-rose-600"><Trash2 size={14} /></button>
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </aside>

        <section aria-label="Conversación con el asistente" className="assistant-thread flex min-h-[32rem] flex-col rounded-[1.5rem] border border-stone-100 bg-white p-4 shadow-sm sm:p-6">
          <div className="mb-3 flex items-center gap-3 border-b border-stone-100 pb-3">
            <button type="button" onClick={() => setIsSidebarOpen((open) => !open)} aria-label={isSidebarOpen ? 'Cerrar conversaciones' : 'Abrir conversaciones'} aria-expanded={isSidebarOpen} className="grid size-9 shrink-0 place-items-center rounded-xl border border-stone-200 text-stone-500 lg:hidden">
              {isSidebarOpen ? <X size={16} /> : <Menu size={16} />}
            </button>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold text-stone-800">{selectedSession?.title || 'Nuevo chat'}</p>
              <p className="mt-1 text-xs text-stone-500">Tu historial solo es visible para tu cuenta.</p>
            </div>
          </div>
          <div aria-live="polite" className="assistant-messages space-y-4">
            {isLoadingMessages && <p role="status" className="text-sm text-stone-500">Cargando conversación…</p>}
            {!isLoadingMessages && messages.length === 0 && (
              <div className="grid min-h-48 place-items-center text-center">
                <div>
                  <span className="mx-auto grid size-12 place-items-center rounded-2xl bg-green-50 text-[#176b49]"><Bot size={23} /></span>
                  <p className="mt-3 text-sm font-medium text-stone-700">¿Qué te gustaría consultar?</p>
                  <p className="mt-1 text-xs text-stone-500">Tu Coach usa tu perfil y tus registros para orientarte.</p>
                  <div className="mt-4 flex flex-wrap justify-center gap-2">
                    {['Dame una idea de cena alta en proteína', '¿Cómo organizo mi entrenamiento?', 'Resume mi progreso de hoy'].map((suggestion) => (
                      <button key={suggestion} type="button" className="suggestion-chip" onClick={() => { setMessage(suggestion); textareaRef.current?.focus() }}>
                        {suggestion}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            )}
            {messages.map((item) => (
              <article key={item.id} className={`flex gap-3 ${item.role === 'user' ? 'justify-end' : ''}`}>
                {item.role === 'assistant' && <span className="grid size-8 shrink-0 place-items-center rounded-xl bg-green-50 text-[#176b49]"><Bot size={16} /></span>}
                <div className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-6 ${item.role === 'user' ? 'chat-message-user' : 'chat-message-assistant'}`}>
                  {item.role === 'assistant' ? <AssistantContent content={item.content} /> : <p className="whitespace-pre-wrap">{item.content}</p>}
                  {item.role === 'assistant' && item.model_used && <span className="mt-2 inline-flex rounded-full border border-slate-600/40 px-2 py-0.5 text-[9px] text-slate-400">Coach · {item.model_used}</span>}
                </div>
                {item.role === 'user' && <span className="grid size-8 shrink-0 place-items-center rounded-xl bg-stone-100 text-stone-600"><UserRound size={16} /></span>}
              </article>
            ))}
            {isSending && <div role="status" className="flex items-center gap-3 text-xs text-stone-500"><span className="thinking-dots" aria-hidden="true"><i /><i /><i /></span>El Coach está pensando…</div>}
          </div>

          {error && <p role="alert" className="my-3 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</p>}
          <form className="mt-4 border-t border-stone-100 pt-4" onSubmit={handleSubmit}>
            <label htmlFor="assistant-message" className="sr-only">Escribe tu consulta</label>
            <div className="flex items-end gap-2">
              <textarea
                ref={textareaRef}
                id="assistant-message"
                maxLength={10000}
                rows={2}
                value={message}
                onChange={(event) => setMessage(event.target.value)}
                placeholder="Escribe tu consulta…"
                className="min-h-12 flex-1 resize-y rounded-xl border border-stone-200 px-3.5 py-3 text-sm outline-none focus:border-[#3d956a]"
              />
              <button type="submit" disabled={isSending || isLoadingSessions || isLoadingMessages || !message.trim()} aria-label="Enviar consulta" className="grid size-12 shrink-0 place-items-center rounded-xl bg-[#176b49] text-white disabled:cursor-not-allowed disabled:opacity-50"><Send size={18} /></button>
            </div>
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
              <p className="max-w-xl text-[11px] leading-5 text-stone-500">Orientación general, no diagnóstico ni tratamiento médico. Si tienes dudas de salud, consulta a un profesional.</p>
            </div>
          </form>
        </section>
      </div>
    </main>
  )
}
