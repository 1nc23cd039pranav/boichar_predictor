/**
 * FarmChatPage.tsx - Warm, User-Friendly Multilingual Farm Friend.
 * Short, conversational, sentiment-aware replies grounded strictly in this farmer's DB records.
 */
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import { History, MessageCircle, Plus, Send, Sprout, Trash2, Volume2 } from 'lucide-react';
import { API_BASE } from '../api/api';
import { useAuth } from '../context/useAuth';
import { Container } from '../components/layout/Container';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';

interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  language?: string;
  detected_language?: string;
  confidence_tier?: 'grounded_in_farm_records' | 'general_agronomic_guidance' | 'insufficient_data' | 'out_of_scope';
  grounded_facts_used?: string[];
  missing_data_or_caveats?: string[];
  follow_up_questions?: string[];
  ai_generated?: boolean;
  model_used?: string;
}

interface ConversationSummary {
  id: number;
  title: string;
  message_count: number;
  last_message_preview: string;
  created_at: string;
}

interface ContextSummaryResponse {
  farmer: { id: number; name: string; region?: string | null; preferred_crop?: string | null };
  counts: { fields: number; analyses: number; biomass: number; carbon: number; simulations: number; quality: number };
  supported_languages: Array<{ code: string; label: string }>;
}

const STARTER_PROMPTS: Array<{ emoji: string; label: string; prompt: string }> = [
  {
    emoji: '🌾',
    label: 'Advice for my field',
    prompt: 'Based on my saved field and scans, how should I use my crop residue?',
  },
  {
    emoji: '🇮🇳',
    label: 'हिन्दी में पूछें',
    prompt: 'गेहूँ या धान की पराली से बायोचार कैसे और कब डालें?',
  },
  {
    emoji: '🌿',
    label: 'ਪੰਜਾਬੀ ਵਿੱਚ ਸਲਾਹ',
    prompt: 'ਪਰਾਲੀ ਨੂੰ ਸਾੜਨ ਦੀ ਬਜਾਏ ਮਿੱਟੀ ਵਿੱਚ ਬਾਇਓਚਾਰ ਪਾਉਣ ਦਾ ਫਾਇਦਾ ਕੀ ਹੈ?',
  },
  {
    emoji: '💧',
    label: 'Water & pests tip',
    prompt: 'How does biochar affect irrigation frequency and pest stress?',
  },
];

