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

// Warm palette; each person keeps the same color based on their name.
const AVATAR_COLORS = [
  ["#f6d7c3", "#8a3b16"],
  ["#d9ead3", "#2f5d27"],
  ["#dbe4f7", "#27457f"],
  ["#f7dde6", "#8a2350"],
  ["#efe2c6", "#6e5112"],
  ["#e3dcf3", "#4d3a85"],
];

export function Avatar({ name, size = 48 }) {
  const initials = name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() ?? "")
    .join("");
  let hash = 0;
  for (const ch of name) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
  const [bg, fg] = AVATAR_COLORS[hash % AVATAR_COLORS.length];
  return (
    <span
      className="avatar"
      aria-hidden="true"
      style={{ background: bg, color: fg, width: size, height: size, fontSize: size * 0.4 }}
    >
      {initials || "?"}
    </span>
  );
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

function parseISO(iso) {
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

/** "Today", "Tomorrow", "In 3 days", "Overdue" for the next nudge date. */
export function NudgePill({ date }) {
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const days = Math.round((parseISO(date) - today) / 86400000);
  let label;
  let tone;
  if (days < 0) [label, tone] = ["Overdue", "due"];
  else if (days === 0) [label, tone] = ["Today", "due"];
  else if (days === 1) [label, tone] = ["Tomorrow", "soon"];
  else if (days <= 6) [label, tone] = [`In ${days} days`, "later"];
  else [label, tone] = [formatDate(date), "later"];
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
