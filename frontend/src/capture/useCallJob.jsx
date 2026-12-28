import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";

const POLL_MS = 2000;
const STAGES = {
  uploading: "Sending the file…",
  transcribing: "Sarvam is listening to the call…",
  finding_moments: "Finding the moments…",
  reading: "Sarvam is reading it…",
  finding_details: "Picking out the details…",
};

/** Start reading a call or document, then wait for its cards. `begin` returns { job_id }. */
export function useCallJob(onCards, firstStage = "transcribing") {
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

  const fail = (message) => {
    if (!aliveRef.current) return;
    setError(message);
    setPhase("error");
  };

  const poll = (jobId, started) => {
    pollRef.current = setTimeout(async () => {
      try {
        const status = await api.callStatus(jobId);
        if (!aliveRef.current) return;
        if (status.state === "done") {
          setPhase("pick");
          onCards({ cards: status.cards, transcript: null, recorded_at: status.recorded_at }, started);
        } else if (status.state === "failed") fail(status.error);
        else {
          setStage(status.stage);
          poll(jobId, started);
        }
      } catch (e) {
        fail(e.message);
      }
    }, POLL_MS);
  };

  const run = async (begin) => {
    setError(null);
    setStage("uploading");
    setPhase("working");
    try {
      const started = await begin();
      if (!aliveRef.current) return;
      setStage(firstStage);
      poll(started.job_id, started);
    } catch (e) {
      fail(e.message);
    }
  };

  return { phase, stage, error, setError, run };
}

export function CallJobProgress({ stage, note = "Longer calls take a few minutes. You can keep this screen open." }) {
  return (
    <div className="working">
      <div className="loading" aria-hidden="true">
        <span className="dot" />
        <span className="dot" />
        <span className="dot" />
      </div>
      <p className="center" aria-live="polite">{STAGES[stage] ?? "Working…"}</p>
      <p className="center muted small">{note}</p>
    </div>
  );
}
