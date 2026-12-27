import { useEffect, useState, useSyncExternalStore } from "react";
import { api } from "./api.js";
import { formatDate, go, todayISO } from "./components.jsx";
import { getDemo, setDemoDay, subscribeDemo } from "./demoDay.js";

export const useDemo = () => useSyncExternalStore(subscribeDemo, getDemo);

/** Only after a jump: says which day is being shown, and goes back. `locked` hides the button where it could lose work. */
export default function DemoBar({ locked }) {
  const { day } = useDemo();
  if (!day) return null;
  return (
    <div className="demo-bar" role="status">
      <span>
        <small>Showing</small>
        {formatDate(day)}
      </span>
      {!locked && (
        <button type="button" className="btn primary" onClick={() => setDemoDay(null)}>
          Back to today
        </button>
      )}
    </div>
  );
}

/** On a sample call card: jump to the next day that has something to ask about. */
export function NextReason() {
  const { available } = useDemo();
  const [next, setNext] = useState(null);

  useEffect(() => {
    if (!available) return undefined;
    let alive = true;
    // An extra for the sample family: if it fails, the call card still works.
    api
      .calendar()
      .then((items) => {
        const found = items.find((i) => i.kind === "call" && i.person.sample && i.date > todayISO() && i.ask_about.length);
        if (alive) setNext(found ?? null);
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [available]);

  if (!available || !next) return null;
  const jump = () => {
    setDemoDay(next.date);
    go("/");
  };
  return (
    <div className="next-reason">
      <p>
        {next.person.name} has something coming up: “{next.ask_about[0].text}” See how the app reminds you afterwards.
      </p>
      <button type="button" className="btn ghost" onClick={jump}>
        See Home on {formatDate(next.date)}
      </button>
    </div>
  );
}
