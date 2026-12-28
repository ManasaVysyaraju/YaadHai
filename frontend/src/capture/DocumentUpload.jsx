import { useState } from "react";
import { api } from "../api.js";
import { ErrorBox } from "../components.jsx";
import { sizeLabel } from "./CallUpload.jsx";
import { CallJobProgress, useCallJob } from "./useCallJob.jsx";

const MAX_MB = 20;

/** Upload a photo or document, with an optional note on what to look for. */
export default function DocumentUpload({ personId, name, onCards, onCancel }) {
  const [file, setFile] = useState(null);
  const [instruction, setInstruction] = useState("");
  const { phase, stage, error, setError, run } = useCallJob((result) => {
    setFile(null);
    onCards(result);
  }, "reading");

  const submit = () => {
    if (file.size > MAX_MB * 1024 * 1024) return setError(`That file is too large. The limit is ${MAX_MB} MB.`);
    return run(() => api.uploadDocument(file, personId, instruction.trim()));
  };

  return (
    <div className="capture">
      <div className="capture-head">
        <h2>Add a photo or document</h2>
        <button type="button" className="link-btn" onClick={onCancel} disabled={phase === "working"}>
          Close
        </button>
      </div>

      {phase !== "working" && (
        <>
          <p className="muted">
            A wedding card becomes a follow-up. A medicine sheet becomes a list of what to buy. You
            check every card before it is saved for {name}.
          </p>
          <label className={file ? "file-drop has-file" : "file-drop"}>
            <input
              type="file"
              accept="image/jpeg,image/png,.pdf,.docx"
              onChange={(e) => {
                setFile(e.target.files?.[0] ?? null);
                setError(null);
              }}
            />
            <span className="file-icon" aria-hidden="true">{file ? "📄" : "⬆"}</span>
            {file ? (
              <span>
                <strong>{file.name}</strong>
                <span className="muted small"> · {sizeLabel(file.size)} · tap to change</span>
              </span>
            ) : (
              <span>Choose a photo, PDF or Word file</span>
            )}
          </label>

          <label>
            <span>What should we look for? (optional)</span>
            <textarea
              rows={2}
              maxLength={300}
              value={instruction}
              onChange={(e) => setInstruction(e.target.value)}
              placeholder="Only the tablets to buy"
            />
          </label>

          {error && <ErrorBox message={error} onRetry={phase === "error" && file ? submit : null} />}

          <button type="button" className="btn primary block" onClick={submit} disabled={!file}>
            Make cards
          </button>
        </>
      )}

      {phase === "working" && <CallJobProgress stage={stage} note="This usually takes under half a minute." />}

      <p className="privacy">
        🔒 Sarvam reads the file to find the details, and may keep its copy for up to 45 days. We
        delete ours right after it is read, and save only the cards you keep.
      </p>
    </div>
  );
}
