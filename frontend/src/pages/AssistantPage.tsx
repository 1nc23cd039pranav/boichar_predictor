/**
 * AssistantPage.tsx - Live multi-turn AgriBiochar AI Assistant for Farmers.
 * Connects to POST /api/chat with conversation history, optional field-scan context,
 * and honest Retry error handling (zero canned mock responses).
 */
import React, { useEffect, useRef, useState } from 'react';
import { API_BASE } from '../api/api';
import { PageHeader } from '../components/layout/PageHeader';
import { Container } from '../components/layout/Container';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';

interface Citation {
  source: string;
  section: string;
  snippet: string;
}

interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations?: Citation[];
  modelUsed?: string;
  timeLabel: string;
}

type StoredAnalysisContext = Record<string, unknown>;

const SUGGESTIONS = [
  'How do I analyze a field photo with automatic crop detection?',
  'What does LCR above 1.4 mean for soil nitrogen and legume rotation?',
  'How should I prepare high-moisture rice straw before pyrolysis?',
  'Compare 450–550 °C vs >600 °C pyrolysis for biochar yield and stability',
  'How does slow pyrolysis reduce PM2.5 compared to open burning?',
];

const INITIAL_ASSISTANT_TEXT =
  'Hello! I am your **AgriBiochar Intelligence Assistant**.\n\n' +
  'Ask me anything about converting post-harvest crop residues into biochar, soil application, ' +
  'LCR / moisture diagnostics, or how to use the **Analyze** live camera & estimation tools.';

