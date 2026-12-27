import React, { useState } from 'react'
import { Send } from 'lucide-react'
import { apiFetch } from '../api'

const SUGGESTIONS = [
  'Which events require additional monitoring this week?',
  'What potential fraud categories are increasing?',
  'Explain the relationship between the Pongal campaign records.',
  "Generate today's intelligence summary.",
  'Draft a Tamil public awareness notice.',
]

interface Message {
  role: 'user' | 'assistant'
  text: string
  citations?: string[]
  provider?: string
}

export const CopilotPage: React.FC = () => {
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [messages, setMessages] = useState<Message[]>([
    {
      role: 'assistant',
      text: 'KALAM KAVALAN Intelligence Copilot is ready. Ask questions grounded strictly in authorized stored records, events, campaigns, and official notices. Every response cites internal reference IDs.',
      citations: ['SYSTEM-RAG-GROUNDED'],
    },
  ])

  const send = async (qText?: string) => {
    const q = (qText ?? question).trim()
    if (!q || loading) return
    setQuestion('')
    setMessages((m) => [...m, { role: 'user', text: q }])
    setLoading(true)
    try {
      const res = await apiFetch('/copilot/ask', {
        method: 'POST',
        body: JSON.stringify({ question: q }),
      })
      setMessages((m) => [
        ...m,
        { role: 'assistant', text: res.answer, citations: res.citations, provider: res.provider },
      ])
    } catch (e: any) {
      setMessages((m) => [...m, { role: 'assistant', text: `Error: ${e.message}` }])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex h-[calc(100vh-145px)] flex-col gap-3">
      <div>
        <h1 className="text-lg font-semibold">AI Intelligence Copilot (RAG)</h1>
        <p className="text-xs text-kk-muted">
          Retrieval-augmented assistant grounded in internal database records. Refuses unsupported claims and cites evidence IDs.
        </p>
      </div>

      <div className="flex flex-wrap gap-1.5">
        {SUGGESTIONS.map((s) => (
          <button key={s} onClick={() => send(s)} className="rounded border border-kk-border bg-kk-panel px-2.5 py-1 text-[11px] text-kk-muted hover:border-kk-accent hover:text-kk-text">
            {s}
          </button>
        ))}
      </div>

      <div className="kk-card flex-1 space-y-3 overflow-y-auto p-4">
        {messages.map((m, i) => (
          <div key={i} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div
              className={`max-w-[82%] rounded-lg border p-3 text-xs leading-relaxed ${
                m.role === 'user'
                  ? 'border-kk-accent/40 bg-kk-accent/15 text-kk-text'
                  : 'border-kk-border bg-kk-panelAlt text-kk-text'
              }`}
            >
              <div className="whitespace-pre-line">{m.text}</div>
              {m.citations && m.citations.length > 0 && (
                <div className="mt-2 flex flex-wrap items-center gap-1 border-t border-kk-border pt-1.5 font-mono text-[9.5px] text-kk-teal">
                  <span>Refs:</span>
                  {m.citations.map((c) => (
                    <span key={c} className="rounded bg-kk-teal/10 px-1.5 py-0.5">{c}</span>
                  ))}
                  {m.provider && <span className="ml-auto text-kk-muted">via {m.provider}</span>}
                </div>
              )}
            </div>
          </div>
        ))}
        {loading && <div className="text-xs text-kk-muted">Retrieving authorized records and synthesizing response...</div>}
      </div>

      <form
        onSubmit={(e) => { e.preventDefault(); send() }}
        className="flex gap-2"
      >
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about events, risk breakdowns, campaigns, or awareness drafts..."
          className="kk-input"
        />
        <button type="submit" disabled={loading || !question.trim()} className="kk-btn-primary">
          <Send size={13} /> Ask
        </button>
      </form>
    </div>
  )
}
