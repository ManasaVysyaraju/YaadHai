// Calls our own backend only. The session cookie is sent automatically.

export class ApiError extends Error {}

async function request(path, options = {}) {
  let res;
  try {
    res = await fetch(path, {
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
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
};

function fieldLabel(err) {
  const field = err.loc?.[err.loc.length - 1];
  return LABELS[field] || field || "a field";
}

export const api = {
  listPeople: () => request("/api/people"),
  getPerson: (id) => request(`/api/people/${id}`),
  addPerson: (data) => request("/api/people", { method: "POST", body: JSON.stringify(data) }),
  addMoment: (personId, data) =>
    request(`/api/people/${personId}/moments`, { method: "POST", body: JSON.stringify(data) }),
};
