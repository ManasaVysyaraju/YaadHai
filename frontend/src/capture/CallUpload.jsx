import { useState } from "react";
import { api } from "../api.js";
import { ErrorBox } from "../components.jsx";
import { CallJobProgress, useCallJob } from "./useCallJob.jsx";

export function sizeLabel(bytes) {
  return bytes > 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.ceil(bytes / 1024)} KB`;
}

/** Upload a call recording the user made themselves, after they confirm consent. */
export default function CallUpload({ personId, name, onCards, onCancel }) {
  const [file, setFile] = useState(null);
  const [consent, setConsent] = useState(false);
  const { phase, stage, error, setError, run } = useCallJob((result) => {
    setFile(null);
    onCards(result);
  });

  const submit = () => {
    if (!file) return setError("Choose a recording first.");
    if (!consent) return setError("Please confirm that everyone on the call agreed to the recording.");
    return run(() => api.uploadCall(file, personId, consent));
  };

  return (
    <div className="capture">
      <div className="capture-head">
        <h2>Upload a call recording</h2>
        <button type="button" className="link-btn" onClick={onCancel} disabled={phase === "working"}>
          Close
        </button>
      </div>

      {phase !== "working" && (
        <>
          <p className="muted">
            Pick a recording of your call with {name} that you made yourself. Yaad Hai? never
            records calls. No recording? <a href="#/sample">Try a sample call</a>.
          </p>
          <label className={file ? "file-drop has-file" : "file-drop"}>
            <input
              type="file"
              accept="audio/*,.m4a,.mp3,.wav,.aac,.ogg,.opus,.amr,.flac,.webm"
              onChange={(e) => {
                setFile(e.target.files?.[0] ?? null);
                setError(null);
              }}
            />
            <span className="file-icon" aria-hidden="true">{file ? "🎧" : "⬆"}</span>
            {file ? (
              <span>
                <strong>{file.name}</strong>
                <span className="muted small"> · {sizeLabel(file.size)} · tap to change</span>
              </span>
            ) : (
              <span>Choose an audio file</span>
            )}
          </label>

          <label className="consent">
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            <span>
              Everyone on this call knew it was recorded and agreed to it being used to make
              reminders.
            </span>
          </label>

          {error && <ErrorBox message={error} onRetry={phase === "error" && file && consent ? submit : null} />}

          <button type="button" className="btn primary block" onClick={submit} disabled={!file || !consent}>
            Make cards
          </button>
        </>
      )}

      {phase === "working" && (
        <CallJobProgress stage={stage} />
      )}

      <p className="privacy">
        🔒 Sarvam processes the recording to find moments. We delete the audio and the transcript
        after the cards are made, and save only the cards and summary you keep.
      </p>
    </div>
  );
}
