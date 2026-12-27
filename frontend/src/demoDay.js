// A pretend "today", so the sample family can show what happens on a later day.
// It is only available while the sample family is saved, and lasts for this tab.

const KEY = "yh-demo-day";
const listeners = new Set();
let state = { available: false, day: null }; // day: ISO date, or null for the real today

try {
  state = { ...state, day: sessionStorage.getItem(KEY) };
} catch {
  // The date still works until the page is reloaded.
}

function update(next) {
  if (next.available === state.available && next.day === state.day) return;
  state = next;
  try {
    if (state.day) sessionStorage.setItem(KEY, state.day);
    else sessionStorage.removeItem(KEY);
  } catch {
    // Kept in memory only.
  }
  listeners.forEach((l) => l());
}

export const demoDay = () => state.day;
export const getDemo = () => state;
export const setDemoDay = (day) => update({ ...state, day });

/** Without the sample family there is no demo, so the date goes back to the real one. */
export const setDemoAvailable = (available) => update({ available, day: available ? state.day : null });

export function subscribeDemo(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
