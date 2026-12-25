import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { Avatar, ErrorBox, Loading, NudgePill, typeMeta } from "../components.jsx";

export default function PeopleScreen() {
  const [people, setPeople] = useState(null);
  const [error, setError] = useState(null);

  const load = useCallback(async () => {
    setError(null);
    setPeople(null);
    try {
      setPeople(await api.listPeople());
    } catch (e) {
      setError(e.message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (error) return <ErrorBox message={error} onRetry={load} />;
  if (!people) return <Loading />;

  const sorted = [...people].sort((a, b) => a.next_nudge_date.localeCompare(b.next_nudge_date));

  return (
    <section>
      <div className="hero-text">
        <h1>Your people</h1>
        <p className="muted">Little moments, real reasons to call home.</p>
      </div>

      {sorted.length === 0 ? (
        <div className="empty-state">
          <div className="empty-art" aria-hidden="true">
            <span>☎</span>
          </div>
          <h2>Who do you miss?</h2>
          <p className="muted">
            Add someone you want to call more often. Then save a small moment, like the dosa Papa
            burnt, so the next call has something to talk about.
          </p>
          <a className="btn primary" href="#/add">
            Add your first person
          </a>
        </div>
      ) : (
        <>
          <ul className="people">
            {sorted.map((p) => (
              <li key={p.id}>
                <a className="person-card" href={`#/person/${p.id}`}>
                  <Avatar name={p.name} />
                  <div className="person-main">
                    <div className="person-top">
                      <strong className="person-name">{p.name}</strong>
                      <NudgePill date={p.next_nudge_date} />
                    </div>
                    {p.relation && <div className="muted small">{p.relation}</div>}
                    {p.latest_moment ? (
                      <p className="quote">
                        <span aria-hidden="true">{typeMeta(p.latest_moment.type).icon} </span>
                        {p.latest_moment.text}
                      </p>
                    ) : (
                      <p className="quote faint">No moments yet. Add one.</p>
                    )}
                  </div>
                </a>
              </li>
            ))}
          </ul>
          <a className="fab" href="#/add">
            <span aria-hidden="true">+</span> Add person
          </a>
        </>
      )}
    </section>
  );
}
