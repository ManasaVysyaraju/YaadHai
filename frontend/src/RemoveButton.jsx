import { useState } from "react";
import { ErrorBox } from "./components.jsx";

/** Deleting takes two taps, and says exactly what will go. */
export default function RemoveButton({ label, question, confirmLabel = "Yes, delete", onRemove }) {
  const [phase, setPhase] = useState("idle"); // idle | asking | working
  const [error, setError] = useState(null);

  const remove = async () => {
    setPhase("working");
    setError(null);
    try {
      await onRemove();
    } catch (e) {
      setError(e.message);
      setPhase("asking");
    }
  };

  if (phase === "idle") {
    return (
      <button type="button" className="link-btn" onClick={() => setPhase("asking")}>
        {label}
      </button>
    );
  }
  return (
    <div className="confirm-remove" role="group" aria-label={question}>
      <p>{question}</p>
      <button type="button" className="btn primary small-btn" onClick={remove} disabled={phase === "working"}>
        {phase === "working" ? "Deleting…" : confirmLabel}
      </button>
      <button type="button" className="btn ghost small-btn" onClick={() => setPhase("idle")} disabled={phase === "working"}>
        Keep
      </button>
      {error && <ErrorBox message={error} onRetry={remove} />}
    </div>
  );
}
