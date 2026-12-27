import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { ErrorBox } from "../components.jsx";

const POLL_MS = 3000;
const STAGES = {
  uploading: "Sending the recording…",
  transcribing: "Sarvam is listening to the call. Longer calls take a few minutes.",
  finding_moments: "Finding the moments…",
};

function sizeLabel(bytes) {
  return bytes > 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.ceil(bytes / 1024)} KB`;
}

/** Upload a call recording the user made themselves, after they confirm consent. */
export default function CallUpload({ personId, name, onCards, onCancel }) {
  const [file, setFile] = useState(null);
  const [consent, setConsent] = useState(false);
  const [phase, setPhase] = useState("pick"); // pick | working | error
  const [stage, setStage] = useState("uploading");
  const [error, setError] = useState(null);
  const pollRef = useRef(null);
  const aliveRef = useRef(true);

  useEffect(() => {
    // Set on every mount: React runs effects twice in development.
    aliveRef.current = true;
    return () => {
      aliveRef.current = false;
      clearTimeout(pollRef.current);
    };
  }, []);

  const poll = (jobId) => {
    pollRef.current = setTimeout(async () => {
      if (!aliveRef.current) return;
      try {
        const status = await api.callStatus(jobId);
        if (!aliveRef.current) return;
        if (status.state === "done") {
          setFile(null);
          onCards({ cards: status.cards, transcript: null, recorded_at: status.recorded_at });
        } else if (status.state === "failed") {
          setError(status.error);
          setPhase("error");
        } else {
          setStage(status.stage);
          poll(jobId);
        }
      } catch (e) {
        setError(e.message);
        setPhase("error");
      }
    }, POLL_MS);
  };

  const submit = async () => {
    if (!file) return setError("Choose a recording first.");
    if (!consent) return setError("Please confirm that everyone on the call agreed to the recording.");
    setError(null);
    setStage("uploading");
    setPhase("working");
    try {
      const { job_id } = await api.uploadCall(file, personId, consent);
      setStage("transcribing");
      poll(job_id);
    } catch (e) {
      setError(e.message);
      setPhase("error");
    }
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
            records calls.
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
        <div className="working">
          <div className="loading" aria-hidden="true">
            <span className="dot" />
            <span className="dot" />
            <span className="dot" />
          </div>
          <p className="center" aria-live="polite">{STAGES[stage] ?? "Working…"}</p>
          <p className="center muted small">You can keep this screen open.</p>
        </div>
      )}

      <p className="privacy">
        🔒 Sarvam processes the recording to find moments. We delete the audio and the transcript
        after the cards are made, and save only the cards and summary you keep.
      </p>
    </div>
  );
}
