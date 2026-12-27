import assert from "node:assert/strict";
import test from "node:test";
import { createPauseDetector } from "./pause.js";

/** Plays [level, ms] parts at 100 ms a reading. Returns the first verdict and when it came. */
function play(parts) {
  const detect = createPauseDetector(0);
  let now = 0;
  for (const [level, ms] of parts) {
    for (const end = now + ms; now < end; ) {
      now += 100;
      const verdict = detect(level, now);
      if (verdict !== "listening") return { verdict, now };
    }
  }
  return { verdict: "listening", now };
}

test("finishes two seconds after the last word", () => {
  assert.deepEqual(play([[0.003, 500], [0.1, 1500], [0.003, 5000]]), { verdict: "done", now: 4000 });
});

test("a short pause mid-sentence does not cut the speaker off", () => {
  const { now } = play([[0.1, 1000], [0.003, 1500], [0.1, 1000], [0.003, 5000]]);
  assert.equal(now, 5500);
});

test("works when the first word comes straight away", () => {
  assert.equal(play([[0.1, 400], [0.003, 3000]]).verdict, "done");
});

test("still hears the pause over a steady fan", () => {
  assert.equal(play([[0.02, 500], [0.12, 1500], [0.02, 3000]]).verdict, "done");
});

test("silence, or only a click, counts as nothing said", () => {
  assert.deepEqual(play([[0, 9000]]), { verdict: "nothing", now: 8000 });
  assert.equal(play([[0.003, 300], [0.2, 100], [0.003, 9000]]).verdict, "nothing");
});