function renderInlineFormatting(line: string): React.ReactNode[] {
  const tokens = line.split(/(\*\*.*?\*\*|`[^`]+`)/g);
  return tokens.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return <strong key={idx}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return <code key={idx}>{part.slice(1, -1)}</code>;
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function renderFormattedText(text: string): React.ReactNode {
  const lines = text.split('\n');
  return lines.map((line, i) => {
    const trimmed = line.trim();
    if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
      return (
        <div key={i} style={{ display: 'flex', gap: 8, paddingLeft: 6, marginTop: 2 }}>
          <span aria-hidden="true">•</span>
          <span>{renderInlineFormatting(trimmed.slice(2))}</span>
        </div>
      );
    }
    return (
      <React.Fragment key={i}>
        {renderInlineFormatting(line)}
        {i < lines.length - 1 && <br />}
      </React.Fragment>
    );
  });
}

function formatTimeNow(): string {
  return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

function readStoredAnalysisContext(): StoredAnalysisContext | null {
  try {
    const raw = sessionStorage.getItem('biochar_last_analysis');
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === 'object' ? (parsed as StoredAnalysisContext) : null;
  } catch {
    return null;
  }
}

export const AssistantPage: React.FC = () => {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: 'init',
      role: 'assistant',
      content: INITIAL_ASSISTANT_TEXT,
      timeLabel: '',
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorState, setErrorState] = useState<{ message: string; retryText: string } | null>(null);
  const [analysisContext, setAnalysisContext] = useState<StoredAnalysisContext | null>(() =>
    readStoredAnalysisContext()
  );
  const bottomRef = useRef<HTMLDivElement>(null);
  const msgSeqRef = useRef(0);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const sendMessage = async (text: string, isRetry = false) => {
    const trimmed = text.trim();
    if (!trimmed || loading) return;

    setErrorState(null);

    const historySource = messages.filter((m) => m.id !== 'init');
    const historyPayload = historySource.slice(-14).map((m) => ({
      role: m.role,
      content: m.content,
    }));

    if (!isRetry) {
      msgSeqRef.current += 1;
      const userMsg: Message = {
        id: `u-${msgSeqRef.current}`,
        role: 'user',
        content: trimmed,
        timeLabel: formatTimeNow(),
      };
      setMessages((prev) => [...prev, userMsg]);
      setInput('');
    }
    setLoading(true);

    try {
      const res = await fetch(`${API_BASE}/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: trimmed,
          history: historyPayload,
          ...(analysisContext ? { analysis_context: analysisContext } : {}),
        }),
        signal: AbortSignal.timeout(30000),
      });

      if (!res.ok) {
        const errPayload = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
        throw new Error(errPayload.detail || `Assistant request failed (HTTP ${res.status}).`);
      }

      const payload = (await res.json()) as {
        response?: string;
        citations?: Citation[];
        model_used?: string;
      };
      const replyText = (payload.response || '').trim();
      if (!replyText) {
        throw new Error('Assistant returned an empty response.');
      }

      msgSeqRef.current += 1;
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${msgSeqRef.current}`,
          role: 'assistant',
          content: replyText,
          citations: payload.citations,
          modelUsed: payload.model_used,
          timeLabel: formatTimeNow(),
        },
      ]);
    } catch (err) {
      const detail =
        err instanceof Error ? err.message : 'Unable to reach AI Assistant backend right now.';
      setErrorState({ message: detail, retryText: trimmed });
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      void sendMessage(input);
    }
  };

  const handleClearChat = () => {
    setErrorState(null);
    setMessages([
      {
        id: 'init',
        role: 'assistant',
        content: INITIAL_ASSISTANT_TEXT,
        timeLabel: '',
      },
    ]);
  };

  return (
    <div className="page-content">
      <Container>
        <PageHeader
          eyebrow="Agronomic Companion / AI"
          title="AgriBiochar AI Assistant"
          description="Live multi-turn Gemini agronomy and platform guidance tailored for your farmer workflow."
        />

        <div className="assistant-layout">
          <aside className="assistant-sidebar" aria-label="Suggested topics">
            <h2 className="assistant-sidebar__title">Suggested Questions</h2>
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                type="button"
                className="suggestion-btn"
                disabled={loading}
                onClick={() => void sendMessage(s)}
              >
                {s}
              </button>
            ))}

            {analysisContext && (
              <div
                style={{
                  marginTop: 'var(--sp-4)',
                  padding: 'var(--sp-3)',
                  borderRadius: 'var(--radius)',
                  border: '1px solid var(--border-light)',
                  background: 'var(--accent-light)',
                }}
              >
                <div className="text-xs" style={{ fontWeight: 700 }}>
                  Active Field Context Attached
                </div>
                <div className="text-xs text-secondary" style={{ marginTop: 4 }}>
                  {String(analysisContext.detected_crop_variety ?? analysisContext.crop ?? 'Scan')} · SCR{' '}
                  {String(analysisContext.scr_pct ?? '?')}% · {String(analysisContext.biochar_yield_kg ?? '?')} kg
                  char
                </div>
                <button
                  type="button"
                  className="btn btn--ghost btn--sm"
                  style={{ marginTop: 6, paddingInline: 0 }}
                  onClick={() => setAnalysisContext(null)}
                >
                  Detach scan context
                </button>
              </div>
            )}
          </aside>

          <div className="stack stack--3">
            <div className="split-row">
              <div className="cluster">
                <Badge variant="success">Live Gemini Multi-Turn</Badge>
                {analysisContext && <Badge variant="outline">Field Scan Grounded</Badge>}
              </div>
              <Button type="button" variant="ghost" size="sm" onClick={handleClearChat} disabled={loading}>
                Clear Conversation
              </Button>
            </div>

            <section className="chat-window" aria-label="Chat conversation">
              <div className="chat-messages">
                {messages.map((msg) => (
                  <div key={msg.id} className={`chat-msg chat-msg--${msg.role}`}>
                    <div className="chat-msg__avatar" aria-hidden="true">
                      {msg.role === 'user' ? '👤' : '🌱'}
                    </div>
                    <div className="chat-msg__bubble">
                      <div>{renderFormattedText(msg.content)}</div>
                      {msg.citations && msg.citations.length > 0 && (
                        <div className="cluster" style={{ marginTop: 8 }}>
                          {msg.citations.map((c, idx) => (
                            <span key={`${c.source}-${idx}`} className="ui-badge ui-badge--outline">
                              {c.source} § {c.section}
                            </span>
                          ))}
                        </div>
                      )}
                      {(msg.timeLabel || msg.modelUsed) && (
                        <div className="chat-msg__time">
                          {[msg.timeLabel, msg.modelUsed].filter(Boolean).join(' · ')}
                        </div>
                      )}
                    </div>
                  </div>
                ))}

                {loading && (
                  <div className="chat-msg chat-msg--assistant" role="status" aria-label="Assistant typing">
                    <div className="chat-msg__avatar" aria-hidden="true">
                      🌱
                    </div>
                    <div className="chat-msg__bubble">
                      <div className="typing-indicator">
                        <span className="typing-dot" />
                        <span className="typing-dot" />
                        <span className="typing-dot" />
                      </div>
                    </div>
                  </div>
                )}

                {errorState && (
                  <div className="assistant-error-banner" role="alert">
                    <div className="text-sm">
                      <strong>Assistant Connection Error:</strong> {errorState.message}
                    </div>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => void sendMessage(errorState.retryText, true)}
                      disabled={loading}
                    >
                      Retry
                    </Button>
                  </div>
                )}

                <div ref={bottomRef} />
              </div>

              <div className="chat-input-row">
                <label htmlFor="chat-input" className="sr-only">
                  Ask a biochar question
                </label>
                <textarea
                  id="chat-input"
                  rows={1}
                  className="chat-input"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder="Ask about crop residue, live camera upload, pyrolysis, or biochar soil application…"
                  disabled={loading}
                />
                <Button type="button" onClick={() => void sendMessage(input)} disabled={loading || !input.trim()}>
                  Send
                </Button>
              </div>
            </section>
          </div>
        </div>
      </Container>
    </div>
  );
};
