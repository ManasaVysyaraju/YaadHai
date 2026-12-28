import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import {
  Avatar,
  ErrorBox,
  Loading,
  NudgePill,
  daysSummary,
  formatTime,
  go,
  toneClass,
} from "../components.jsx";
import { CallLink, forgetCall, useCallSaved } from "../calling.jsx";
import RemoveButton from "../RemoveButton.jsx";
import { Icon } from "../icons.jsx";
import MomentForm from "../MomentForm.jsx";
import Recorder from "../capture/Recorder.jsx";
import CallUpload from "../capture/CallUpload.jsx";
import DocumentUpload from "../capture/DocumentUpload.jsx";
import ReviewCards from "../capture/ReviewCards.jsx";
import MomentCard, { LanguagePicker, savedLanguage } from "./MomentCard.jsx";

export default function PersonScreen({ personId, recordNow = false }) {
  const [person, setPerson] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [mode, setMode] = useState(recordNow ? "record" : null); // null | record | upload | document | review
  const [drafts, setDrafts] = useState(null);
  const [people, setPeople] = useState([]);
  const [toast, setToast] = useState(null);
  const [language, setLanguage] = useState(savedLanguage);

  const load = useCallback(async () => {
    setLoadError(null);
    try {
      setPerson(await api.getPerson(personId));
    } catch (e) {
      setLoadError(e.message);
    }
  }, [personId]);

  useEffect(() => {
    setPerson(null);
    load();
  }, [load]);
  useCallSaved(load);

  const showCards = (source) => async (result) => {
    let list;
    try {
      list = await api.listPeople();
    } catch {
      list = [person];
    }
    setPeople(list);
    setDrafts({ ...result, source });
    setMode("review");
  };

  const closeCapture = () => {
    setMode(null);
    setDrafts(null);
  };

  const cardsSaved = (count) => {
    closeCapture();
    setToast(count === 1 ? "Saved 1 card" : `Saved ${count} cards`);
    setTimeout(() => setToast(null), 3000);
    load();
  };

  if (loadError) return <ErrorBox message={loadError} onRetry={load} />;
  if (!person) return <Loading />;

  const gap = person.call_gap_days;

  return (
    <section className="narrow">
      <a href="#/" className="back">
        ← Home
      </a>

      <div className={`profile ${toneClass(person)}`}>
        <Avatar name={person.name} person={person} size={84} />
        <h1>{person.name}</h1>
        {person.relation && person.relation !== person.name && <p className="muted">{person.relation}</p>}
        <div className="facts">
          <span>Every {gap === 1 ? "day" : `${gap} days`}</span>
          <span>{daysSummary(person.allowed_days)}</span>
          {person.preferred_time && <span>~{formatTime(person.preferred_time)}</span>}
        </div>
        <div className="next">
          <NudgePill date={person.next_nudge_date} />
        </div>
        <CallLink person={person} className="btn call-btn">
          <Icon name="phone" size={20} /> Call {person.name}
        </CallLink>
        <a className="card-hint" href={`#/call/${person.id}`}>
          What should we talk about?
        </a>
      </div>

      {mode === null && (
        <>
          <div className="capture-actions">
            <button type="button" className="action main-action" onClick={() => setMode("record")}>
              <span className="action-icon" aria-hidden="true"><Icon name="mic" /></span>
              <span>
                <strong>Record a note</strong>
                <small>30 seconds about your call</small>
              </span>
            </button>
            <button type="button" className="action" onClick={() => setMode("upload")}>
              <span className="action-icon" aria-hidden="true"><Icon name="upload" /></span>
              <span>
                <strong>Upload a call</strong>
                <small>A recording you made</small>
              </span>
            </button>
            <button type="button" className="action wide-action" onClick={() => setMode("document")}>
              <span className="action-icon" aria-hidden="true"><Icon name="document" /></span>
              <span>
                <strong>Add a photo or document</strong>
                <small>An invitation, a medicine list, a ticket</small>
              </span>
            </button>
          </div>
          {toast && (
            <p className="toast" role="status">
              ✓ {toast}
            </p>
          )}
          <details className="type-instead">
            <summary>Or type a moment</summary>
            <MomentForm personId={person.id} name={person.name} onSaved={load} />
          </details>
        </>
      )}
      {mode === "record" && (
        <Recorder personId={person.id} name={person.name} onCards={showCards("voice_note")} onCancel={closeCapture} />
      )}
      {mode === "upload" && (
        <CallUpload personId={person.id} name={person.name} onCards={showCards("call")} onCancel={closeCapture} />
      )}
      {mode === "document" && (
        <DocumentUpload personId={person.id} name={person.name} onCards={showCards("document")} onCancel={closeCapture} />
      )}
      {mode === "review" && drafts && (
        <ReviewCards
          drafts={drafts.cards}
          transcript={drafts.transcript}
          source={drafts.source}
          recordedAt={drafts.recorded_at}
          people={people}
          onSaved={cardsSaved}
          onCancel={closeCapture}
        />
      )}

      <div className="section-head">
        <h2>Moments</h2>
        {person.moments.length > 0 && <span className="count">{person.moments.length}</span>}
        {person.moments.length > 0 && <LanguagePicker value={language} onChange={setLanguage} />}
      </div>
      {person.moments.length === 0 ? (
        <p className="muted empty-note">
          Nothing saved yet. Record a short note after your next call, or type a moment.
        </p>
      ) : (
        <ul className="moments">
          {person.moments.map((m) => (
            <MomentCard key={`${m.id}-${language}`} moment={m} language={language} onRemoved={load} />
          ))}
          <li className="privacy">
            🔒 When you listen to or translate a card, its text is sent to Sarvam. The audio and
            translation are not saved.
          </li>
        </ul>
      )}
      {mode === null && (
        <RemoveButton
          label={`Delete ${person.name}`}
          question={`Delete ${person.name} and everything saved about them? This cannot be undone.`}
          onRemove={async () => {
            await api.deletePerson(person.id);
            forgetCall(person.id);
            go("/");
          }}
        />
      )}
    </section>
  );
}
