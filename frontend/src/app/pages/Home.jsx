import { useState, useRef, useEffect } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Plus,
  ShieldCheck,
  Globe,
  Send,
  Sparkles,
  Loader2,
  RotateCcw,
  AlertCircle,
  BookOpen,
  User,
  FileText,
  Lock,
  Languages,
  Mic,
} from "lucide-react";
import { askGeneralQuestion } from "../../services/api";
import "./Home.css";

const HERO_TOPICS = [
  {
    label: "Tenant & Deposit",
    prompt: "My landlord is refusing to return my security deposit after I vacated the flat. What can I do?",
  },
  {
    label: "Consumer Fraud",
    prompt: "Online shopping fraud ho gaya hai, paise cut gaye par product nahi mila. Complaint kahan karein?",
  },
  {
    label: "Notice & Affidavit",
    prompt: "What are the essential parts of a valid Indian legal notice or affidavit?",
  },
];

const CAPABILITY_CARDS = [
  {
    num: "01",
    title: "Document Analysis",
    description:
      "Upload contracts, notices, FIRs, or affidavits and get plain-language summaries, key dates, and obligations.",
    image: "/images/card-analysis.jpg",
    alt: "Wooden gavel resting beside an open law book",
    tag: "PDF · OCR",
  },
  {
    num: "02",
    title: "Private & Local",
    description:
      "Every embedding, summary, and chat message runs locally via Ollama and ChromaDB on your own machine.",
    image: "/images/lady-justice.jpg",
    alt: "Classical statue of Lady Justice holding a book of law",
    tag: "100% Offline",
  },
  {
    num: "03",
    title: "Multilingual AI",
    description:
      "Write your legal problem in Hindi, Hinglish, Tamil, Telugu, Bengali, Marathi, or English and read replies in your language.",
    image: "/images/card-multilingual.jpg",
    alt: "Classical gilded library ceiling representing law and justice",
    tag: "7+ Languages",
  },
  {
    num: "04",
    title: "Voice & Follow-Ups",
    description:
      "Keep asking follow-up questions in the same chat thread, verify understanding with quizzes, and listen aloud.",
    image: "/images/card-voice.jpg",
    alt: "Wooden gavel with brass house keys representing everyday legal matters",
    tag: "Chat · Quiz",
  },
];

const RESPONSE_LANGUAGES = [
  { value: "Auto", label: "Auto (Same language)" },
  { value: "English", label: "English" },
  { value: "Hindi", label: "हिंदी (Hindi)" },
  { value: "Tamil", label: "தமிழ் (Tamil)" },
  { value: "Telugu", label: "తెలుగు (Telugu)" },
  { value: "Bengali", label: "বাংলা (Bengali)" },
  { value: "Marathi", label: "मराठी (Marathi)" },
];

const EXAMPLE_PROMPTS = [
  "My landlord is refusing to return my security deposit.",
  "मेरा मकान मालिक सिक्योरिटी डिपॉजिट वापस नहीं कर रहा है, मैं क्या करूँ?",
  "Online shopping fraud ho gaya hai, complaint kahan karein?",
];

function renderInlineBold(text) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={idx}>{part.slice(2, -2)}</strong>;
    }
    return <span key={idx}>{part}</span>;
  });
}

