// "Did you talk?": remember a tapped Call button, then ask once the user is back.
// Only this browser knows about the tap. It is cleared as soon as they answer.

import { useEffect, useState } from "react";
import { api, savedDate } from "./api.js";
import { ErrorBox, daysFromToday, go, realTodayISO, telLink } from "./components.jsx";

const KEY = "yh-pending-call";
const TAPPED = "yh:call-tapped";
const SAVED = "yh:call-saved";
const ASK_AFTER_MS = 3000; // time for the phone's dialer to open
const FORGET_AFTER_DAYS = 2;

let memory = null; // used when the browser blocks localStorage

function readPending() {
  let call = memory;
  try {
    call = JSON.parse(localStorage.getItem(KEY)) ?? memory;
  } catch {
    // Use the copy in memory.
  }
  // By the real date: a demo date days ahead must not make a real call look old.
  return call && daysFromToday(call.date, realTodayISO()) > -FORGET_AFTER_DAYS ? call : null;
}

function writePending(call) {
  memory = call;
  try {
    if (call) localStorage.setItem(KEY, JSON.stringify(call));
    else localStorage.removeItem(KEY);
  } catch {
    // The copy in memory still works for this visit.
  }
}

/** After deleting a person (or everyone), do not ask about a call with them. */
export function forgetCall(personId = null) {
  if (personId === null || readPending()?.personId === personId) {
    writePending(null);
    window.dispatchEvent(new Event(TAPPED));
  }
}

/** A Call button. momentIds are the moments on screen, so they are not repeated too soon. */
export function CallLink({ person, momentIds = [], children, ...props }) {
  const tapped = () => {
    writePending({ personId: person.id, name: person.name, date: savedDate(person), momentIds });
    window.dispatchEvent(new Event(TAPPED));
  };
  return (
    <a {...props} href={telLink(person.phone)} onClick={tapped}>
      {children}
    </a>
  );
}

/** Load a screen again after a call is saved. */
export function useCallSaved(reload) {
  useEffect(() => {
    window.addEventListener(SAVED, reload);
    return () => window.removeEventListener(SAVED, reload);
  }, [reload]);
}

export default function DidYouTalk() {
  const [call, setCall] = useState(readPending);
  const [phase, setPhase] = useState("ask"); // ask | saving | talked
  const [error, setError] = useState(null);

  useEffect(() => {
    let timer;
    const onTap = () => {
      clearTimeout(timer);
      setCall(null);
      timer = setTimeout(() => {
        setPhase("ask");
        setError(null);
        setCall(readPending());
      }, ASK_AFTER_MS);
    };
    window.addEventListener(TAPPED, onTap);
    return () => {
      clearTimeout(timer);
      window.removeEventListener(TAPPED, onTap);
    };
  }, []);

  if (!call) return null;

  const close = () => {
    writePending(null);
    setCall(null);
  };

  const talked = async () => {
    setPhase("saving");
    setError(null);
    try {
      await api.called(call.personId, call.date, call.momentIds);
      writePending(null);
      setPhase("talked");
      window.dispatchEvent(new Event(SAVED));
    } catch (e) {
      setError(e.message);
      setPhase("ask");
    }
  };

  const record = () => {
    close();
    go(`/person/${call.personId}/note`);
  };

  return (
    <section className="did-you-talk" aria-live="polite" aria-label="After your call">
      {phase === "talked" ? (
        <>
          <h2>Lovely! What happened?</h2>
          <p>Say it in 30 seconds, and you'll have a reason for the next call.</p>
          <div className="talk-actions">
            <button type="button" className="btn primary" onClick={record}>
              Record a note
            </button>
            <button type="button" className="btn ghost" onClick={close}>
              Maybe later
            </button>
          </div>
        </>
      ) : (
        <>
          <h2>Did you talk to {call.name}?</h2>
          <div className="talk-actions">
            <button type="button" className="btn primary" onClick={talked} disabled={phase === "saving"}>
              {phase === "saving" ? "Saving…" : "Yes, we talked"}
            </button>
            <button type="button" className="btn ghost" onClick={close} disabled={phase === "saving"}>
              Not yet
            </button>
          </div>
          {error && <ErrorBox message={error} onRetry={talked} />}
        </>
      )}
    </section>
  );
}
