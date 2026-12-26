import { useEffect, useRef, useState } from "react";

// The coiled cord: a flattened helix, drawn once.
const CORD = (() => {
  const points = [];
  for (let t = 0; t <= Math.PI * 2 * 15; t += 0.25) {
    const x = 100 + 10 * Math.sin(t);
    const y = -70 + 2.5 * t + 6 * Math.cos(t);
    points.push(`${x.toFixed(1)} ${y.toFixed(1)}`);
  }
  return `M${points.join("L")}`;
})();

const MAX_SWING = 48;
const RING_MS = 1000;

/**
 * An orange landline handset hanging by its cord from the top of the screen. It sways by itself,
 * can be pushed around, and rings when tapped.
 */
export default function HangingPhone({ onRing, label }) {
  const swingRef = useRef(null);
  const motion = useRef({ angle: 24, speed: 0, held: false, grab: 0, moved: false });
  const [ringing, setRinging] = useState(false);
  const timer = useRef(null);

  useEffect(() => () => clearTimeout(timer.current), []);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return undefined;
    let frame;
    let last = performance.now();
    const step = (now) => {
      const dt = Math.min(0.033, (now - last) / 1000);
      last = now;
      const m = motion.current;
      if (!m.held) {
        // A damped pendulum.
        m.speed += (-8 * m.angle - 0.7 * m.speed) * dt;
        m.angle += m.speed * dt;
      }
      const sway = m.held ? 0 : 1.8 * Math.sin(now / 900);
      if (swingRef.current) swingRef.current.style.transform = `rotate(${m.angle + sway}deg)`;
      frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, []);

  const pointerAngle = (e) => {
    const box = e.currentTarget.parentElement.getBoundingClientRect();
    const dx = e.clientX - (box.left + box.width / 2);
    const dy = Math.max(60, e.clientY - box.top);
    return (-Math.atan2(dx, dy) * 180) / Math.PI;
  };

  const grab = (e) => {
    const m = motion.current;
    e.currentTarget.setPointerCapture(e.pointerId);
    Object.assign(m, { held: true, moved: false, speed: 0, startX: e.clientX, grab: m.angle - pointerAngle(e) });
  };
  const drag = (e) => {
    const m = motion.current;
    if (!m.held) return;
    if (Math.abs(e.clientX - m.startX) > 6) m.moved = true;
    m.angle = Math.max(-MAX_SWING, Math.min(MAX_SWING, pointerAngle(e) + m.grab));
  };
  const release = () => {
    motion.current.held = false;
  };

  const ring = () => {
    // Letting go after a swing is not a tap.
    if (motion.current.moved) {
      motion.current.moved = false;
      return;
    }
    motion.current.speed += 45;
    setRinging(true);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setRinging(false), RING_MS);
    onRing?.();
  };

  return (
    <div className="hang">
      <button
        type="button"
        ref={swingRef}
        className={ringing ? "hang-phone ringing" : "hang-phone"}
        aria-label={label}
        onPointerDown={grab}
        onPointerMove={drag}
        onPointerUp={release}
        onPointerCancel={release}
        onClick={ring}
      >
        <svg viewBox="20 0 160 340" aria-hidden="true">
          <path d={CORD} fill="none" stroke="#131313" strokeWidth="9" strokeLinejoin="round" />
          <path d={CORD} fill="none" stroke="#ffb053" strokeWidth="4" strokeLinejoin="round" />

          <g className="ring-lines" fill="none" stroke="#ffb053" strokeWidth="5" strokeLinecap="round">
            <path d="M42 292q-9 13 0 26M29 284q-15 21 0 42M160 292q9 13 0 26M173 284q15 21 0 42" />
          </g>

          {/* Hanging by the mouthpiece end, so the earpiece is at the bottom. */}
          <g className="handset">
            <rect x="90" y="142" width="20" height="14" rx="4" fill="#dfe1ee" stroke="#131313" strokeWidth="4" />
            <rect x="53" y="156" width="18" height="42" rx="6" fill="#3f45c8" stroke="#131313" strokeWidth="5" />
            <rect x="53" y="284" width="18" height="42" rx="6" fill="#3f45c8" stroke="#131313" strokeWidth="5" />
            <path
              d="M76 150H114Q146 150 146 184V298Q146 332 114 332H76Q62 332 62 318V292Q62 278 76 278H90Q104 278 104 264V218Q104 204 90 204H76Q62 204 62 190V164Q62 150 76 150Z"
              fill="#e96c2f"
              stroke="#131313"
              strokeWidth="5"
            />
            <path d="M118 161Q136 164 136 188V294Q136 317 118 321" fill="none" stroke="#ffc59f" strokeWidth="6" strokeLinecap="round" />
          </g>
        </svg>
      </button>
    </div>
  );
}
