import { useState } from "react";
import { api } from "./api.js";
import { ErrorBox, MOMENT_TYPES, toneClass, typeMeta } from "./components.jsx";

/**
 * Type a moment. Give `personId` and `name` for one person, or `people` to let
 * the user choose who it is about.
 */
export default function MomentForm({ personId, name, people, type = "funny", date = "", onSaved, onCancel }) {
  const empty = { text: "", type, event_date: date };
  const [form, setForm] = useState(empty);
  const [who, setWho] = useState(personId ?? (people?.length === 1 ? people[0].id : ""));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  const save = async () => {
    setSaving(true);
    setError(null);
    try {
      await api.addMoment(who, {
        text: form.text,
        type: form.type,
        event_date: form.event_date || null,
      });
      setForm(empty);
      onSaved();
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  };

  const onSubmit = (e) => {
    e.preventDefault();
    if (!who) {
      setError("Choose who this is about.");
      return;
    }
    if (!form.text.trim()) {
      setError("Write the moment first.");
      return;
    }
    save();
  };

  return (
    <form className="compose" onSubmit={onSubmit}>
      {people && (
        <fieldset className="field">
          <legend>Who is it about?</legend>
          <div className="chips">
            {people.map((p) => (
              <button
                key={p.id}
                type="button"
                className={who === p.id ? `chip on ${toneClass(p)}` : "chip"}
                aria-pressed={who === p.id}
                onClick={() => setWho(p.id)}
              >
                {p.name}
              </button>
            ))}
          </div>
        </fieldset>
      )}
      <label className="compose-label" htmlFor="moment-text">
        {people ? "What is happening?" : `What happened with ${name}?`}
      </label>
      <textarea
        id="moment-text"
        rows={3}
        maxLength={500}
        value={form.text}
        onChange={(e) => setForm({ ...form, text: e.target.value })}
        placeholder={people ? "Eye check-up in the morning" : "Burnt the dosa again and blamed the pan…"}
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
          <span>{people ? "Date" : "Date, if any"}</span>
          <input
            type="date"
            required={Boolean(people)}
            value={form.event_date}
            onChange={(e) => setForm({ ...form, event_date: e.target.value })}
          />
        </label>
        <button className="btn primary" type="submit" disabled={saving}>
          {saving ? "Saving…" : "Save"}
        </button>
      </div>

      {onCancel && (
        <button type="button" className="link-btn" onClick={onCancel}>
          Cancel
        </button>
      )}
      {error && <ErrorBox message={error} onRetry={saving ? null : save} retryLabel="Try again" />}
    </form>
  );
}
