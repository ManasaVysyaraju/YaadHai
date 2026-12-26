import { useState } from "react";
import { api } from "../api.js";
import { Avatar, DAY_NAMES, ErrorBox, go } from "../components.jsx";

const EMPTY = {
  name: "",
  relation: "",
  phone: "",
  call_gap_days: 3,
  allowed_days: [0, 1, 2, 3, 4, 5, 6],
  preferred_time: "19:00",
  last_call_date: "",
};

const RELATIONS = ["Mom", "Papa", "Nani", "Dadi", "Brother", "Sister", "Friend"];
const GAPS = [1, 2, 3, 7, 14];

export default function AddPersonScreen() {
  const [form, setForm] = useState(EMPTY);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  const set = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  const toggleDay = (day) => {
    const days = form.allowed_days.includes(day)
      ? form.allowed_days.filter((d) => d !== day)
      : [...form.allowed_days, day].sort();
    setForm({ ...form, allowed_days: days });
  };

  const save = async () => {
    setSaving(true);
    setError(null);
    try {
      const person = await api.addPerson({
        ...form,
        call_gap_days: Number(form.call_gap_days),
        preferred_time: form.preferred_time || null,
        last_call_date: form.last_call_date || null,
      });
      go(`/person/${person.id}`);
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  };

  const onSubmit = (e) => {
    e.preventDefault();
    if (form.allowed_days.length === 0) {
      setError("Pick at least one good day to call.");
      return;
    }
    save();
  };

  const gap = Number(form.call_gap_days);

  return (
    <section className="narrow">
      <a href="#/" className="back">
        ← Back
      </a>
      <div className="add-head">
        <Avatar name={form.name || "?"} size={64} />
        <div>
          <h1>{form.name.trim() ? `Add ${form.name.trim()}` : "Add a person"}</h1>
          <p className="muted small">Someone you want to call more often.</p>
        </div>
      </div>

      <form className="form" onSubmit={onSubmit}>
        <div className="panel">
          <h2 className="panel-title">Who</h2>
          <label className="field">
            <span>Name</span>
            <input required maxLength={60} value={form.name} onChange={set("name")} placeholder="Papa" />
          </label>
          <div className="field">
            <span>Relation</span>
            <div className="chips">
              {RELATIONS.map((r) => (
                <button
                  key={r}
                  type="button"
                  className={form.relation === r ? "chip on" : "chip"}
                  aria-pressed={form.relation === r}
                  onClick={() => setForm({ ...form, relation: form.relation === r ? "" : r })}
                >
                  {r}
                </button>
              ))}
            </div>
            <input
              maxLength={40}
              value={form.relation}
              onChange={set("relation")}
              placeholder="Or type one"
              aria-label="Relation"
            />
          </div>
          <label className="field">
            <span>Phone number</span>
            <input
              required
              type="tel"
              inputMode="tel"
              value={form.phone}
              onChange={set("phone")}
              placeholder="+91 90000 00000"
            />
          </label>
        </div>

        <div className="panel">
          <h2 className="panel-title">When to call</h2>
          <div className="field">
            <span>Call every</span>
            <div className="chips">
              {GAPS.map((g) => (
                <button
                  key={g}
                  type="button"
                  className={gap === g ? "chip on" : "chip"}
                  aria-pressed={gap === g}
                  onClick={() => setForm({ ...form, call_gap_days: g })}
                >
                  {g === 1 ? "Day" : g === 7 ? "Week" : g === 14 ? "2 weeks" : `${g} days`}
                </button>
              ))}
              <label className="chip-input">
                <input
                  required
                  type="number"
                  min={1}
                  max={90}
                  value={form.call_gap_days}
                  onChange={set("call_gap_days")}
                  aria-label="Days between calls"
                />
                days
              </label>
            </div>
          </div>
          <fieldset className="field">
            <legend>Good days</legend>
            <div className="days">
              {DAY_NAMES.map((name, i) => (
                <button
                  key={name}
                  type="button"
                  className={form.allowed_days.includes(i) ? "day on" : "day"}
                  aria-pressed={form.allowed_days.includes(i)}
                  aria-label={name}
                  onClick={() => toggleDay(i)}
                >
                  {name.slice(0, 2)}
                </button>
              ))}
            </div>
          </fieldset>
          <div className="two-col">
            <label className="field">
              <span>Good time</span>
              <input type="time" value={form.preferred_time} onChange={set("preferred_time")} />
            </label>
            <label className="field">
              <span>Last call</span>
              <input type="date" value={form.last_call_date} onChange={set("last_call_date")} />
            </label>
          </div>
        </div>

        {error && <ErrorBox message={error} onRetry={saving ? null : save} retryLabel="Try again" />}

        <div className="form-actions">
          <button className="btn primary block" type="submit" disabled={saving}>
            {saving ? "Saving…" : "Save person"}
          </button>
        </div>
      </form>
    </section>
  );
}
