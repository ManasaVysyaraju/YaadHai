import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import {
  Avatar,
  DAY_NAMES,
  ErrorBox,
  Loading,
  daysFromToday,
  formatDate,
  formatTime,
  parseISO,
  toISO,
  todayISO,
  toneClass,
  typeMeta,
} from "../components.jsx";
import { CallLink, useCallSaved } from "../calling.jsx";
import { Icon } from "../icons.jsx";
import MomentForm from "../MomentForm.jsx";

export function DateBlock({ iso, person }) {
  const day = parseISO(iso);
  return (
    <span className={`date-block ${person ? toneClass(person) : ""}`}>
      <small>{day.toLocaleDateString(undefined, { month: "short" })}</small>
      <strong>{day.getDate()}</strong>
      <small>{day.toLocaleDateString(undefined, { weekday: "short" })}</small>
    </span>
  );
}

function relativeDay(iso) {
  const days = daysFromToday(iso);
  if (days === 0) return "Today";
  if (days === 1) return "Tomorrow";
  if (days === -1) return "Yesterday";
  return days > 0 ? `In ${days} days` : `${-days} days ago`;
}

// The weeks to draw for a month, Monday first, with blanks before day 1.
function monthCells(year, month) {
  const blanks = (new Date(year, month, 1).getDay() + 6) % 7;
  const count = new Date(year, month + 1, 0).getDate();
  return [
    ...Array(blanks).fill(null),
    ...Array.from({ length: count }, (_, i) => toISO(new Date(year, month, i + 1))),
  ];
}

export default function CalendarScreen() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [picked, setPicked] = useState(null);
  const [adding, setAdding] = useState(false);
  const [month, setMonth] = useState(() => {
    const now = parseISO(todayISO());
    return new Date(now.getFullYear(), now.getMonth(), 1);
  });

  const load = useCallback(async () => {
    setError(null);
    try {
      const people = await api.listPeople();
      setData({ people, items: await api.calendar() });
    } catch (e) {
      setError(e.message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);
  useCallSaved(load);

  if (error) return <ErrorBox message={error} onRetry={load} />;
  if (!data) return <Loading />;

  const byDay = {};
  for (const item of data.items) (byDay[item.date] ??= []).push(item);

  const today = todayISO();
  const moveMonth = (by) => setMonth(new Date(month.getFullYear(), month.getMonth() + by, 1));
  const days = picked ? [picked] : Object.keys(byDay).filter((d) => d >= today).sort();

  return (
    <section>
      <div className="page-head">
        <h1>Calendar</h1>
        {data.people.length > 0 && !adding && (
          <button type="button" className="btn primary" onClick={() => setAdding(true)}>
            <Icon name="plus" size={20} /> Add a date
          </button>
        )}
      </div>

      <div className="calendar-layout">
        <div className="calendar">
          <div className="calendar-head">
            <button type="button" className="round-btn" onClick={() => moveMonth(-1)} aria-label="Previous month">
              <Icon name="left" />
            </button>
            <h2 aria-live="polite">
              {month.toLocaleDateString(undefined, { month: "long", year: "numeric" })}
            </h2>
            <button type="button" className="round-btn" onClick={() => moveMonth(1)} aria-label="Next month">
              <Icon name="right" />
            </button>
          </div>
          <div className="calendar-grid">
            {DAY_NAMES.map((d) => (
              <span key={d} className="weekday">
                {d}
              </span>
            ))}
            {monthCells(month.getFullYear(), month.getMonth()).map((iso, i) => {
              if (!iso) return <span key={`blank-${i}`} />;
              const items = byDay[iso] ?? [];
              const className = ["cal-day", iso === today && "today", iso === picked && "picked"]
                .filter(Boolean)
                .join(" ");
              return (
                <button
                  key={iso}
                  type="button"
                  className={className}
                  aria-pressed={iso === picked}
                  aria-label={`${formatDate(iso)}, ${items.length} planned`}
                  onClick={() => {
                    setPicked(iso === picked ? null : iso);
                    setAdding(false);
                  }}
                >
                  {parseISO(iso).getDate()}
                  <span className="marks">
                    {items.slice(0, 3).map((item, n) => (
                      <i key={n} className={`mark ${item.kind} ${toneClass(item.person)}`} />
                    ))}
                  </span>
                </button>
              );
            })}
          </div>
          <p className="legend">
            <span>
              <i className="mark event" /> Something happening
            </span>
            <span>
              <i className="mark call" /> Good day to call
            </span>
          </p>
        </div>

        <div className="timeline-side">
          {adding && (
            <MomentForm
              key={picked ?? "new"}
              people={data.people}
              type="follow_up"
              date={picked ?? today}
              onCancel={() => setAdding(false)}
              onSaved={() => {
                setAdding(false);
                load();
              }}
            />
          )}
          <div className="section-head">
            <h2>{picked ? formatDate(picked) : "Coming up"}</h2>
            {picked && (
              <button type="button" className="head-link" onClick={() => setPicked(null)}>
                Show all
              </button>
            )}
          </div>
          {data.people.length === 0 ? (
            <div className="empty-state">
              <p className="muted">Add a person first, and their dates will show up here.</p>
              <a className="btn primary" href="#/add">
                <Icon name="plus" size={20} /> Add person
              </a>
            </div>
          ) : picked && !byDay[picked] ? (
            <p className="empty-note">Nothing on this day. Tap “Add a date” to plan something.</p>
          ) : (
            <ol className="timeline">
              {days.map((iso) => (
                <li key={iso}>
                  <DateBlock iso={iso} />
                  <div className="timeline-items">
                    <p className="when">{relativeDay(iso)}</p>
                    {byDay[iso].map((item, i) => (
                      <TimelineItem key={i} item={item} />
                    ))}
                  </div>
                </li>
              ))}
            </ol>
          )}
        </div>
      </div>
    </section>
  );
}

function TimelineItem({ item }) {
  const { person } = item;
  const isCall = item.kind === "call";
  return (
    <div className={isCall ? "timeline-item" : `timeline-item event ${item.moment.type}`}>
      <Avatar name={person.name} person={person} size={42} />
      <div className="timeline-main">
        <a className="card-link" href={`#/person/${person.id}`}>
          {isCall ? `Call ${person.name}` : person.name}
        </a>
        {isCall ? (
          <>
            {(item.time || item.overdue) && (
              <p className="muted small">
                {[item.overdue && "It has been a while", item.time && `around ${formatTime(item.time)}`]
                  .filter(Boolean)
                  .join(", ")}
              </p>
            )}
            {item.ask_about.map((m) => (
              <p key={m.id}>Ask how it went: {m.text}</p>
            ))}
            {item.ask_about.length === 0 &&
              (item.last_moment ? (
                <p className="last-moment">
                  Last time: {typeMeta(item.last_moment.type).icon} {item.last_moment.text}
                </p>
              ) : (
                <p>Ask: {item.question}</p>
              ))}
          </>
        ) : (
          <p>
            {typeMeta(item.moment.type).icon} {item.moment.text}
          </p>
        )}
      </div>
      {isCall && (
        <CallLink person={person} className="round-call" aria-label={`Call ${person.name}`}>
          <Icon name="phone" size={20} />
        </CallLink>
      )}
    </div>
  );
}