function FormattedAnswer({ text }) {
  const lines = (text || "").split(/\r?\n/);
  const blocks = [];
  let listItems = [];

  const flushList = (keyPrefix) => {
    if (listItems.length > 0) {
      blocks.push(
        <ul key={`${keyPrefix}-ul`} className="ai-answer__list">
          {listItems.map((item, i) => (
            <li key={i}>{renderInlineBold(item)}</li>
          ))}
        </ul>
      );
      listItems = [];
    }
  };

  lines.forEach((rawLine, idx) => {
    const line = rawLine.trim();
    if (!line) {
      flushList(`empty-${idx}`);
      return;
    }

    const bulletMatch = line.match(/^([-*•]|\d+\.)\s+(.*)$/);
    if (bulletMatch) {
      listItems.push(bulletMatch[2]);
      return;
    }

    flushList(`line-${idx}`);

    const headingMatch = line.match(/^#{1,4}\s+(.*)$/);
    if (headingMatch) {
      blocks.push(
        <h4 key={`h-${idx}`} className="ai-answer__heading">
          {renderInlineBold(headingMatch[1])}
        </h4>
      );
      return;
    }

    blocks.push(
      <p key={`p-${idx}`} className="ai-answer__para">
        {renderInlineBold(line)}
      </p>
    );
  });

  flushList("end");
  return <div className="ai-answer__content">{blocks}</div>;
}

export default function Home() {
  const [input, setInput] = useState("");
  const [language, setLanguage] = useState("Auto");
  const [messages, setMessages] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const formRef = useRef(null);
  const textareaRef = useRef(null);
  const threadRef = useRef(null);
  const chatSectionRef = useRef(null);
  const msgIdRef = useRef(1);

  useEffect(() => {
    if (threadRef.current && (messages.length > 0 || isLoading)) {
      threadRef.current.scrollTo({
        top: threadRef.current.scrollHeight,
        behavior: "smooth",
      });
    }
  }, [messages, isLoading]);

  const sendMessage = async (rawText) => {
    const trimmed = rawText.trim();
    if (!trimmed) {
      setError("Please describe your problem or ask a question first.");
      textareaRef.current?.focus();
      return;
    }

    const history = messages
      .filter((m) => m.role === "user" || m.role === "assistant")
      .slice(-12)
      .map((m) => ({ role: m.role, content: m.content }));

    const userMsg = {
      id: msgIdRef.current++,
      role: "user",
      content: trimmed,
    };

    setError("");
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setIsLoading(true);

    try {
      const response = await askGeneralQuestion(trimmed, language, history);
      const assistantMsg = {
        id: msgIdRef.current++,
        role: "assistant",
        content: response.answer,
        sources: response.sources || [],
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== userMsg.id));
      setInput(trimmed);
      setError(err.message || "Could not get an answer right now. Please try again.");
    } finally {
      setIsLoading(false);
      textareaRef.current?.focus();
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!isLoading) {
      sendMessage(input);
    }
  };

  const handleKeyDown = (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (event.isComposing || event.keyCode === 229) {
        return;
      }
      if (!isLoading) {
        formRef.current?.requestSubmit();
      }
    }
  };

  const handleTopicJump = (prompt) => {
    setInput(prompt);
    setError("");
    chatSectionRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
    setTimeout(() => textareaRef.current?.focus(), 420);
  };

  const handleExampleClick = (prompt) => {
    setInput(prompt);
    setError("");
    textareaRef.current?.focus();
  };

  const handleNewChat = () => {
    setMessages([]);
    setInput("");
    setError("");
    textareaRef.current?.focus();
  };

  const hasMessages = messages.length > 0;

  return (
    <div className="home">
      {/* Editorial Hero with Watermark & Medallion */}
      <section className="hero">
        <div className="hero__watermark" aria-hidden="true">
          JUSTICE
        </div>

        <div className="hero__grid">
          <div className="hero__left">
            <p className="hero__eyebrow">Nyaya Setu · Indian Legal Aid · 100% Local</p>
            <h1 className="hero__title">
              Every clause
              <br />
              made <span className="hero__title--accent">clear.</span>
            </h1>

            <div className="hero__trust-strip">
              <div className="hero__avatars" aria-hidden="true">
                <span className="hero__avatar-dot">
                  <FileText size={13} />
                </span>
                <span className="hero__avatar-dot">
                  <Languages size={13} />
                </span>
                <span className="hero__avatar-dot">
                  <Lock size={13} />
                </span>
                <span className="hero__avatar-dot">
                  <Mic size={13} />
                </span>
              </div>
              <p className="hero__trust-copy">
                Plain-language explanations &amp; private local AI —
                <strong> zero data leaves your device.</strong>
              </p>
            </div>

            <p className="hero__subtitle">
              Upload any Indian legal document — rental agreements, notices,
              affidavits, or contracts — or simply ask your question below in
              your own language.
            </p>

            <div className="hero__actions">
              <Link to="/upload" className="btn-editorial btn-editorial--dark" id="home-start-btn">
                <span>Upload a Document</span>
                <ArrowRight size={15} aria-hidden="true" />
              </Link>
              <a href="#ask-ai-section" className="btn-editorial btn-editorial--outline">
                <span>Ask AI Now</span>
              </a>
            </div>
          </div>

          <div className="hero__right">
            <div className="hero-seal">
              {/* Rotating circular SVG seal inspired by editorial legal emblems */}
              <svg
                className="hero-seal__ring"
                viewBox="0 0 320 320"
                aria-hidden="true"
              >
                <defs>
                  <path
                    id="nyayaSealPath"
                    d="M 160,160 m -134,0 a 134,134 0 1,1 268,0 a 134,134 0 1,1 -268,0"
                  />
                </defs>
                <circle
                  cx="160"
                  cy="160"
                  r="148"
                  fill="none"
                  stroke="rgba(140, 98, 57, 0.28)"
                  strokeWidth="1"
                />
                <circle
                  cx="160"
                  cy="160"
                  r="118"
                  fill="none"
                  stroke="rgba(140, 98, 57, 0.22)"
                  strokeWidth="1"
                />
                <text className="hero-seal__text">
                  <textPath href="#nyayaSealPath" startOffset="0%">
                    NYAYA SETU  •  BRIDGE TO JUSTICE  •  MULTILINGUAL AI  •  PRIVATE &amp; LOCAL  •
                  </textPath>
                </text>
              </svg>

              <div className="hero-seal__photo-wrap">
                <img
                  src="/images/supreme-court.jpg"
                  alt="Supreme Court of India dome in warm sandstone tones"
                  className="hero-seal__photo"
                />
              </div>

              <div className="hero-topics" aria-label="Quick legal topics">
                {HERO_TOPICS.map((topic) => (
                  <button
                    key={topic.label}
                    type="button"
                    className="hero-topic-tag"
                    onClick={() => handleTopicJump(topic.prompt)}
                  >
                    <span>{topic.label}</span>
                    <Plus size={13} aria-hidden="true" />
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Editorial Manifesto Statement */}
      <section className="manifesto" aria-label="About Nyaya Setu">
        <div className="manifesto__left">
          <div className="manifesto__emblems" aria-hidden="true">
            <img src="/images/card-analysis.jpg" alt="" />
            <img src="/images/lady-justice.jpg" alt="" />
            <img src="/images/card-multilingual.jpg" alt="" />
          </div>
          <span className="manifesto__label">About the assistant</span>
        </div>
        <p className="manifesto__copy">
          Nyaya Setu combines local document extraction, vector legal search,
          and conversational AI in one calm workspace —{" "}
          <span className="manifesto__copy--muted">
            so every citizen can understand their rights in their own language
            before stepping into a lawyer’s office.
          </span>
        </p>
      </section>

      {/* Continuous Multilingual AI Chat */}
      <section
        id="ask-ai-section"
        ref={chatSectionRef}
        className="ask-ai-section"
        aria-labelledby="ask-ai-heading"
      >
        <div className="section-head">
          <h2 id="ask-ai-heading" className="section-head__title">
            Ask your question,{" "}
            <span className="section-head__title--muted">any language.</span>
          </h2>
          <p className="section-head__note">
            Continuous local chat powered by Ollama. Ask follow-ups naturally in
            the same conversation.
          </p>
        </div>

        <search className="ask-ai" aria-label="AI legal chat assistant">
          <div className="ask-ai__card">
            <div className="ask-ai__header">
              <div className="ask-ai__heading-group">
                <Sparkles size={16} className="ask-ai__sparkle" aria-hidden="true" />
                <span className="ask-ai__title">Nyaya Setu AI Desk</span>
                <span className="ask-ai__live-dot" aria-hidden="true" />
                <span className="ask-ai__status-label">Local AI Ready</span>
              </div>
              <div className="ask-ai__header-actions">
                <div className="ask-ai__lang">
                  <Globe size={14} aria-hidden="true" />
                  <label htmlFor="ask-ai-language" className="visually-hidden">
                    Reply language
                  </label>
                  <select
                    id="ask-ai-language"
                    name="language"
                    className="ask-ai__select"
                    value={language}
                    onChange={(e) => setLanguage(e.target.value)}
                  >
                    {RESPONSE_LANGUAGES.map((lang) => (
                      <option key={lang.value} value={lang.value}>
                        {lang.label}
                      </option>
                    ))}
                  </select>
                </div>
                {hasMessages && (
                  <button
                    type="button"
                    id="home-new-chat-btn"
                    className="ask-ai__new-chat"
                    onClick={handleNewChat}
                    disabled={isLoading}
                  >
                    <RotateCcw size={13} aria-hidden="true" />
                    New Chat
                  </button>
                )}
              </div>
            </div>

            {hasMessages || isLoading ? (
              <div
                ref={threadRef}
                className="chat-thread"
                role="log"
                aria-live="polite"
                aria-label="Conversation with AI legal assistant"
              >
                {messages.map((msg) => (
                  <div
                    key={msg.id}
                    className={`chat-msg chat-msg--${msg.role}`}
                  >
                    <div className="chat-msg__avatar" aria-hidden="true">
                      {msg.role === "user" ? (
                        <User size={14} />
                      ) : (
                        <Sparkles size={14} />
                      )}
                    </div>
                    <div className="chat-msg__bubble">
                      {msg.role === "user" ? (
                        <p className="chat-msg__user-text">{msg.content}</p>
                      ) : (
                        <>
                          <FormattedAnswer text={msg.content} />
                          {msg.sources && msg.sources.length > 0 && (
                            <div className="ai-answer__sources">
                              <span className="ai-answer__sources-label">
                                <BookOpen size={13} aria-hidden="true" />
                                References:
                              </span>
                              <div className="ai-answer__source-list">
                                {msg.sources.map((src) => (
                                  <span key={src.chunk_id} className="ai-answer__source-pill">
                                    {src.section || src.source_id}
                                  </span>
                                ))}
                              </div>
                            </div>
                          )}
                        </>
                      )}
                    </div>
                  </div>
                ))}

                {isLoading && (
                  <div className="chat-msg chat-msg--assistant">
                    <div className="chat-msg__avatar" aria-hidden="true">
                      <Sparkles size={14} />
                    </div>
                    <div className="chat-msg__bubble chat-msg__bubble--loading">
                      <Loader2 size={15} className="ask-ai__spinner" aria-hidden="true" />
                      <span>Reviewing locally with AI...</span>
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div className="chat-empty">
                <p className="chat-empty__text">
                  Type your legal problem in Hindi, English, Hinglish, Tamil,
                  Telugu, Bengali, or Marathi — then ask follow-up questions in
                  the same thread.
                </p>
                <div className="ask-ai__examples" aria-label="Example questions">
                  {EXAMPLE_PROMPTS.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      className="ask-ai__chip"
                      onClick={() => handleExampleClick(prompt)}
                    >
                      {prompt}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {error && (
              <div id="ask-ai-error" className="ask-ai__error" role="alert">
                <AlertCircle size={16} aria-hidden="true" />
                <span>{error}</span>
              </div>
            )}

            <form
              ref={formRef}
              className="ask-ai__composer"
              onSubmit={handleSubmit}
              aria-labelledby="ask-ai-heading"
              noValidate
            >
              <label htmlFor="ask-ai-input" className="visually-hidden">
                {hasMessages ? "Ask a follow-up question" : "Describe your legal problem in any language"}
              </label>
              <div className="ask-ai__input-row">
                <textarea
                  ref={textareaRef}
                  id="ask-ai-input"
                  name="query"
                  className="ask-ai__textarea"
                  rows={hasMessages ? 1 : 2}
                  maxLength={2000}
                  placeholder={
                    hasMessages
                      ? "Ask a follow-up question in any language..."
                      : "Describe your legal problem... e.g., मेरा मकान मालिक पैसे वापस नहीं कर रहा है"
                  }
                  value={input}
                  onChange={(e) => {
                    setInput(e.target.value);
                    if (error) setError("");
                  }}
                  onKeyDown={handleKeyDown}
                  aria-invalid={error ? "true" : undefined}
                  aria-describedby={error ? "ask-ai-error" : "ask-ai-hint"}
                  enterKeyHint="send"
                />
                <button
                  type="submit"
                  id="home-ask-ai-btn"
                  className="btn-editorial btn-editorial--dark ask-ai__submit"
                  disabled={isLoading}
                  aria-label="Send message"
                >
                  {isLoading ? (
                    <Loader2 size={16} className="ask-ai__spinner" aria-hidden="true" />
                  ) : (
                    <>
                      <span>Send</span>
                      <Send size={14} aria-hidden="true" />
                    </>
                  )}
                </button>
              </div>
              <div className="ask-ai__footer-row">
                <span id="ask-ai-hint" className="ask-ai__hint">
                  Enter to send · Shift+Enter for newline · General legal information, not formal legal advice
                </span>
              </div>
            </form>
          </div>
        </search>
      </section>

      {/* Full-Bleed Editorial Photo Cards ("Four capabilities, one desk.") */}
      <section id="capabilities" className="capabilities" aria-label="Core capabilities">
        <div className="section-head section-head--row">
          <h2 className="section-head__title">
            Four capabilities,{" "}
            <span className="section-head__title--muted">one desk.</span>
          </h2>
          <p className="section-head__note">
            Every feature runs privately on your device with open-weight models
            and structured legal retrieval.
          </p>
        </div>

        <div className="photo-cards">
          {CAPABILITY_CARDS.map((card) => (
            <article className="photo-card" key={card.num}>
              <img
                src={card.image}
                alt={card.alt}
                className="photo-card__img"
                loading="lazy"
              />
              <div className="photo-card__scrim" aria-hidden="true" />
              <div className="photo-card__top">
                <span className="photo-card__num">{card.num}</span>
                <span className="photo-card__tag">{card.tag}</span>
              </div>
              <div className="photo-card__body">
                <h3 className="photo-card__title">{card.title}</h3>
                <p className="photo-card__desc">{card.description}</p>
              </div>
            </article>
          ))}
        </div>
      </section>

      {/* Privacy notice */}
      <aside className="privacy-notice" role="note">
        <ShieldCheck size={18} aria-hidden="true" />
        <p>
          <strong>Privacy first.</strong> This tool processes your documents and
          conversations locally on your computer. No content is uploaded to
          external cloud servers.
        </p>
      </aside>
    </div>
  );
}
