import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import {
  Avatar,
  ErrorBox,
  Loading,
  MOMENT_TYPES,
  NudgePill,
  daysSummary,
  formatDate,
  formatTime,
  typeMeta,
} from "../components.jsx";

const EMPTY_MOMENT = { text: "", type: "funny", event_date: "" };

export default function PersonScreen({ personId }) {
  const [person, setPerson] = useState(null);
  const [loadError, setLoadError] = useState(null);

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

  if (loadError) return <ErrorBox message={loadError} onRetry={load} />;
  if (!person) return <Loading />;

  const gap = person.call_gap_days;

  return (
    <section>
      <a href="#/" className="back">
        ← People
      </a>

      <div className="profile">
        <Avatar name={person.name} size={72} />
        <h1>{person.name}</h1>
        {person.relation && <p className="muted">{person.relation}</p>}
        <div className="facts">
          <span>Every {gap === 1 ? "day" : `${gap} days`}</span>
          <span>{daysSummary(person.allowed_days)}</span>
          {person.preferred_time && <span>~{formatTime(person.preferred_time)}</span>}
        </div>
        <div className="next">
          Next nudge <NudgePill date={person.next_nudge_date} />
        </div>
      </div>

      <MomentForm personId={person.id} name={person.name} onSaved={load} />

      <div className="section-head">
        <h2>Moments</h2>
        {person.moments.length > 0 && <span className="count">{person.moments.length}</span>}
      </div>
      {person.moments.length === 0 ? (
        <p className="muted empty-note">
          Nothing saved yet. Add a small moment above so your first call has something to talk about.
        </p>
      ) : (
        <ul className="moments">
          {person.moments.map((m) => {
            const meta = typeMeta(m.type);
            return (
              <li key={m.id} className={`moment ${m.type}`}>
                <div className="moment-head">
                  <span className="moment-icon" aria-hidden="true">
                    {meta.icon}
                  </span>
                  <span className="moment-type">{meta.label}</span>
                  {m.event_date && <span className="moment-date">{formatDate(m.event_date)}</span>}
                </div>
                <p className="moment-text">{m.text}</p>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

function MomentForm({ personId, name, onSaved }) {
  const [form, setForm] = useState(EMPTY_MOMENT);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  const save = async () => {
    setSaving(true);
    setError(null);
    try {
      await api.addMoment(personId, {
        text: form.text,
        type: form.type,
        event_date: form.event_date || null,
      });
      setForm(EMPTY_MOMENT);
      onSaved();
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  };

  const onSubmit = (e) => {
    e.preventDefault();
    if (!form.text.trim()) {
      setError("Write the moment first.");
      return;
    }
    save();
  };

  return (
    <form className="compose" onSubmit={onSubmit}>
      <label className="compose-label" htmlFor="moment-text">
        What happened with {name}?
      </label>
      <textarea
        id="moment-text"
        rows={3}
        maxLength={500}
        value={form.text}
        onChange={(e) => setForm({ ...form, text: e.target.value })}
        placeholder="Burnt the dosa again and blamed the pan…"
      />
      <div className="type-chips" role="radiogroup" aria-label="Type of moment">
        {MOMENT_TYPES.map((t) => (
          <button
            key={t.value}
            type="button"
            role="radio"
            aria-checked={form.type === t.value}
            className={form.type === t.value ? `type-chip on ${t.value}` : "type-chip"}
            onClick={() => setForm({ ...form, type: t.value })}
            title={t.hint}
          >
            <span aria-hidden="true">{t.icon}</span> {t.label}
          </button>
        ))}
      </div>
      <p className="hint">{typeMeta(form.type).hint}{form.type === "sensitive" && ". Never used for a playful nudge"}.</p>
      <div className="compose-foot">
        <label className="date-field">
          <span>Date, if any</span>
          <input
            type="date"
            value={form.event_date}
            onChange={(e) => setForm({ ...form, event_date: e.target.value })}
          />
        </label>
        <button className="btn primary" type="submit" disabled={saving}>
          {saving ? "Saving…" : "Save"}
        </button>
      </div>

      {error && <ErrorBox message={error} onRetry={saving ? null : save} retryLabel="Try again" />}
    </form>
  );
}
