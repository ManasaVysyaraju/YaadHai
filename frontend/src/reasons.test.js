import assert from "node:assert/strict";
import { test } from "node:test";
import { reasonsToCall } from "./reasons.js";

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
