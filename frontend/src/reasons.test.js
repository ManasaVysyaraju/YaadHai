import assert from "node:assert/strict";
import { test } from "node:test";
import { askLine, reasonsToCall } from "./reasons.js";

const papa = { id: 1, name: "Papa" };
const nani = { id: 2, name: "Nani" };
const moment = (id, person, type = "funny", extra = {}) => ({ id, person, type, text: `m${id}`, ...extra });
const texts = (reasons) => reasons.map((r) => r.text);

test("today's reason comes first and older moments take turns between people", () => {
  const moments = [moment(5, papa), moment(4, papa), moment(3, papa), moment(2, nani, "sweet")];
  const nudge = { person: papa, moment: moments[0] };
  assert.deepEqual(texts(reasonsToCall(moments, nudge)), ["m5", "m4", "m2", "m3"]);
});

test("sensitive moments and finished follow-ups never come up", () => {
  const moments = [
    moment(3, papa, "sensitive"),
    moment(2, papa, "follow_up", { last_used: "2026-12-20" }),
    moment(1, papa, "follow_up"),
  ];
  assert.deepEqual(texts(reasonsToCall(moments, null)), ["m1"]);
});

test("a nudge without a moment uses its question", () => {
  const nudge = { person: nani, moment: null, question: "What did you cook today?" };
  assert.deepEqual(texts(reasonsToCall([], nudge)), ["What did you cook today?"]);
});

test("the ask line is used, but not before the event has happened", () => {
  const ask = "Ask Nani how the check-up went.";
  const checkUp = moment(1, nani, "follow_up", { event_date: "2026-12-29", ask });
  assert.equal(askLine(checkUp, "2026-12-27"), "m1");
  assert.equal(askLine(checkUp, "2026-12-29"), "m1");
  assert.equal(askLine(checkUp, "2026-12-30"), ask);
  assert.equal(askLine(moment(3, papa, "funny", { event_date: "2026-12-30", ask }), "2026-12-30"), ask);
  assert.equal(askLine(moment(2, papa, "funny", { ask: null }), "2026-12-30"), "m2");
});
