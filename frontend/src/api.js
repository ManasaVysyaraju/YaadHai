// Calls our own backend only. The session cookie is sent automatically.

import { realTodayISO, todayISO } from "./components.jsx";
import { setDemoAvailable } from "./demoDay.js";

export class ApiError extends Error {}

async function request(path, options = {}) {
  let res;
  try {
    const isForm = options.body instanceof FormData;
    res = await fetch(path, {
      credentials: "same-origin",
      headers: isForm ? {} : { "Content-Type": "application/json" },
      ...options,
    });
  } catch {
    throw new ApiError("Could not reach the server. Check your connection and try again.");
  }
  if (!res.ok) {
    throw new ApiError(await errorMessage(res));
  }
  return res.status === 204 ? null : res.json();
}

async function errorMessage(res) {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail) && body.detail.length) {
      return "Please check: " + body.detail.map(fieldLabel).join(", ") + ".";
    }
  } catch {
    // fall through
  }
  return `Something went wrong (error ${res.status}). Please try again.`;
}

const LABELS = {
  name: "name",
  relation: "relation",
  phone: "phone number",
  call_gap_days: "how often to call",
  allowed_days: "good days",
  preferred_time: "preferred time",
  last_call_date: "last call date",
  text: "the moment",
  type: "moment type",
  event_date: "event date",
  person_id: "who it is about",
  cards: "the cards",
  summary: "the summary",
  instruction: "what to look for",
  messages: "your message",
};

function fieldLabel(err) {
  const field = err.loc?.[err.loc.length - 1];
  return LABELS[field] || field || "a field";
}

/** The day to save for a call. Only the sample family may use the demo date. */
export function savedDate(person) {
  return person.sample ? todayISO() : realTodayISO();
}

export const api = {
  // "Today" is the visitor's own date, which can differ from the server's.
  listPeople: async () => {
    const people = await request(`/api/people?today=${todayISO()}`);
    setDemoAvailable(people.some((p) => p.sample));
    return people;
  },
  getPerson: (id) => request(`/api/people/${id}?today=${todayISO()}`),
  todaysNudge: () => request(`/api/nudge/preview?date=${todayISO()}`),

  // What to talk about on a call. Returns { person, follow_up, happy_memory, question }.
  callCard: (id) => request(`/api/people/${id}/card?today=${todayISO()}`),
  speakCard: (id) =>
    request(`/api/people/${id}/card/speech`, { method: "POST", body: JSON.stringify({ date: todayISO() }) }),
  notToday: (person) =>
    request(`/api/people/${person.id}/not-today`, { method: "POST", body: JSON.stringify({ date: savedDate(person) }) }),
  // "Did you talk?" Yes. date is the day the Call button was tapped.
  called: (id, date, momentIds) =>
    request(`/api/people/${id}/called`, { method: "POST", body: JSON.stringify({ date, moment_ids: momentIds }) }),

  deleteMoment: (id) => request(`/api/moments/${id}`, { method: "DELETE" }),
  // Also removes their moments and calls.
  deletePerson: (id) => request(`/api/people/${id}`, { method: "DELETE" }),
  deleteEverything: async () => {
    await request("/api/everything", { method: "DELETE" });
    setDemoAvailable(false);
  },

  listMoments: () => request("/api/moments"),
  calendar: () => request(`/api/calendar?today=${todayISO()}`),
  addPerson: (data) => request("/api/people", { method: "POST", body: JSON.stringify(data) }),
  addMoment: (personId, data) =>
    request(`/api/people/${personId}/moments`, { method: "POST", body: JSON.stringify(data) }),

  // Voice note: up to 30 seconds. Returns { transcript, cards }. Nothing is saved.
  voiceNote: (blob, personId) => {
    const form = new FormData();
    const ext = blob.type.includes("mp4") ? "m4a" : blob.type.includes("ogg") ? "ogg" : "webm";
    form.append("audio", blob, `note.${ext}`);
    if (personId) form.append("person_id", String(personId));
    return request("/api/notes/voice", { method: "POST", body: form });
  },

  // Call recording the user made themselves. Returns { job_id }.
  uploadCall: (file, personId, consent) => {
    const form = new FormData();
    form.append("audio", file, file.name);
    form.append("consent", consent ? "true" : "false");
    if (personId) form.append("person_id", String(personId));
    return request("/api/notes/call", { method: "POST", body: form });
  },
  // A photo or document, with what to look for (may be empty). Returns { job_id }.
  uploadDocument: (file, personId, instruction) => {
    const form = new FormData();
    form.append("file", file, file.name);
    form.append("instruction", instruction);
    form.append("today", todayISO());
    if (personId) form.append("person_id", String(personId));
    return request("/api/notes/document", { method: "POST", body: form });
  },
  // The invented call. Returns { lines, people }; people is empty until it is read.
  sampleCall: () => request("/api/sample"),
  // Adds the sample family and reads the call. Returns { job_id, people }.
  readSampleCall: async () => {
    const started = await request("/api/sample/call", { method: "POST", body: JSON.stringify({ date: todayISO() }) });
    setDemoAvailable(true);
    return started;
  },
  removeSample: async () => {
    await request("/api/sample", { method: "DELETE" });
    setDemoAvailable(false);
  },
  callStatus: (jobId) => request(`/api/notes/call/${jobId}`),

  // A saved card in another language. Returns { text }.
  translateMoment: (id, language) =>
    request(`/api/moments/${id}/translate`, { method: "POST", body: JSON.stringify({ language }) }),

  // A saved card read aloud. Returns { text, audio } where audio is base64 MP3.
  speakMoment: (id, language) =>
    request(`/api/moments/${id}/speech`, { method: "POST", body: JSON.stringify({ language }) }),

  // Ask about saved moments. Returns { reply, moments, people, cards }; cards are unsaved drafts.
  chat: (messages) =>
    request("/api/chat", { method: "POST", body: JSON.stringify({ messages, today: todayISO() }) }),

  // A spoken message as clean text. Returns { text }.
  dictate: (blob) => {
    const form = new FormData();
    form.append("audio", blob, "question");
    return request("/api/chat/dictate", { method: "POST", body: form });
  },
  speakReply: (text) => request("/api/chat/speech", { method: "POST", body: JSON.stringify({ text }) }),

  // One or two lines about the cards being kept. Returns { summary }. Nothing is saved.
  summarizeCards: (cards) =>
    request("/api/notes/summary", { method: "POST", body: JSON.stringify({ cards }) }),

  // Save only the cards the user kept. record: { source, recorded_at?, summary? }.
  approveCards: (cards, record) =>
    request("/api/moments/approve", { method: "POST", body: JSON.stringify({ cards, ...record }) }),
};
