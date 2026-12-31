import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Activity, ArrowLeft, Bot, Send, Trash2, UserRound } from 'lucide-react'
import api from '../../api/client'

function errorMessage(error) {
  return error.response?.data?.error?.message || 'No se pudo enviar tu consulta. Inténtalo nuevamente.'
}

export function AssistantChat() {
  const [message, setMessage] = useState('')
  const [messages, setMessages] = useState([])
  const [conversationId, setConversationId] = useState(null)
  const [error, setError] = useState('')
  const [isSending, setIsSending] = useState(false)
  const [isDeleting, setIsDeleting] = useState(false)
  const textareaRef = useRef(null)

  async function handleSubmit(event) {
    event.preventDefault()
    const submittedMessage = message.trim()
    if (!submittedMessage || isSending) return
    setError('')
    setIsSending(true)
    try {
      const { data } = await api.post('/assistant/chat', {
        message: submittedMessage,
        ...(conversationId ? { conversation_id: conversationId } : {}),
      })
      setConversationId(data.conversation_id)
      setMessages((current) => [
        ...current,
        { role: 'usuario', content: submittedMessage },
        { role: 'asistente', content: data.answer },
      ])
      setMessage('')
      textareaRef.current?.focus()
    } catch (requestError) {
      setError(errorMessage(requestError))
    } finally {
      setIsSending(false)
    }
  }

  async function handleDeleteConversation() {
    if (!conversationId) return
    setError('')
    setIsDeleting(true)
    try {
      await api.delete(`/assistant/conversations/${conversationId}`)
      setConversationId(null)
      setMessages([])
    } catch (requestError) {
      setError(errorMessage(requestError))
    } finally {
      setIsDeleting(false)
    }
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col px-4 py-5 sm:px-8 sm:py-8">
      <header className="mb-6 flex items-center justify-between gap-3">
        <Link to="/dashboard" className="flex items-center gap-3">
          <span className="grid size-11 place-items-center rounded-2xl bg-[#176b49] text-white"><Activity size={21} /></span>
          <span><span className="block text-base font-bold text-stone-900">RetoFit PE</span><span className="block text-xs text-stone-500">Asistente personal</span></span>
        </Link>
        <Link to="/dashboard" className="inline-flex items-center gap-2 rounded-xl border border-stone-200 bg-white px-3 py-2.5 text-sm text-stone-600"><ArrowLeft size={16} /> Panel diario</Link>
      </header>

      <section className="mb-5 rounded-[1.75rem] bg-[#174b36] p-5 text-white sm:p-7">
        <p className="text-xs font-bold uppercase tracking-[0.17em] text-lime-200">Ideas para tu día</p>
        <h1 className="mt-2 text-2xl font-semibold sm:text-3xl">Conversemos sobre tu progreso</h1>
        <p className="mt-2 text-sm text-white/75">Las respuestas usan tu perfil, alergias, rutina y resumen de hoy.</p>
      </section>

      <section aria-label="Conversación con el asistente" className="flex flex-1 flex-col rounded-[1.5rem] border border-stone-100 bg-white p-4 shadow-sm sm:p-6">
        <div aria-live="polite" className="flex-1 space-y-4">
          {messages.length === 0 && (
            <div className="grid min-h-48 place-items-center text-center">
              <div><span className="mx-auto grid size-12 place-items-center rounded-2xl bg-green-50 text-[#176b49]"><Bot size={23} /></span><p className="mt-3 text-sm font-medium text-stone-700">¿Qué te gustaría consultar?</p><p className="mt-1 text-xs text-stone-500">Por ejemplo, una idea de comida que respete tus alergias.</p></div>
            </div>
          )}
          {messages.map((item, index) => (
            <article key={`${item.role}-${index}`} className={`flex gap-3 ${item.role === 'usuario' ? 'justify-end' : ''}`}>
              {item.role === 'asistente' && <span className="grid size-8 shrink-0 place-items-center rounded-xl bg-green-50 text-[#176b49]"><Bot size={16} /></span>}
              <p className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-6 ${item.role === 'usuario' ? 'bg-[#176b49] text-white' : 'bg-stone-50 text-stone-700'}`}>{item.content}</p>
              {item.role === 'usuario' && <span className="grid size-8 shrink-0 place-items-center rounded-xl bg-stone-100 text-stone-600"><UserRound size={16} /></span>}
            </article>
          ))}
          {isSending && <p role="status" className="text-sm text-stone-500">El asistente está preparando una respuesta…</p>}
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
            <button type="submit" disabled={isSending || !message.trim()} aria-label="Enviar consulta" className="grid size-12 shrink-0 place-items-center rounded-xl bg-[#176b49] text-white disabled:cursor-not-allowed disabled:opacity-50"><Send size={18} /></button>
          </div>
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
            <p className="max-w-xl text-[11px] leading-5 text-stone-500">Orientación general, no diagnóstico ni tratamiento médico. Si tienes dudas de salud, consulta a un profesional.</p>
            {conversationId && <button type="button" onClick={handleDeleteConversation} disabled={isDeleting} className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs text-stone-500 hover:text-rose-700 disabled:opacity-60"><Trash2 size={14} />{isDeleting ? 'Eliminando…' : 'Eliminar conversación'}</button>}
          </div>
        </form>
      </section>
    </main>
  )
}
