/** What to say on the call. Before an event it is too early to ask how it went, so show the moment. */
export function askLine(moment, today) {
  const early = moment.type === "follow_up" && moment.event_date && moment.event_date >= today;
  return moment.ask && !early ? moment.ask : moment.text;
}

/**
 * Reasons the hanging phone can give, one per tap. The nudge rules pick the first. The rest are
 * saved moments, newest first, taking turns between people so nobody's memories get buried.
 * Sensitive moments and follow-ups already asked about are left out.
 */
export function reasonsToCall(moments, nudge, today) {
  const reasons = [];
  if (nudge) {
    reasons.push({
      title: "Today's reason to call",
      person: nudge.person,
      momentId: nudge.moment?.id,
      text: nudge.moment ? askLine(nudge.moment, today) : nudge.question,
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
        text: askLine(m, today),
        date: m.event_date,
      });
    }
  }
  return reasons;
}
