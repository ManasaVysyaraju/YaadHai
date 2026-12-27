const SPEECH_MS = 200; // shorter sounds are taps and clicks, not words
const PAUSE_MS = 2000; // long enough to think mid-sentence
const NOTHING_MS = 8000;
const MIN_LEVEL = 0.01;
const MAX_FLOOR = 0.02; // so talking straight away is not mistaken for room noise

/**
 * Decides when someone has finished speaking. Call it with each loudness reading (0 to 1)
 * and the time in ms. Returns "listening", "done" (spoke, then paused) or "nothing"
 * (no speech at all).
 */
export function createPauseDetector(startedAt) {
  let floor = MAX_FLOOR; // the room's background noise: drops at once, rises slowly
  let last = startedAt;
  let spoken = 0;
  let lastLoud = startedAt;

  return (level, now) => {
    floor = Math.min(MAX_FLOOR, Math.max(0.002, Math.min(level, floor * 1.02)));
    if (level > Math.max(MIN_LEVEL, floor * 2.5)) {
      spoken += now - last;
      lastLoud = now;
    }
    last = now;
    if (spoken >= SPEECH_MS) return now - lastLoud >= PAUSE_MS ? "done" : "listening";
    return now - startedAt >= NOTHING_MS ? "nothing" : "listening";
  };
}

/** Loudness of what the microphone hears right now, from 0 to 1. */
export function readLevel(analyser, samples) {
  analyser.getFloatTimeDomainData(samples);
  let sum = 0;
  for (const s of samples) sum += s * s;
  return Math.sqrt(sum / samples.length);
}