function readSessionScanContext(): Record<string, unknown> | null {
  try {
    const raw = sessionStorage.getItem('biochar_last_analysis');
    return raw ? (JSON.parse(raw) as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}

export const FarmChatPage: React.FC = () => {
  const { user, token, logout } = useAuth();
  const [language, setLanguage] = useState('auto');
  const [contextSummary, setContextSummary] = useState<ContextSummaryResponse | null>(null);
  const [threads, setThreads] = useState<ConversationSummary[]>([]);
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [useSessionScan, setUseSessionScan] = useState(() => readSessionScanContext() !== null);
  const [sessionScan] = useState<Record<string, unknown> | null>(readSessionScanContext);

  const bottomRef = useRef<HTMLDivElement | null>(null);

  const loadSidebarData = useCallback(async () => {
    if (!token) return;
    try {
      const headers = { Authorization: `Bearer ${token}` };
      const [ctxRes, convRes] = await Promise.all([
        fetch(`${API_BASE}/api/farmer-chat/context-summary`, { cache: 'no-store', headers }),
        fetch(`${API_BASE}/api/farmer-chat/conversations`, { cache: 'no-store', headers }),
      ]);
      if (ctxRes.status === 401 || convRes.status === 401) {
        logout();
        return;
      }
      if (ctxRes.ok) {
        setContextSummary((await ctxRes.json()) as ContextSummaryResponse);
      }
      if (convRes.ok) {
        const data = (await convRes.json()) as { conversations: ConversationSummary[] };
        setThreads(data.conversations || []);
      }
    } catch {
      // Quietly handle initial load hiccup
    }
  }, [token, logout]);

  useEffect(() => {
    void Promise.resolve().then(() => loadSidebarData());
  }, [loadSidebarData]);

  useEffect(() => {
    if (typeof bottomRef.current?.scrollIntoView === 'function') {
      bottomRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages.length, sending]);

  const openThread = async (convId: number) => {
    if (!token) return;
    try {
      const res = await fetch(`${API_BASE}/api/farmer-chat/conversations/${convId}`, {
        cache: 'no-store',
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.status === 401) {
        logout();
        return;
      }
      if (!res.ok) throw new Error('Could not open chat');
      const data = (await res.json()) as { id: number; messages: ChatMessage[] };
      setActiveConvId(data.id);
      setMessages(data.messages || []);
      setShowHistory(false);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Failed to load chat');
    }
  };

  const handleDeleteThread = async (convId: number) => {
    if (!token) return;
    try {
      const res = await fetch(`${API_BASE}/api/farmer-chat/conversations/${convId}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.status === 401) {
        logout();
        return;
      }
      if (!res.ok) throw new Error('Could not remove chat');
      setThreads((prev) => prev.filter((t) => t.id !== convId));
      if (activeConvId === convId) {
        setActiveConvId(null);
        setMessages([]);
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Delete failed');
    }
  };

  const speakText = (text: string) => {
    if (typeof window === 'undefined' || !('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(new SpeechSynthesisUtterance(text));
  };

  const handleSend = async (customText?: string) => {
    const text = (customText ?? input).trim();
    if (!text || !token || sending) return;

    const optimisticUser: ChatMessage = { role: 'user', content: text, language };
    setMessages((prev) => [...prev, optimisticUser]);
    if (!customText) setInput('');
    setSending(true);

    try {
      const res = await fetch(`${API_BASE}/api/farmer-chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          message: text,
          conversation_id: activeConvId,
          language,
          active_analysis: useSessionScan ? sessionScan : null,
        }),
      });
      if (res.status === 401) {
        logout();
        return;
      }
      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: 'Request failed' }));
        throw new Error(err.detail || 'Could not get reply');
      }
      const data = (await res.json()) as { conversation_id: number; messages: ChatMessage[] };
      setActiveConvId(data.conversation_id);
      setMessages(data.messages || []);
      void loadSidebarData();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Unable to send message');
      setMessages((prev) => prev.slice(0, -1));
    } finally {
      setSending(false);
    }
  };

  if (!user || !token) return null;

  const firstName = (user.name || user.email || 'Farmer').trim().split(' ')[0];
  const counts = contextSummary?.counts;
  const languages = contextSummary?.supported_languages ?? [
    { code: 'auto', label: 'Auto-detect language' },
    { code: 'en', label: 'English' },
    { code: 'hi', label: 'Hindi (हिन्दी)' },
    { code: 'pa', label: 'Punjabi (ਪੰਜਾਬੀ)' },
    { code: 'mr', label: 'Marathi (मराठी)' },
    { code: 'ta', label: 'Tamil (தமிழ்)' },
    { code: 'te', label: 'Telugu (తెలుగు)' },
    { code: 'kn', label: 'Kannada (ಕನ್ನಡ)' },
    { code: 'bn', label: 'Bengali (বাংলা)' },
    { code: 'gu', label: 'Gujarati (ગુજરાતી)' },
  ];

  return (
    <div className="page-content">
      <Container size="md">
        <div className="farm-chat-shell">
          {/* Friendly Header Bar */}
          <div className="farm-chat-header">
            <div className="cluster" style={{ gap: 12 }}>
              <div className="farm-chat-avatar farm-chat-avatar--bot" aria-hidden="true">
                <Sprout size={20} />
              </div>
              <div>
                <h1 style={{ fontSize: 'var(--text-xl)', margin: 0 }}>Farm Friend — {firstName}</h1>
                <p className="text-xs text-secondary" style={{ margin: 0 }}>
                  {counts
                    ? `Connected to ${counts.fields} saved fields · ${counts.analyses} scans · ${user.region || 'Any region'}`
                    : 'Short, friendly farm & biochar answers in your language'}
                </p>
              </div>
            </div>

            <div className="cluster" style={{ gap: 8 }}>
              <label htmlFor="chat-language" className="skip-link">
                Reply Language
              </label>
              <select
                id="chat-language"
                aria-label="Reply Language"
                className="field__input farm-chat-lang-select"
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
              >
                {languages.map((lang) => (
                  <option key={lang.code} value={lang.code}>
                    {lang.label}
                  </option>
                ))}
              </select>

              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setShowHistory((v) => !v)}
                aria-expanded={showHistory}
              >
                <History size={14} aria-hidden="true" /> Chats ({threads.length})
              </Button>

              <Button
                type="button"
                variant="primary"
                size="sm"
                onClick={() => {
                  setActiveConvId(null);
                  setMessages([]);
                  setShowHistory(false);
                }}
              >
                <Plus size={14} aria-hidden="true" /> New
              </Button>
            </div>
          </div>

          {/* Optional Saved Chats Drawer */}
          {showHistory && (
            <Card className="farm-chat-history-panel fade-in">
              <div className="split-row" style={{ marginBottom: 8 }}>
                <strong className="text-sm">Your Previous Chats</strong>
                <div className="cluster" style={{ gap: 8 }}>
                  <Link to="/map" className="text-xs">Manage Fields</Link>
                  <Link to="/analyze" className="text-xs">Analyze Photo</Link>
                </div>
              </div>
              {threads.length === 0 ? (
                <p className="text-xs text-secondary" style={{ margin: 0 }}>
                  No saved chats yet. Start typing below!
                </p>
              ) : (
                <div className="farm-chat-threads">
                  {threads.map((t) => (
                    <div
                      key={t.id}
                      className={`farm-chat-thread ${activeConvId === t.id ? 'farm-chat-thread--active' : ''}`}
                    >
                      <button
                        type="button"
                        className="farm-chat-thread__btn"
                        onClick={() => void openThread(t.id)}
                      >
                        <MessageCircle size={14} aria-hidden="true" />
                        <span className="farm-chat-thread__title">{t.title}</span>
                      </button>
                      <button
                        type="button"
                        className="icon-btn"
                        aria-label={`Delete conversation ${t.title}`}
                        onClick={() => void handleDeleteThread(t.id)}
                      >
                        <Trash2 size={14} aria-hidden="true" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          )}

          {/* Main Conversation Window */}
          <Card className="farm-chat-card">
            {sessionScan && (
              <div className="farm-chat-scan-pill">
                <label className="cluster text-xs" style={{ cursor: 'pointer', gap: 6 }}>
                  <input
                    type="checkbox"
                    checked={useSessionScan}
                    onChange={(e) => setUseSessionScan(e.target.checked)}
                  />
                  <span>
                    Referencing latest photo scan: <strong>{String(sessionScan.detected_crop_variety || sessionScan.crop)}</strong>
                  </span>
                </label>
              </div>
            )}

            <div className="farm-chat-messages" aria-live="polite">
              {messages.length === 0 ? (
                <div className="farm-chat-empty">
                  <div className="farm-chat-empty__badge">🌱 Personal Farm Helper</div>
                  <h2>Namaste {firstName}! How can I help on your farm today?</h2>
                  <p className="text-sm text-secondary">
                    Ask in English, हिन्दी, ਪੰਜਾਬੀ, मराठी, தமிழ், తెలుగు, ಕನ್ನಡ, বাংলা, or any language — I give short, clear answers based on your saved farm records.
                  </p>
                  <div className="farm-chat-starters">
                    {STARTER_PROMPTS.map((item) => (
                      <button
                        key={item.label}
                        type="button"
                        className="farm-chat-chip"
                        onClick={() => void handleSend(item.prompt)}
                      >
                        <span className="farm-chat-chip__head">
                          <span>{item.emoji}</span> <strong>{item.label}</strong>
                        </span>
                        <span className="text-xs text-secondary">{item.prompt}</span>
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                messages.map((msg, idx) => {
                  const hasFacts = Boolean(msg.grounded_facts_used && msg.grounded_facts_used.length > 0);
                  const hasCaveats = Boolean(msg.missing_data_or_caveats && msg.missing_data_or_caveats.length > 0);
                  return (
                    <div
                      key={`${msg.role}-${idx}`}
                      className={`farm-chat-row ${msg.role === 'user' ? 'farm-chat-row--user' : 'farm-chat-row--bot'}`}
                    >
                      {msg.role === 'assistant' && (
                        <div className="farm-chat-avatar farm-chat-avatar--bot farm-chat-avatar--sm" aria-hidden="true">
                          🌱
                        </div>
                      )}

                      <div className={`farm-chat-bubble ${msg.role === 'user' ? 'farm-chat-bubble--user' : 'farm-chat-bubble--assistant'}`}>
                        <div className="farm-chat-bubble__text">{msg.content}</div>

                        {msg.role === 'assistant' && (
                          <div className="farm-chat-bubble__footer">
                            <button
                              type="button"
                              className="farm-chat-micro-btn"
                              onClick={() => speakText(msg.content)}
                              title="Listen aloud"
                              aria-label="Listen aloud"
                            >
                              <Volume2 size={13} aria-hidden="true" /> Listen
                            </button>

                            {(hasFacts || hasCaveats) && (
                              <details className="farm-chat-details">
                                <summary className="farm-chat-micro-btn">
                                  {hasFacts ? 'Used your farm records' : 'Verification note'}
                                </summary>
                                <div className="farm-chat-details__body">
                                  {hasFacts && (
                                    <div>
                                      <strong>Your data:</strong> {msg.grounded_facts_used?.join(', ')}
                                    </div>
                                  )}
                                  {hasCaveats && (
                                    <div>
                                      <strong>Note:</strong> {msg.missing_data_or_caveats?.join(' · ')}
                                    </div>
                                  )}
                                </div>
                              </details>
                            )}
                          </div>
                        )}

                        {msg.role === 'assistant' && msg.follow_up_questions && msg.follow_up_questions.length > 0 && (
                          <div className="cluster" style={{ marginTop: 8 }}>
                            {msg.follow_up_questions.map((fq) => (
                              <button
                                key={fq}
                                type="button"
                                className="farm-chat-followup"
                                onClick={() => void handleSend(fq)}
                              >
                                {fq}
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })
              )}

              {sending && (
                <div className="farm-chat-row farm-chat-row--bot">
                  <div className="farm-chat-avatar farm-chat-avatar--bot farm-chat-avatar--sm" aria-hidden="true">
                    🌱
                  </div>
                  <div className="farm-chat-bubble farm-chat-bubble--assistant">
                    <span className="text-sm text-secondary">Thinking…</span>
                  </div>
                </div>
              )}
              <div ref={bottomRef} />
            </div>

            <form
              className="farm-chat-composer"
              onSubmit={(e) => {
                e.preventDefault();
                void handleSend();
              }}
            >
              <label htmlFor="farm-chat-input" className="skip-link">
                Type your farming question
              </label>
              <input
                id="farm-chat-input"
                type="text"
                className="field__input farm-chat-input"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask a quick question in any language (crop, soil, biochar, water, pests)…"
                maxLength={2500}
                disabled={sending}
              />
              <Button type="submit" disabled={sending || !input.trim()} loading={sending}>
                <Send size={15} aria-hidden="true" /> Ask
              </Button>
            </form>

            <p className="farm-chat-footnote">
              Only your saved farm records are referenced — unrecorded lab tests or live prices are never guessed.
            </p>
          </Card>
        </div>
      </Container>
    </div>
  );
};
