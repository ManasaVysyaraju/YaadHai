import { useState } from "react";
import { api } from "../api.js";
import { ErrorBox, MOMENT_TYPES, typeMeta } from "../components.jsx";

/**
 * Show each draft card to keep, edit or remove. Only kept cards are saved.
 * A recording (source "voice_note" or "call") then gets a short summary to check.
 */
export default function ReviewCards({ drafts, transcript, source, recordedAt, people, onSaved, onCancel }) {
  const [cards, setCards] = useState(() =>
    drafts.map((d, i) => ({
      key: i,
      keep: true,
      person_id: d.person_id ?? "",
      text: d.text,
      type: d.type,
      event_date: d.event_date ?? "",
      person_unclear: d.person_unclear,
      person_said: d.person_said,
      date_unclear: d.date_unclear,
      when_said: d.when_said,
      quote: d.quote,
    }))
  );
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const [showTranscript, setShowTranscript] = useState(false);
  const [summary, setSummary] = useState(null); // null until the cards are settled
  const isDocument = source === "document";
  const isRecording = source === "voice_note" || source === "call";

  const update = (key, fields) =>
    setCards((all) => all.map((c) => (c.key === key ? { ...c, ...fields } : c)));

  const kept = cards.filter((c) => c.keep);
  const needPerson = kept.filter((c) => !c.person_id);
  const emptyText = kept.some((c) => !c.text.trim());
  const knownNames = new Set(people.map((p) => p.name.toLowerCase()));

  const keptCards = () =>
    kept.map((c) => ({
      person_id: Number(c.person_id),
      text: c.text.trim(),
      type: c.type,
      event_date: c.event_date || null,
    }));

  const ready = () => {
    if (needPerson.length) {
      document.getElementById(`draft-${needPerson[0].key}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
      setError(
        needPerson.length === 1
          ? "One card doesn't say who it's about. Pick a person for it, or remove it."
          : `${needPerson.length} cards don't say who they're about. Pick a person for each, or remove them.`
      );
      return false;
    }
    if (emptyText) {
      setError("A kept card is empty. Write something or remove it.");
      return false;
    }
    return true;
  };

  // The summary comes after the cards are chosen, so nothing removed can end up in it.
  const summarize = async () => {
    if (!ready()) return;
    setSaving(true);
    setError(null);
    try {
      setSummary((await api.summarizeCards(keptCards())).summary);
    } catch (e) {
      setSummary("");
      setError(`${e.message} You can also write your own summary, or leave it empty.`);
    } finally {
      setSaving(false);
    }
  };

  const save = async () => {
    if (!ready()) return;
    setSaving(true);
    setError(null);
    try {
      const result = await api.approveCards(keptCards(), {
        source,
        recorded_at: recordedAt ?? null,
        summary: summary?.trim() || null,
      });
      onSaved(result.saved);
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  };

  if (drafts.length === 0) {
    return (
      <div className="capture">
        <h2>No moments found</h2>
        <p className="muted">
          {isDocument
            ? "We couldn't find anything to save in that. Try a clearer photo, or tell us what to look for."
            : "We couldn't find a moment to save in that. Try mentioning something specific, like what someone cooked, said or is planning."}
        </p>
        {transcript && <p className="heard">We heard: “{transcript}”</p>}
        <button type="button" className="btn primary block" onClick={onCancel}>
          OK
        </button>
      </div>
    );
  }

  const cardCount = `${kept.length} ${kept.length === 1 ? "card" : "cards"}`;

  if (summary !== null) {
    return (
      <div className="review">
        <div className="capture-head">
          <h2>Summary</h2>
          <button type="button" className="link-btn" onClick={() => { setSummary(null); setError(null); }} disabled={saving}>
            Back to cards
          </button>
        </div>
        <p className="muted small">
          Made only from the {cardCount} you kept. Edit it, or clear it to save without one.
        </p>
        <textarea
          rows={4}
          maxLength={300}
          value={summary}
          onChange={(e) => setSummary(e.target.value)}
          aria-label="Summary"
          placeholder="No summary"
          disabled={saving}
        />
        {error && <ErrorBox message={error} onRetry={saving ? null : summary ? save : summarize} retryLabel="Try again" />}
        <div className="form-actions">
          <button type="button" className="btn primary block" onClick={save} disabled={saving}>
            {saving ? "One moment…" : `Save ${cardCount}`}
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="review">
      <div className="capture-head">
        <h2>
          {drafts.length === 1 ? "1 moment found" : `${drafts.length} moments found`}
        </h2>
        <button type="button" className="link-btn" onClick={onCancel} disabled={saving}>
          Discard all
        </button>
      </div>
      <p className="muted small">Keep, edit or remove each card. Nothing is saved until you tap Save.</p>

      {transcript && (
        <button type="button" className="link-btn heard-toggle" onClick={() => setShowTranscript((v) => !v)}>
          {showTranscript ? "Hide what we heard" : "Show what we heard"}
        </button>
      )}
      {showTranscript && <p className="heard">“{transcript}”</p>}

      <ul className="review-list">
        {cards.map((c) => {
          const meta = typeMeta(c.type);
          return (
            <li
              key={c.key}
              id={`draft-${c.key}`}
              className={`draft ${c.type} ${c.keep ? "" : "removed"} ${c.keep && !c.person_id ? "needs-person" : ""}`}
            >
              <div className="draft-top">
                <span className="moment-type">
                  <span aria-hidden="true">{meta.icon}</span> {meta.label}
                </span>
                <button
                  type="button"
                  className={c.keep ? "keep-toggle" : "keep-toggle off"}
                  onClick={() => update(c.key, { keep: !c.keep })}
                  aria-pressed={c.keep}
                >
                  {c.keep ? "✓ Keep" : "Removed · undo"}
                </button>
              </div>

              {c.keep && (
                <>
                  <textarea
                    rows={2}
                    maxLength={500}
                    value={c.text}
                    onChange={(e) => update(c.key, { text: e.target.value })}
                    aria-label="Card text"
                  />

                  {isDocument && c.quote && (
                    <p className="from-document">
                      <strong>The document says</strong>
                      {c.quote}
                    </p>
                  )}

                  <div className="type-chips small-chips" role="radiogroup" aria-label="Type of moment">
                    {MOMENT_TYPES.map((t) => (
                      <button
                        key={t.value}
                        type="button"
                        role="radio"
                        aria-checked={c.type === t.value}
                        className={c.type === t.value ? `type-chip on ${t.value}` : "type-chip"}
                        onClick={() => update(c.key, { type: t.value })}
                      >
                        <span aria-hidden="true">{t.icon}</span> {t.label}
                      </button>
                    ))}
                  </div>

                  <div className="draft-fields">
                    <label className={c.person_unclear && !c.confirmedPerson ? "ask" : ""}>
                      <span>
                        {c.person_unclear
                          ? c.person_said
                            ? `Who is this? We heard “${c.person_said}”`
                            : "Who is this about?"
                          : "About"}
                      </span>
                      <select
                        value={c.person_id}
                        onChange={(e) => update(c.key, { person_id: e.target.value, confirmedPerson: true })}
                      >
                        <option value="">Choose a person</option>
                        {people.map((p) => (
                          <option key={p.id} value={p.id}>
                            {p.name}
                            {p.relation ? ` (${p.relation})` : ""}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className={c.date_unclear && !c.event_date ? "ask" : ""}>
                      <span>
                        {c.date_unclear ? `When? ${isDocument ? "It says" : "You said"} “${c.when_said}”` : "Date, if any"}
                      </span>
                      <input
                        type="date"
                        value={c.event_date}
                        onChange={(e) => update(c.key, { event_date: e.target.value })}
                      />
                    </label>
                  </div>
                  {!c.person_id && c.person_said && !knownNames.has(c.person_said.toLowerCase()) && (
                    <p className="hint ask-hint">
                      “{c.person_said}” isn't in your people yet. Pick someone, remove this card, or
                      add {c.person_said} from the Home screen and record again.
                    </p>
                  )}
                  {c.type === "sensitive" && (
                    <p className="hint">Sensitive cards are never used for playful nudges.</p>
                  )}
                </>
              )}
            </li>
          );
        })}
      </ul>

      {error && <ErrorBox message={error} onRetry={saving ? null : isRecording ? summarize : save} retryLabel="Try again" />}

      <div className="form-actions">
        <button
          type="button"
          className="btn primary block"
          onClick={isRecording ? summarize : save}
          disabled={saving || kept.length === 0}
        >
          {saving
            ? isRecording
              ? "Writing a short summary…"
              : "Saving…"
            : kept.length === 0
              ? "No cards kept"
              : needPerson.length
                ? `Choose who ${needPerson.length === 1 ? "1 card is" : `${needPerson.length} cards are`} about`
                : isRecording
                  ? `Keep ${cardCount}`
                  : `Save ${cardCount}`}
        </button>
      </div>
    </div>
  );
}
