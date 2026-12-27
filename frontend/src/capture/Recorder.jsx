import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { ErrorBox } from "../components.jsx";
import { Icon } from "../icons.jsx";

const MAX_SECONDS = 30;

export function pickMimeType() {
  if (typeof MediaRecorder === "undefined") return null;
  for (const type of ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus"]) {
    if (MediaRecorder.isTypeSupported?.(type)) return type;
  }
  return "";
}

/**
 * Record up to 30 seconds, send it to our backend, and hand back the draft cards.
 * The audio stays only in this page's memory (for Retry) and is dropped after.
 */
export default function Recorder({ personId, name, onCards, onCancel }) {
  const [phase, setPhase] = useState("idle"); // idle | recording | sending | error
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState(null);
  const blobRef = useRef(null);
  const recorderRef = useRef(null);
  const streamRef = useRef(null);
  const timerRef = useRef(null);
  const aliveRef = useRef(true);

  const stopTracks = () => {
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    clearInterval(timerRef.current);
  };

  useEffect(() => {
    // Set on every mount: React runs effects twice in development.
    aliveRef.current = true;
    return () => {
      // Leaving the screen: stop the mic and drop any audio without sending it.
      aliveRef.current = false;
      if (recorderRef.current?.state === "recording") recorderRef.current.stop();
      stopTracks();
      blobRef.current = null;
    };
  }, []);

  const send = async () => {
    setPhase("sending");
    setError(null);
    try {
      const result = await api.voiceNote(blobRef.current, personId);
      blobRef.current = null;
      if (aliveRef.current) onCards(result);
    } catch (e) {
      if (!aliveRef.current) return;
      setError(e.message);
      setPhase("error");
    }
  };

  const start = async () => {
    setError(null);
    const mimeType = pickMimeType();
    if (mimeType === null || !navigator.mediaDevices?.getUserMedia) {
      setError("This browser can't record audio here. Try Chrome, or open the app over https.");
      setPhase("error");
      return;
    }
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      setError("Allow microphone access to record a note, then try again.");
      setPhase("error");
      return;
    }
    streamRef.current = stream;
    const chunks = [];
    const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    recorderRef.current = recorder;
    recorder.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    recorder.onstop = () => {
      stopTracks();
      if (!aliveRef.current) return;
      if (!chunks.length) {
        setError("Nothing was recorded. Please try again.");
        setPhase("error");
        return;
      }
      blobRef.current = new Blob(chunks, { type: recorder.mimeType || mimeType || "audio/webm" });
      send();
    };
    recorder.start();
    setSeconds(0);
    setPhase("recording");
    const started = Date.now();
    timerRef.current = setInterval(() => {
      const s = Math.floor((Date.now() - started) / 1000);
      setSeconds(s);
      if (s >= MAX_SECONDS && recorder.state === "recording") recorder.stop();
    }, 200);
  };

  const stop = () => {
    if (recorderRef.current?.state === "recording") recorderRef.current.stop();
  };

  const left = Math.max(0, MAX_SECONDS - seconds);
  const progress = Math.min(1, seconds / MAX_SECONDS);

  return (
    <div className="capture">
      <div className="capture-head">
        <h2>Tell us about the call</h2>
        <button type="button" className="link-btn" onClick={onCancel} disabled={phase === "sending"}>
          Close
        </button>
      </div>

      {phase === "idle" && (
        <>
          <p className="muted">
            Up to 30 seconds, in any language mix. For example: “{name} burnt the dosa again, and
            the check-up is on Tuesday.”
          </p>
          <button type="button" className="mic" onClick={start} aria-label="Start recording">
            <Icon name="mic" size={44} />
          </button>
          <p className="center muted small">Tap to start</p>
        </>
      )}

      {phase === "recording" && (
        <>
          <div className="ring" style={{ "--p": progress }} role="timer" aria-live="off">
            <button type="button" className="mic recording" onClick={stop} aria-label="Stop recording">
              <span className="stop-square" aria-hidden="true" />
            </button>
          </div>
          <p className="center big-count">{left}s</p>
          <p className="center muted small">Listening… tap to stop</p>
        </>
      )}

      {phase === "sending" && (
        <div className="working">
          <div className="loading" aria-hidden="true">
            <span className="dot" />
            <span className="dot" />
            <span className="dot" />
          </div>
          <p className="center">Turning your note into cards…</p>
        </div>
      )}

      {phase === "error" && (
        <>
          <ErrorBox message={error} onRetry={blobRef.current ? send : start} />
          {blobRef.current && (
            <button type="button" className="btn ghost block" onClick={() => { blobRef.current = null; start(); }}>
              Record again
            </button>
          )}
        </>
      )}

      <p className="privacy">
        🔒 Sarvam turns your voice into text. The audio is deleted right after, and nothing is
        saved until you keep a card. The summary uses only the cards you keep.
      </p>
    </div>
  );
}
