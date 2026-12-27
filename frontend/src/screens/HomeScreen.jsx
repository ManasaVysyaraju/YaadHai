import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import {
  Avatar,
  ErrorBox,
  Loading,
  NudgePill,
  daysFromToday,
  formatDate,
  toneClass,
  typeMeta,
} from "../components.jsx";
import { CallLink, useCallSaved } from "../calling.jsx";
import HangingPhone from "../HangingPhone.jsx";
import { Icon } from "../icons.jsx";
import { DateBlock } from "./CalendarScreen.jsx";

/**
 * Reasons the phone can give. The nudge rules pick the first one; each ring
 * moves to the next person's latest moment. Sensitive moments are left out.
 */
function reasonsToCall(people, nudge) {
  const reasons = [];
  if (nudge) {
    reasons.push({
      title: "Today's reason to call",
      person: nudge.person,
      momentId: nudge.moment?.id,
      text: nudge.moment?.text ?? nudge.question,
      isQuestion: !nudge.moment,
      date: nudge.moment?.event_date,
    });
  }
  for (const p of people) {
    const m = p.latest_moment;
    if (p.id === nudge?.person.id || !m || m.type === "sensitive") continue;
    reasons.push({ title: "A little something from", person: p, momentId: m.id, text: m.text, date: m.event_date });
  }
  return reasons;
}

export default function HomeScreen() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [turn, setTurn] = useState(0);

  const load = useCallback(async () => {
    setError(null);
    setData(null);
    try {
      // People first: a new visitor's private session starts with this call.
      const people = await api.listPeople();
      if (!people.length) return setData({ people, reasons: [], events: [] });
      const [{ nudge }, calendar] = await Promise.all([api.todaysNudge(), api.calendar()]);
      people.sort((a, b) => a.next_nudge_date.localeCompare(b.next_nudge_date));
      setData({
        people,
        reasons: reasonsToCall(people, nudge),
        events: calendar.filter((i) => i.kind === "event" && daysFromToday(i.date) >= 0).slice(0, 3),
      });
    } catch (e) {
      setError(e.message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);
  useCallSaved(load);

  const reasons = data?.reasons ?? [];
  const reason = reasons.length ? reasons[turn % reasons.length] : null;

  return (
    <>
      <section className="hero">
        <div className="hero-inner">
          <div className="hero-copy">
            <h1>Yaad hai?</h1>
            {reason ? (
              <div key={turn} className="reason" aria-live="polite">
                <p className="reason-who">
                  {reason.title} <strong>{reason.person.name}</strong>
                </p>
                <p className="reason-text">{reason.text}</p>
                {reason.date && <p className="reason-date">{formatDate(reason.date)}</p>}
                <div className="reason-actions">
                  <CallLink
                    person={reason.person}
                    momentIds={reason.momentId ? [reason.momentId] : []}
                    className="btn primary"
                  >
                    <Icon name="phone" size={20} /> Call {reason.person.name}
                  </CallLink>
                  <a className="btn ghost" href={`#/call/${reason.person.id}`}>
                    What to talk about
                  </a>
                </div>
              </div>
            ) : (
              <p className="hero-line">
                {data?.people.length
                  ? "Save a small moment, and this phone will remind you of it."
                  : "Small family moments, and real reasons to call home."}
              </p>
            )}
          </div>
          <HangingPhone
            onRing={() => setTurn((n) => n + 1)}
            label={reasons.length > 1 ? "Ring the phone for another reason to call" : "Ring the phone"}
          />
        </div>
        <p className="hero-hint">
          <span>{reasons.length > 1 ? "Tap the phone. More reasons!" : "Psst. Give me a swing!"}</span>
        </p>
      </section>

      {error && <ErrorBox message={error} onRetry={load} />}
      {!data && !error && <Loading />}

      {data && data.people.length === 0 && (
        <section className="empty-state">
          <h2>Who do you miss?</h2>
          <p className="muted">Start with one person you want to call more often.</p>
          <a className="btn primary" href="#/add">
            <Icon name="plus" size={20} /> Add your first person
          </a>
          <p className="muted">Just looking around? See what it finds in a phone call.</p>
          <a className="btn ghost" href="#/sample">
            <Icon name="phone" size={20} /> Try a sample call
          </a>
        </section>
      )}

      {data && data.people.length > 0 && (
        <>
          <section>
            <div className="section-head">
              <h2>Your people</h2>
              <a className="head-link" href="#/sample">
                <Icon name="phone" size={20} /> Try a sample call
              </a>
            </div>
            <ul className="people">
              {data.people.map((p) => (
                <PersonCard key={p.id} person={p} />
              ))}
              <li>
                <a className="add-tile" href="#/add">
                  <span className="add-plus">
                    <Icon name="plus" size={34} />
                  </span>
                  Add person
                </a>
              </li>
            </ul>
          </section>

          <section>
            <div className="section-head">
              <h2>Coming up</h2>
              <a className="head-link" href="#/calendar">
                <Icon name="calendar" size={20} /> Calendar
              </a>
            </div>
            {data.events.length === 0 ? (
              <a className="empty-note" href="#/calendar">
                No dates saved yet. Add one, like a check-up or a birthday.
              </a>
            ) : (
              <ul className="upcoming">
                {data.events.map((e) => (
                  <li key={e.moment.id}>
                    <a className="upcoming-card" href={`#/person/${e.person.id}`}>
                      <DateBlock iso={e.date} person={e.person} />
                      <span className="upcoming-main">
                        <strong>{e.person.name}</strong>
                        <span>{e.moment.text}</span>
                      </span>
                    </a>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </>
  );
}

function PersonCard({ person: p }) {
  const m = p.latest_moment;
  return (
    <li className={`person-card ${toneClass(p)}`}>
      <div className="person-top">
        <Avatar name={p.name} person={p} size={56} />
        <CallLink person={p} className="round-call" aria-label={`Call ${p.name}`}>
          <Icon name="phone" size={22} />
        </CallLink>
      </div>
      <h3>
        <a className="card-link" href={`#/person/${p.id}`}>
          {p.name}
        </a>
      </h3>
      {p.relation && p.relation !== p.name && <p className="person-relation">{p.relation}</p>}
      <p className="person-moment">
        {m ? `${typeMeta(m.type).icon} ${m.text}` : "No moments yet. Tap to add one."}
      </p>
      <NudgePill date={p.next_nudge_date} />
    </li>
  );
}
