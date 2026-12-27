import assert from "node:assert/strict";
import { test } from "node:test";
import { demoDay, getDemo, setDemoAvailable, setDemoDay, subscribeDemo } from "./demoDay.js";

test("the date moves and tells the screens once per change", () => {
  let calls = 0;
  const stop = subscribeDemo(() => calls++);
  setDemoAvailable(true);
  setDemoDay("2026-12-30");
  setDemoDay("2026-12-30");
  assert.equal(demoDay(), "2026-12-30");
  assert.equal(calls, 2);
  stop();
});

test("removing the sample family brings back the real date", () => {
  setDemoAvailable(true);
  setDemoDay("2026-12-30");
  setDemoAvailable(false);
  assert.deepEqual(getDemo(), { available: false, day: null });
});
