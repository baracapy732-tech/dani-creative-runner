/**
 * Dani Creative Co. - Infinite Canvas 2.5D/3D Runtime (Studio v7.0, Zero-Template Engine)
 * Pure optical camera math (36mm full-frame sensor_fit='AUTO'), Z-depth staging,
 * and parented Vox "Cut the Curve" transitions.
 * Contains ZERO hardcoded colors, layouts, fonts, or art styles.
 */

export const Ease = {
  linear: (t) => t,
  inOutQuart: (t) => (t < 0.5 ? 8 * t * t * t * t : 1 - Math.pow(-2 * t + 2, 4) / 2),
  inOutQuint: (t) => (t < 0.5 ? 16 * t * t * t * t * t : 1 - Math.pow(-2 * t + 2, 5) / 2),
  smootherstep: (t) => t * t * t * (t * (t * 6 - 15) + 10),
  outExpo: (t) => (t === 1 ? 1 : 1 - Math.pow(2, -10 * t)),
  outBack: (t, s = 1.70158) => 1 + (s + 1) * Math.pow(t - 1, 3) + s * Math.pow(t - 1, 2),
  voxBell: (t) => {
    if (t <= 0) return 0;
    if (t >= 1) return 1;
    return t < 0.5 ? 32 * Math.pow(t, 6) : 1 - Math.pow(-2 * t + 2, 6) / 2;
  },
};

export function clamp(v, min = 0, max = 1) {
  return Math.max(min, Math.min(max, v));
}

export function lerp(a, b, t) {
  return a + (b - a) * t;
}

/**
 * Exact 36mm full-frame optical conversion matching camera_math.py and Blender sensor_fit='AUTO'.
 * Returns CSS perspective in px for any viewport width/height.
 */
export function lensToPerspective(lensMm = 35, width = 1080, height = 1920, sensorLongMm = 36) {
  const longPx = Math.max(width, height);
  const sensorH = sensorLongMm * (height / longPx);
  return (height * lensMm) / sensorH;
}

/**
 * Bind deterministic frame callback to both window.renderFrame and window.__renderFrame
 * so every Studio v7.0 runner and harness shares one contract.
 */
export function registerRenderFrame(fn) {
  window.renderFrame = fn;
  window.__renderFrame = fn;
}

export class InfiniteCameraRig {
  constructor(keyframes, opts = {}) {
    this.keyframes = [...keyframes].sort((a, b) => a.t - b.t);
    this.width = opts.width ?? 1080;
    this.height = opts.height ?? 1920;
    this.defaultLensMm = opts.lensMm ?? 35;
  }

  sample(t) {
    const kfs = this.keyframes;
    const base = { x: 0, y: 0, z: 0, rx: 0, ry: 0, rz: 0, lensMm: this.defaultLensMm };
    if (!kfs.length) return base;
    if (t <= kfs[0].t) return { ...base, ...kfs[0] };
    if (t >= kfs[kfs.length - 1].t) return { ...base, ...kfs[kfs.length - 1] };

    for (let i = 0; i < kfs.length - 1; i++) {
      const a = kfs[i];
      const b = kfs[i + 1];
      if (t >= a.t && t <= b.t) {
        const span = Math.max(1e-6, b.t - a.t);
        const raw = clamp((t - a.t) / span);
        const fn = typeof b.ease === "function" ? b.ease : Ease[b.ease || "inOutQuint"] || Ease.inOutQuint;
        const u = fn(raw);
        return {
          x: lerp(a.x ?? 0, b.x ?? 0, u),
          y: lerp(a.y ?? 0, b.y ?? 0, u),
          z: lerp(a.z ?? 0, b.z ?? 0, u),
          rx: lerp(a.rx ?? 0, b.rx ?? 0, u),
          ry: lerp(a.ry ?? 0, b.ry ?? 0, u),
          rz: lerp(a.rz ?? 0, b.rz ?? 0, u),
          lensMm: lerp(a.lensMm ?? this.defaultLensMm, b.lensMm ?? this.defaultLensMm, u),
        };
      }
    }
    return { ...base, ...kfs[kfs.length - 1] };
  }

  /**
   * Applies optical perspective to stageEl (if provided) and true 3D camera transform to worldEl
   * without pre-rotation scale() warping Z-depth.
   */
  applyToWorld(worldEl, t, stageEl = null) {
    const c = this.sample(t);
    const persp = lensToPerspective(c.lensMm, this.width, this.height);
    if (stageEl) {
      stageEl.style.perspective = `${persp.toFixed(1)}px`;
    }
    worldEl.style.transform =
      `translateZ(${persp.toFixed(1)}px) ` +
      `rotateX(${(-c.rx).toFixed(4)}deg) rotateY(${(-c.ry).toFixed(4)}deg) rotateZ(${(-c.rz).toFixed(4)}deg) ` +
      `translate3d(${(-c.x).toFixed(2)}px, ${(-c.y).toFixed(2)}px, ${(-c.z - persp).toFixed(2)}px)`;
    return { ...c, perspectivePx: persp };
  }
}

export function applyVoxCutTheCurve({
  parentEl,
  elA,
  elB,
  t,
  tStart,
  tPeak,
  tEnd,
  from = { x: 0, y: 0, z: 0, rz: 0, scale: 1 },
  to = { x: 0, y: 0, z: 0, rz: 0, scale: 1 },
}) {
  const span = Math.max(1e-6, tEnd - tStart);
  const raw = clamp((t - tStart) / span);
  const u = Ease.voxBell(raw);

  const x = lerp(from.x ?? 0, to.x ?? 0, u);
  const y = lerp(from.y ?? 0, to.y ?? 0, u);
  const z = lerp(from.z ?? 0, to.z ?? 0, u);
  const rz = lerp(from.rz ?? 0, to.rz ?? 0, u);
  const s = lerp(from.scale ?? 1, to.scale ?? 1, u);

  parentEl.style.transform = `translate3d(${x.toFixed(2)}px, ${y.toFixed(2)}px, ${z.toFixed(2)}px) rotateZ(${rz.toFixed(3)}deg) scale(${s.toFixed(5)})`;

  const mid = (tStart + tEnd) / 2;
  const cutTime = typeof tPeak === "number" ? tPeak : mid;
  const showB = t >= cutTime;
  elA.style.visibility = showB ? "hidden" : "visible";
  elB.style.visibility = showB ? "visible" : "hidden";
}
