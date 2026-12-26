import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { ErrorBox, Loading, formatDate, telLink, typeMeta } from "../components.jsx";
import { Icon } from "../icons.jsx";
import { pickMimeType } from "../capture/Recorder.jsx";
import ReviewCards from "../capture/ReviewCards.jsx";

const IDEAS = ["Who should I call today?", "What's coming up?", "What can I talk about?"];
const HISTORY = 10; // messages sent with each question
const MAX_SECONDS = 29; // Dictate takes up to 30

/** Floating chat about your own saved moments. It lives only on this page and is never saved. */
export default function ChatScreen({ open, onClose, onSaved }) {
  const [messages, setMessages] = useState([]); // { role, text, moments?, people?, cards?, saved? }
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(null); // { message, retry }
  const [people, setPeople] = useState([]);
  const scrollRef = useRef(null);
  const inputRef = useRef(null);
  const aliveRef = useRef(true);

  useEffect(() => {
    // Set on every mount: React runs effects twice in development.
    aliveRef.current = true;
    return () => {
      aliveRef.current = false;
    };
  }, []);

  useEffect(() => {
    const box = scrollRef.current;
    if (box && (messages.length || failed)) box.scrollTop = box.scrollHeight;
  }, [messages, busy, failed]);

  useEffect(() => {
    if (!open) return;
    inputRef.current?.focus();
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  const send = async (history) => {
    setMessages(history);
    setFailed(null);
    setBusy(true);
    try {
      const answer = await api.chat(history.slice(-HISTORY).map(({ role, text }) => ({ role, text })));
      const list = answer.cards.length ? await api.listPeople() : null;
      if (!aliveRef.current) return;
      if (list) setPeople(list);
      setMessages([...history, { role: "assistant", text: answer.reply, ...answer }]);
    } catch (e) {
      if (aliveRef.current) setFailed({ message: e.message, retry: () => send(history) });
    } finally {
      if (aliveRef.current) setBusy(false);
    }
  };

  const ask = (text) => {
    if (!text.trim() || busy) return;
    setDraft("");
    send([...messages, { role: "user", text: text.trim() }]);
  };

  const finishCards = (index, saved) => {
    setMessages((all) => all.map((m, i) => (i === index ? { ...m, cards: [], saved } : m)));
    if (saved) onSaved();
  };

  return (
    <section className="ask-panel" role="dialog" aria-label="Ask Yaad Hai?" hidden={!open}>
      <div className="ask-head">
        <h2>Ask Yaad Hai?</h2>
        <button type="button" className="link-btn" onClick={onClose}>
          Close
        </button>
      </div>
      <div className="ask-scroll" ref={scrollRef}>

      {messages.length === 0 && (
        <div className="chat-start">
          <p className="muted">
            Ask about the moments you've saved, or tell me something new and I'll make a card for
            you to check. Any language works.
          </p>
          <div className="type-chips">
            {IDEAS.map((idea) => (
              <button key={idea} type="button" className="type-chip" onClick={() => ask(idea)} disabled={busy}>
                {idea}
              </button>
            ))}
          </div>
        </div>
      )}

      <ol className="chat-log" aria-live="polite">
        {messages.map((m, i) => (
          <li key={i} className={`bubble ${m.role}`}>
            <p>{m.text}</p>
            {m.role === "assistant" && (
              <>
                {m.moments.length > 0 && (
                  <ul className="sources" aria-label="From your saved moments">
                    {m.moments.map((s) => (
                      <li key={s.id}>
                        <a href={`#/person/${s.person.id}`}>
                          <span aria-hidden="true">{typeMeta(s.type).icon}</span> {s.person.name}: {s.text}
                          {s.event_date && ` · ${formatDate(s.event_date)}`}
                        </a>
                      </li>
                    ))}
                  </ul>
                )}
                <div className="bubble-actions">
                  <ListenButton text={m.text} open={open} />
                  {m.people.map((p) => (
                    <a key={p.id} className="btn primary small-btn" href={telLink(p.phone)}>
                      <Icon name="phone" size={18} /> Call {p.name}
                    </a>
                  ))}
                </div>
                {m.cards.length > 0 && (
                  <ReviewCards
                    drafts={m.cards}
                    transcript={null}
                    people={people}
                    onSaved={(count) => finishCards(i, count)}
                    onCancel={() => finishCards(i, 0)}
                  />
                )}
                {m.saved > 0 && (
                  <p className="toast" role="status">
                    ✓ {m.saved === 1 ? "Saved 1 card" : `Saved ${m.saved} cards`}
                  </p>
                )}
              </>
            )}
          </li>
        ))}
      </ol>
      {busy && <Loading text="Thinking…" />}
      {failed && <ErrorBox message={failed.message} onRetry={failed.retry} />}
      <p className="privacy">
        🔒 Your message and saved moments are sent to Sarvam to answer you. Sensitive moments and
        phone numbers are left out. The chat is not saved.
      </p>
      </div>

      <form
        className="chat-box"
        onSubmit={(e) => {
          e.preventDefault();
          ask(draft);
        }}
      >
        <input
          ref={inputRef}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          maxLength={1000}
          placeholder="Type a message"
          aria-label="Your message"
        />
        <DictateButton
          open={open}
          disabled={busy}
          onText={(text) => setDraft((d) => (d ? `${d} ${text}` : text).slice(0, 1000))}
          onFail={setFailed}
        />
        <button type="submit" className="btn primary" disabled={busy || !draft.trim()}>
          Send
        </button>
      </form>
    </section>
  );
}

/** Speak a message. The words land in the box, so they can be fixed before sending. */
function DictateButton({ open, disabled, onText, onFail }) {
  const [phase, setPhase] = useState("idle"); // idle | recording | sending
  const openRef = useRef(open);
  openRef.current = open;
  const recorderRef = useRef(null);
  const streamRef = useRef(null);
  const timerRef = useRef(null);
  const aliveRef = useRef(true);

  const release = () => {
    clearTimeout(timerRef.current);
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
  };

  useEffect(() => {
    aliveRef.current = true;
    return () => {
      aliveRef.current = false;
      if (recorderRef.current?.state === "recording") recorderRef.current.stop();
      release();
    };
  }, []);

  // Closing the chat turns the microphone off and drops the recording.
  useEffect(() => {
    if (open || recorderRef.current?.state !== "recording") return;
    recorderRef.current.onstop = null;
    recorderRef.current.stop();
    release();
    setPhase("idle");
  }, [open]);

  const send = async (blob) => {
    onFail(null);
    setPhase("sending");
    try {
      const { text } = await api.dictate(blob);
      if (aliveRef.current) onText(text);
    } catch (e) {
      if (aliveRef.current) onFail({ message: e.message, retry: () => send(blob) });
    } finally {
      if (aliveRef.current) setPhase("idle");
    }
  };

  const start = async () => {
    onFail(null);
    const mimeType = pickMimeType();
    if (mimeType === null || !navigator.mediaDevices?.getUserMedia) {
      return onFail({ message: "This browser can't record audio here. You can type instead." });
    }
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      if (aliveRef.current) onFail({ message: "Allow microphone access to speak your message.", retry: start });
      return;
    }
    streamRef.current = stream;
    if (!aliveRef.current || !openRef.current) return release();
    const chunks = [];
    const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    recorderRef.current = recorder;
    recorder.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    recorder.onstop = () => {
      release();
      if (!aliveRef.current) return;
      if (chunks.length) return send(new Blob(chunks, { type: recorder.mimeType || mimeType || "audio/webm" }));
      setPhase("idle");
      onFail({ message: "Nothing was recorded. Please try again.", retry: start });
    };
    recorder.start();
    setPhase("recording");
    timerRef.current = setTimeout(() => recorder.state === "recording" && recorder.stop(), MAX_SECONDS * 1000);
  };

  const recording = phase === "recording";
  return (
    <button
      type="button"
      className={recording ? "round-btn dictate on" : "round-btn dictate"}
      onClick={recording ? () => recorderRef.current.stop() : start}
      disabled={disabled || phase === "sending"}
      aria-label={recording ? "Stop and write it down" : "Speak your message"}
    >
      {recording ? <span className="stop-square" aria-hidden="true" /> : phase === "sending" ? "…" : <Icon name="mic" />}
    </button>
  );
}

function ListenButton({ text, open }) {
  const [state, setState] = useState("idle"); // idle | loading | playing
  const [error, setError] = useState(null);
  const audioRef = useRef(null);
  const aliveRef = useRef(true);

  useEffect(() => {
    aliveRef.current = true;
    return () => {
      aliveRef.current = false;
      audioRef.current?.pause();
    };
  }, []);

  const openRef = useRef(open);
  openRef.current = open;
  useEffect(() => {
    if (!open) audioRef.current?.pause();
  }, [open]);

  const listen = async () => {
    setError(null);
    try {
      if (!audioRef.current) {
        setState("loading");
        const { audio } = await api.speakReply(text);
        if (!aliveRef.current) return;
        const el = new Audio(`data:audio/mpeg;base64,${audio}`);
        el.onpause = el.onended = () => aliveRef.current && setState("idle");
        audioRef.current = el;
      }
      if (!openRef.current) return setState("idle");
      audioRef.current.currentTime = 0;
      await audioRef.current.play();
      if (aliveRef.current) setState("playing");
    } catch (e) {
      if (!aliveRef.current) return;
      setState("idle");
      if (e.name === "AbortError") return;
      // Some phones block sound that starts after a wait; one more tap plays it.
      setError(e.name === "NotAllowedError" ? "The audio is ready. Tap to play it." : e.message);
    }
  };

  return (
    <>
      <button
        type="button"
        className="link-btn"
        onClick={state === "playing" ? () => audioRef.current.pause() : listen}
        disabled={state === "loading"}
      >
        {state === "loading" ? "Getting the voice…" : state === "playing" ? "■ Stop" : "🔊 Listen"}
      </button>
      {error && <ErrorBox message={error} onRetry={listen} retryLabel="Try again" />}
    </>
  );
}
