import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { Avatar, ErrorBox, Loading, MOMENT_TYPES, toneClass } from "../components.jsx";
import MomentCard, { LanguagePicker, savedLanguage } from "./MomentCard.jsx";

/** Every saved moment in one place, filtered by person or type. */
export default function MomentsScreen() {
  const [moments, setMoments] = useState(null);
  const [error, setError] = useState(null);
  const [who, setWho] = useState(null);
  const [type, setType] = useState(null);
  const [language, setLanguage] = useState(savedLanguage);

  const load = useCallback(async () => {
    setError(null);
    try {
      setMoments(await api.listMoments());
    } catch (e) {
      setError(e.message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (error) return <ErrorBox message={error} onRetry={load} />;
  if (!moments) return <Loading />;

  const people = [...new Map(moments.map((m) => [m.person.id, m.person])).values()];
  const shown = moments.filter((m) => (!who || m.person.id === who) && (!type || m.type === type));

  return (
    <section>
      <div className="page-head">
        <h1>Moments</h1>
        {moments.length > 0 && <LanguagePicker value={language} onChange={setLanguage} />}
      </div>

      {moments.length === 0 ? (
        <div className="empty-state">
          <h2>Nothing saved yet</h2>
          <p className="muted">Open a person and tell us one small thing about them.</p>
          <a className="btn primary" href="#/">
            Choose a person
          </a>
        </div>
      ) : (
        <>
          <div className="filters">
            <div className="chips" role="group" aria-label="Filter by person">
              <button
                type="button"
                className={who === null ? "chip on" : "chip"}
                aria-pressed={who === null}
                onClick={() => setWho(null)}
              >
                Everyone
              </button>
              {people.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  className={who === p.id ? `chip with-avatar on ${toneClass(p)}` : "chip with-avatar"}
                  aria-pressed={who === p.id}
                  onClick={() => setWho(who === p.id ? null : p.id)}
                >
                  <Avatar name={p.name} person={p} size={28} /> {p.name}
                </button>
              ))}
            </div>
            <div className="chips" role="group" aria-label="Filter by type">
              {MOMENT_TYPES.map((t) => (
                <button
                  key={t.value}
                  type="button"
                  className={type === t.value ? `type-chip on ${t.value}` : "type-chip"}
                  aria-pressed={type === t.value}
                  onClick={() => setType(type === t.value ? null : t.value)}
                >
                  <span aria-hidden="true">{t.icon}</span> {t.label}
                </button>
              ))}
            </div>
          </div>

          {shown.length === 0 ? (
            <p className="empty-note">No moments match. Try another person or type.</p>
          ) : (
            <ul className="moments wall">
              {shown.map((m) => (
                <MomentCard key={`${m.id}-${language}`} moment={m} language={language} person={m.person} />
              ))}
            </ul>
          )}
          <p className="privacy">
            🔒 When you listen to or translate a card, its text is sent to Sarvam. The audio and
            translation are not saved.
          </p>
        </>
      )}
    </section>
  );
}
