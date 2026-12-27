import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { ErrorBox, Loading, go } from "../components.jsx";
import ReviewCards from "../capture/ReviewCards.jsx";
import { CallJobProgress, useCallJob } from "../capture/useCallJob.jsx";

/** An invented call, read live by Sarvam, so anyone can try the app in a minute. */
export default function SampleCallScreen() {
  const [sample, setSample] = useState(null); // { lines, people }
  const [loadError, setLoadError] = useState(null);
  const [drafts, setDrafts] = useState(null);
  const [audioTry, setAudioTry] = useState(0);
  const [audioFailed, setAudioFailed] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [removeError, setRemoveError] = useState(null);

  const load = useCallback(async () => {
    setLoadError(null);
    try {
      setSample(await api.sampleCall());
    } catch (e) {
      setLoadError(e.message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const job = useCallJob((result, started) => {
    setSample((s) => ({ ...s, people: started.people }));
    setDrafts(result);
  });
  const read = () => job.run(api.readSampleCall);

  const remove = async () => {
    setRemoving(true);
    setRemoveError(null);
    try {
      await api.removeSample();
      go("/");
    } catch (e) {
      setRemoveError(e.message);
      setRemoving(false);
    }
  };

  if (loadError) return <ErrorBox message={loadError} onRetry={load} />;
  if (!sample) return <Loading />;

  if (drafts) {
    const papa = sample.people.find((p) => p.name === "Papa");
    return (
      <section className="narrow">
        <ReviewCards
          drafts={drafts.cards}
          source="call"
          recordedAt={drafts.recorded_at}
          people={sample.people}
          onSaved={() => go(`/call/${papa.id}`)}
          onCancel={() => setDrafts(null)}
        />
      </section>
    );
  }

  const working = job.phase === "working";
  return (
    <section className="narrow">
      <a href="#/" className="back">
        ← Home
      </a>
      <div className="capture">
        <h1>Try a sample call</h1>
        <p className="muted">
          Meera called her Papa. Find the small moments in their call, and get a reason for the next one.
        </p>
        <audio
          key={audioTry}
          className="sample-audio"
          controls
          preload="none"
          src={`/api/sample/call.wav?try=${audioTry}`}
          onError={() => setAudioFailed(true)}
          aria-label="Sample call between Meera and her Papa"
        />
        {audioFailed && (
          <ErrorBox
            message="The sample call could not be played."
            onRetry={() => {
              setAudioFailed(false);
              setAudioTry((n) => n + 1);
            }}
          />
        )}
        <details className="type-instead">
          <summary>Read the call</summary>
          <ul className="call-lines">
            {sample.lines.map((line, i) => (
              <li key={i}>
                <strong>{line.who}</strong> {line.text}
              </li>
            ))}
          </ul>
        </details>
        {working ? (
          <CallJobProgress stage={job.stage} note="This usually takes under half a minute. Listen to the call while you wait." />
        ) : (
          <button type="button" className="btn primary block" onClick={read} disabled={removing}>
            Find the moments
          </button>
        )}
        {job.error && <ErrorBox message={job.error} onRetry={read} />}
        <p className="privacy">
          The family is invented, and Sarvam's Bulbul speaks both voices. Your own people stay separate.
        </p>
      </div>
      {sample.people.length > 0 && !working && (
        <button type="button" className="link-btn" onClick={remove} disabled={removing}>
          {removing ? "Removing…" : "Remove the sample family and its moments"}
        </button>
      )}
      {removeError && <ErrorBox message={removeError} onRetry={remove} />}
    </section>
  );
}
