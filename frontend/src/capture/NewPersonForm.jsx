import { useState } from "react";
import { api } from "../api.js";
import { ErrorBox } from "../components.jsx";

const GAPS = [1, 2, 3, 7, 14];
const gapLabel = (g) => (g === 1 ? "Every day" : g === 7 ? "Every week" : g === 14 ? "Every 2 weeks" : `Every ${g} days`);

/** A person the chat was asked to add. Nothing is saved until the user taps Save. */
export default function NewPersonForm({ draft, onDone }) {
  const [form, setForm] = useState({ ...draft, call_gap_days: draft.call_gap_days ?? 3 });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const gaps = [...new Set([...GAPS, form.call_gap_days])].sort((a, b) => a - b);

  const set = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  const save = async () => {
    setSaving(true);
    setError(null);
    try {
      const person = await api.addPerson({
        name: form.name,
        relation: form.relation,
        phone: form.phone.trim(),
        call_gap_days: form.call_gap_days,
        allowed_days: [0, 1, 2, 3, 4, 5, 6],
        preferred_time: "19:00",
      });
      onDone(person);
    } catch (e) {
      setError(e.message);
      setSaving(false);
    }
  };

  return (
    <form
      className="review form"
      onSubmit={(e) => {
        e.preventDefault();
        save();
      }}
    >
      <div className="capture-head">
        <h2>{form.name.trim() ? `Add ${form.name.trim()}` : "Add a person"}</h2>
        <button type="button" className="link-btn" onClick={() => onDone(null)} disabled={saving}>
          Discard
        </button>
      </div>
      <label className="field">
        <span>Name</span>
        <input required maxLength={60} value={form.name} onChange={set("name")} placeholder="Papa" />
      </label>
      <label className="field">
        <span>Relation, if you like</span>
        <input maxLength={40} value={form.relation} onChange={set("relation")} placeholder="Father" />
      </label>
      <label className="field">
        <span>Phone number</span>
        <input required type="tel" inputMode="tel" value={form.phone} onChange={set("phone")} placeholder="+91 90000 00000" />
      </label>
      <label className="field">
        <span>Call</span>
        <select value={form.call_gap_days} onChange={(e) => setForm({ ...form, call_gap_days: Number(e.target.value) })}>
          {gaps.map((g) => (
            <option key={g} value={g}>
              {gapLabel(g)}
            </option>
          ))}
        </select>
      </label>
      <p className="muted small">Not saved yet. Calls are set for any day, around 7 pm.</p>
      {error && <ErrorBox message={error} onRetry={saving ? null : save} retryLabel="Try again" />}
      <button type="submit" className="btn primary block" disabled={saving}>
        {saving ? "Saving…" : "Save person"}
      </button>
    </form>
  );
}
