import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { CallLink, useCallSaved } from "../calling.jsx";
import { Avatar, ErrorBox, Loading, formatDate, toneClass, todayISO } from "../components.jsx";
import { NextReason } from "../DemoBar.jsx";
import { Icon } from "../icons.jsx";
import { askLine } from "../reasons.js";

/** What to talk about: one follow-up, one happy memory and one easy question. */
export default function CallCardScreen({ personId }) {
  const [card, setCard] = useState(null);
  const [failed, setFailed] = useState(null); // { message, retry }
  const [busy, setBusy] = useState(null); // null | "voice" | "snooze"
  const [speaking, setSpeaking] = useState(false);
  const [snoozedUntil, setSnoozedUntil] = useState(null);
  const audioRef = useRef(null);
  const aliveRef = useRef(true);

  const dropAudio = () => {
    audioRef.current?.pause();
    audioRef.current = null;
  };

  useEffect(() => {
    // Set on every mount: React runs effects twice in development.
    aliveRef.current = true;
    return () => {
      aliveRef.current = false;
      dropAudio();
    };
  }, []);

  const load = useCallback(async () => {
    setFailed(null);
    try {
      const next = await api.callCard(personId);
      if (!aliveRef.current) return;
      dropAudio(); // the old audio may not match the new card
      setCard(next);
    } catch (e) {
      if (aliveRef.current) setFailed({ message: e.message, retry: load });
    }
  }, [personId]);

  useEffect(() => {
    load();
  }, [load]);
  useCallSaved(load);

  const listen = async () => {
    setFailed(null);
    try {
      if (!audioRef.current) {
        setBusy("voice");
        const { audio } = await api.speakCard(personId);
        if (!aliveRef.current) return;
        const el = new Audio(`data:audio/mpeg;base64,${audio}`);
        el.onplay = () => aliveRef.current && setSpeaking(true);
        el.onpause = el.onended = () => aliveRef.current && setSpeaking(false);
        audioRef.current = el;
      }
      audioRef.current.currentTime = 0;
      await audioRef.current.play();
    } catch (e) {
      if (!aliveRef.current || e.name === "AbortError") return;
      // Some phones block sound that starts after a wait. One more tap plays it.
      const message = e.name === "NotAllowedError" ? "The audio is ready. Tap to play it." : e.message;
      setFailed({ message, retry: listen });
    } finally {
      if (aliveRef.current) setBusy(null);
    }
  };

  const notToday = async () => {
    setFailed(null);
    setBusy("snooze");
    try {
      const { snoozed_until } = await api.notToday(card.person);
      if (aliveRef.current) setSnoozedUntil(snoozed_until);
    } catch (e) {
      if (aliveRef.current) setFailed({ message: e.message, retry: notToday });
    } finally {
      if (aliveRef.current) setBusy(null);
    }
  };

  const errorBox = failed && <ErrorBox message={failed.message} onRetry={failed.retry} />;
  if (!card) return errorBox || <Loading />;

  const { person, follow_up: followUp, happy_memory: happy, question } = card;
  const shown = [followUp, happy].filter(Boolean);

  return (
    <section className="narrow">
      <a href="#/" className="back">
        ← Home
      </a>
      <div className={`call-card ${toneClass(person)}`}>
        <header>
          <Avatar name={person.name} person={person} size={64} />
          <h1>Call {person.name}</h1>
        </header>
        <ul>
          {followUp && (
            <Topic type={followUp.type} label="Ask about this" moment={followUp} date={followUp.event_date} />
          )}
          {happy && <Topic type={happy.type} label="Remember this?" moment={happy} />}
          <Topic type="question" label="An easy question" text={question} />
        </ul>
        <CallLink person={person} momentIds={shown.map((m) => m.id)} className="btn primary block">
          <Icon name="phone" size={20} /> Call {person.name}
        </CallLink>
        <div className="call-card-more">
          <button
            type="button"
            className="link-btn"
            onClick={speaking ? () => audioRef.current?.pause() : listen}
            disabled={busy !== null}
          >
            {busy === "voice" ? "Getting the voice…" : speaking ? "■ Stop" : "🔊 Listen"}
          </button>
          {!snoozedUntil && (
            <button type="button" className="link-btn" onClick={notToday} disabled={busy !== null}>
              Not today
            </button>
          )}
        </div>
      </div>
      {snoozedUntil && (
        <p className="toast" role="status">
          No problem. {person.name} can wait until {formatDate(snoozedUntil)}.
        </p>
      )}
      {errorBox}
      {person.sample && <NextReason />}
      {shown.length === 0 && (
        <p className="muted empty-note">
          Save a small moment after this call, and it will be here next time.
        </p>
      )}
      <p className="privacy">
        🔒 When you tap Listen, the words on this card are sent to Sarvam. The audio is not saved.
      </p>
    </section>
  );
}

function Topic({ type, label, moment, date, text = askLine(moment, todayISO()) }) {
  return (
    <li className={type}>
      <span className="moment-type">{label}</span>
      {date && <span className="moment-date">{formatDate(date)}</span>}
      <p className="moment-text">{text}</p>
      {moment && moment.text !== text && <p className="moment-saved">You saved: {moment.text}</p>}
    </li>
  );
}
