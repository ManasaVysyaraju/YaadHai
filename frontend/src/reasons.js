/**
 * Reasons the hanging phone can give, one per tap. The nudge rules pick the first. The rest are
 * saved moments, newest first, taking turns between people so nobody's memories get buried.
 * Sensitive moments and follow-ups already asked about are left out.
 */
export function reasonsToCall(moments, nudge) {
  const reasons = [];
  if (nudge) {
    reasons.push({
      title: "Today's reason to call",
      person: nudge.person,
      momentId: nudge.moment?.id,
      text: nudge.moment?.text ?? nudge.question,
      date: nudge.moment?.event_date,
    });
  }
  const byPerson = new Map();
  for (const m of moments) {
    if (m.type === "sensitive" || m.id === nudge?.moment?.id || (m.type === "follow_up" && m.last_used)) continue;
    if (!byPerson.has(m.person.id)) byPerson.set(m.person.id, []);
    byPerson.get(m.person.id).push(m);
  }
  const queues = [...byPerson.values()];
  for (let turn = 0; queues.some((q) => turn < q.length); turn++) {
    for (const m of queues.map((q) => q[turn]).filter(Boolean)) {
      reasons.push({
        title: "A little something from",
        person: m.person,
        momentId: m.id,
        text: m.text,
        date: m.event_date,
      });
    }
  }
  return reasons;
}
