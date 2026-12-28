import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import RemoveButton from "../RemoveButton.jsx";
import { Avatar, ErrorBox, formatDate, typeMeta } from "../components.jsx";

const STORAGE_KEY = "yh-card-language";
const LANGUAGES = [
  ["original", "As saved"],
  ["hi-IN", "हिन्दी"],
  ["bn-IN", "বাংলা"],
  ["gu-IN", "ગુજરાતી"],
  ["kn-IN", "ಕನ್ನಡ"],
  ["ml-IN", "മലയാളം"],
  ["mr-IN", "मराठी"],
  ["od-IN", "ଓଡ଼ିଆ"],
  ["pa-IN", "ਪੰਜਾਬੀ"],
  ["ta-IN", "தமிழ்"],
  ["te-IN", "తెలుగు"],
];

export function savedLanguage() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    return LANGUAGES.some(([code]) => code === saved) ? saved : "original";
  } catch {
    return "original";
  }
}

export function LanguagePicker({ value, onChange }) {
  const change = (e) => {
    try {
      localStorage.setItem(STORAGE_KEY, e.target.value);
    } catch {
      // The choice still works for this visit.
    }
    onChange(e.target.value);
  };
  return (
    <label className="language-picker">
      <span className="sr-only">Card language</span>
      <select value={value} onChange={change}>
        {LANGUAGES.map(([code, label]) => (
          <option key={code} value={code}>
            {label}
          </option>
        ))}
      </select>
    </label>
  );
}

// Only one card speaks at a time.
let playing = null;

/** A saved moment that can be heard, or shown in the chosen language. */
export default function MomentCard({ moment, language, person, onRemoved }) {
  const [translated, setTranslated] = useState(null);
  const [showTranslated, setShowTranslated] = useState(false);
  const [busy, setBusy] = useState(null); // null | "translate" | "speak"
  const [speaking, setSpeaking] = useState(false);
  const [failed, setFailed] = useState(null); // { message, retry }
  const audioRef = useRef(null);
  const aliveRef = useRef(true);

  useEffect(() => {
    // Set on every mount: React runs effects twice in development.
    aliveRef.current = true;
    return () => {
      aliveRef.current = false;
      audioRef.current?.pause();
    };
  }, []);

  const meta = typeMeta(moment.type);
  const languageName = LANGUAGES.find(([code]) => code === language)?.[1];
  const canTranslate = language !== "original";

  const translate = async () => {
    setFailed(null);
    if (translated) return setShowTranslated(true);
    setBusy("translate");
    try {
      const { text } = await api.translateMoment(moment.id, language);
      if (!aliveRef.current) return;
      setTranslated(text);
      setShowTranslated(true);
    } catch (e) {
      if (aliveRef.current) setFailed({ message: e.message, retry: translate });
    } finally {
      if (aliveRef.current) setBusy(null);
    }
  };

  const play = async () => {
    const audio = audioRef.current;
    if (playing && playing !== audio) playing.pause();
    playing = audio;
    audio.currentTime = 0;
    try {
      await audio.play();
    } catch (e) {
      if (!aliveRef.current || e.name === "AbortError") return;
      // Some phones block sound that starts after a wait. The audio is ready, so one more tap plays it.
      setFailed({
        message:
          e.name === "NotAllowedError"
            ? "The audio is ready. Tap to play it."
            : "This browser could not play the audio.",
        retry: listen,
      });
    }
  };

  const listen = async () => {
    setFailed(null);
    if (!audioRef.current) {
      setBusy("speak");
      try {
        const { text, audio } = await api.speakMoment(moment.id, language);
        if (!aliveRef.current) return;
        if (canTranslate) {
          setTranslated(text);
          setShowTranslated(true);
        }
        const el = new Audio(`data:audio/mpeg;base64,${audio}`);
        el.onplay = () => aliveRef.current && setSpeaking(true);
        el.onpause = () => aliveRef.current && setSpeaking(false);
        el.onended = () => aliveRef.current && setSpeaking(false);
        audioRef.current = el;
      } catch (e) {
        if (aliveRef.current) setFailed({ message: e.message, retry: listen });
        return;
      } finally {
        if (aliveRef.current) setBusy(null);
      }
    }
    await play();
  };

  return (
    <li className={`moment ${moment.type}`}>
      <div className="moment-head">
        <span className="moment-icon" aria-hidden="true">
          {meta.icon}
        </span>
        <span className="moment-type">{meta.label}</span>
        {moment.event_date && <span className="moment-date">{formatDate(moment.event_date)}</span>}
      </div>
      <p className="moment-text" lang={showTranslated ? language : undefined} aria-live="polite">
        {showTranslated ? translated : moment.text}
      </p>
      <div className="moment-actions">
        {person && (
          <a className="moment-person" href={`#/person/${person.id}`}>
            <Avatar name={person.name} person={person} size={30} /> {person.name}
          </a>
        )}
        <button
          type="button"
          className="link-btn"
          onClick={speaking ? () => audioRef.current.pause() : listen}
          disabled={busy !== null}
        >
          {busy === "speak" ? "Getting the voice…" : speaking ? "■ Stop" : "🔊 Listen"}
        </button>
        {canTranslate && (
          <button
            type="button"
            className="link-btn"
            onClick={showTranslated ? () => setShowTranslated(false) : translate}
            disabled={busy !== null}
          >
            {busy === "translate"
              ? "Translating…"
              : showTranslated
                ? "Show as saved"
                : `Show in ${languageName}`}
          </button>
        )}
        <RemoveButton
          label="Delete"
          question="Delete this moment? If its recording has a summary, that goes too."
          onRemove={async () => {
            await api.deleteMoment(moment.id);
            onRemoved();
          }}
        />
      </div>
      {failed && <ErrorBox message={failed.message} onRetry={failed.retry} retryLabel="Try again" />}
    </li>
  );
}
