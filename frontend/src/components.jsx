import { demoDay } from "./demoDay.js";

export function go(path) {
  window.location.hash = path;
}

export function ErrorBox({ message, onRetry, retryLabel = "Retry" }) {
  return (
    <div className="error" role="alert">
      <span className="error-icon" aria-hidden="true">!</span>
      <div>
        <p>{message}</p>
        {onRetry && (
          <button type="button" className="btn ghost small-btn" onClick={onRetry}>
            {retryLabel}
          </button>
        )}
      </div>
    </div>
  );
}

export function Loading({ text = "Loading…" }) {
  return (
    <div className="loading" role="status">
      <span className="dot" />
      <span className="dot" />
      <span className="dot" />
      <span className="sr-only">{text}</span>
    </div>
  );
}

// Each person keeps one bright color everywhere: card, avatar and calendar.
const TONES = 6;

export function toneClass(person) {
  return `tone-${(person?.id ?? 0) % TONES}`;
}

// A flower-like badge, similar to a rangoli petal ring.
const PETALS = (() => {
  const points = [];
  for (let i = 0; i <= 120; i++) {
    const t = (i / 120) * Math.PI * 2;
    const r = 46 + 3.6 * Math.cos(t * 10);
    points.push(`${(50 + r * Math.cos(t)).toFixed(1)} ${(50 + r * Math.sin(t)).toFixed(1)}`);
  }
  return `M${points.join("L")}Z`;
})();

export function Avatar({ name, person, size = 48 }) {
  const initials = name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() ?? "")
    .join("");
  return (
    <span
      className={`avatar ${toneClass(person)}`}
      aria-hidden="true"
      style={{ width: size, height: size, fontSize: size * 0.42 }}
    >
      <svg viewBox="0 0 100 100">
        <path d={PETALS} />
      </svg>
      <span>{initials || "?"}</span>
    </span>
  );
}

export function telLink(phone) {
  return `tel:${phone.replace(/[^+\d]/g, "")}`;
}

export const DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export const MOMENT_TYPES = [
  { value: "follow_up", label: "Follow-up", icon: "📅", hint: "Ask about it later" },
  { value: "funny", label: "Funny", icon: "😄", hint: "Made you laugh" },
  { value: "sweet", label: "Sweet", icon: "💛", hint: "Felt warm" },
  { value: "sensitive", label: "Sensitive", icon: "🤍", hint: "Illness, money, a loss" },
];

export function typeMeta(value) {
  return MOMENT_TYPES.find((t) => t.value === value) ?? { label: value, icon: "•" };
}

export function toISO(day) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${day.getFullYear()}-${pad(day.getMonth() + 1)}-${pad(day.getDate())}`;
}

export function realTodayISO() {
  return toISO(new Date());
}

/** The visitor's date, or the demo date while the sample family is being tried. */
export function todayISO() {
  return demoDay() ?? realTodayISO();
}

export function parseISO(iso) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
}

export function formatDate(iso) {
  if (!iso) return "";
  return parseISO(iso).toLocaleDateString(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
}

export function daysFromToday(iso, today = todayISO()) {
  return Math.round((parseISO(iso) - parseISO(today)) / 86400000);
}

/** "Call today", "Call tomorrow", "Call in 3 days" for the next nudge date. */
export function NudgePill({ date }) {
  const days = daysFromToday(date);
  let label;
  let tone;
  if (days < 0) [label, tone] = ["Time to call", "due"];
  else if (days === 0) [label, tone] = ["Call today", "due"];
  else if (days === 1) [label, tone] = ["Call tomorrow", "soon"];
  else if (days <= 6) [label, tone] = [`Call in ${days} days`, "later"];
  else [label, tone] = [`Call ${formatDate(date)}`, "later"];
  return (
    <span className={`pill ${tone}`} title={`Next nudge: ${formatDate(date)}`}>
      {label}
    </span>
  );
}

export function daysSummary(days) {
  if (days.length === 7) return "Any day";
  if (days.length === 5 && [0, 1, 2, 3, 4].every((d) => days.includes(d))) return "Weekdays";
  if (days.length === 2 && days.includes(5) && days.includes(6)) return "Weekends";
  if (days.length === 6) {
    const off = [0, 1, 2, 3, 4, 5, 6].find((d) => !days.includes(d));
    return `Not on ${DAY_NAMES[off]}`;
  }
  return days.map((d) => DAY_NAMES[d]).join(", ");
}

export function formatTime(hhmm) {
  if (!hhmm) return "";
  const [h, m] = hhmm.split(":").map(Number);
  return new Date(2000, 0, 1, h, m).toLocaleTimeString(undefined, {
    hour: "numeric",
    minute: "2-digit",
  });
}
