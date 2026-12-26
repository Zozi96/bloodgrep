/**
 * Canvas picture behind the hero: a field of grass with one stroke per file.
 *
 * Kept free of React. It owns one requestAnimationFrame loop that stops as soon
 * as every stroke is at rest and nothing is walking, and while off screen.
 *
 * Stroking 2,502 lines is the expensive part on a phone, so the grass is painted
 * on a sheet of its own and only while it moves. Prints and labels go over a
 * copy of that sheet. Motion follows the clock, not the frame count: a slow
 * phone sees fewer frames, not a longer animation.
 */

const FILE_COUNT = 2502;
const STEP_PX = 30;
const WALK_MS = 1050;
const FADE_MS = 1500;
/** A print the visitor pressed on purpose stays longer. */
const PRESSED_MS = 9000;
/** The ring that a press sends through the grass. */
const RING_MS = 1100;
const RING_REACH = 330;
const RING_BAND = 52;
/** Frames closer together than this are skipped (120 Hz screens). */
const MIN_FRAME_MS = 12;

/** The share of the way to go in `dt` ms, given the share per 60 Hz frame. */
const ease = (perFrame: number, dt: number) =>
  1 - (1 - perFrame) ** (dt / (1000 / 60));

type Point = {x: number; y: number};

type Print = Point & {
  angle: number;
  /** Timestamp the paw lands. */
  born: number;
  /** Ms it stays before it is gone. Trail prints stay for good. */
  life: number;
  /** How dark it is while it stays. */
  weight: number;
};

type Inks = {dim: string; mid: string; ink: string; red: string; ground: string};

export type TrackField = {
  /** Every stroke falls out of order: a tree nobody has indexed. */
  scatter: () => void;
  /** A wave combs the strokes into order. */
  comb: () => void;
  /** Paw prints walk to each match in turn. */
  track: (onHit: (index: number) => void) => void;
  /** Ms after `track` that each paw lands, and that each match is reached. */
  pace: () => {steps: number[]; hits: number[]};
  /** Jump to the finished picture, without motion. */
  settle: () => void;
  repaint: () => void;
  destroy: () => void;
};

const HITS: readonly {u: number; v: number; name: string}[] = [
  {u: 0.42, v: 0.3, name: 'api.py'},
  {u: 0.76, v: 0.56, name: 'refunds.py'},
];

/** Deterministic 0–1 noise so the field is the same on every visit. */
function hash(n: number): number {
  const s = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return s - Math.floor(s);
}

/** The brand paw (0–100 grid), centred on the origin and one unit wide. */
function buildPaw(): Path2D {
  const paw = new Path2D();
  const toe = (cx: number, cy: number, rx: number, ry: number, deg: number) => {
    const part = new Path2D();
    part.ellipse(cx, cy, rx, ry, (deg * Math.PI) / 180, 0, Math.PI * 2);
    paw.addPath(part);
  };
  toe(17.5, 43, 8.2, 12.2, -26);
  toe(38, 25.5, 8.6, 13.2, -10);
  toe(62, 25.5, 8.6, 13.2, 10);
  toe(82.5, 43, 8.2, 12.2, 26);
  paw.addPath(
    new Path2D(
      'M50 45C62 45 71 57 75 71C78 81.5 71 89 61 87C56 86 54 83 50 83C46 83 44 86 39 87C29 89 22 81.5 25 71C29 57 38 45 50 45Z',
    ),
  );
  const unit = new Path2D();
  unit.addPath(paw, new DOMMatrix().scale(0.0125).translate(-50, -52));
  return unit;
}

export function createTrackField(
  canvas: HTMLCanvasElement,
  /** The visitor pressed the field, at `clientX`. */
  onPress: (clientX: number) => void,
): TrackField {
  const ctx = canvas.getContext('2d');
  const sheet = document.createElement('canvas');
  const grass = sheet.getContext('2d');
  const paw = buildPaw();

  const x = new Float32Array(FILE_COUNT);
  const y = new Float32Array(FILE_COUNT);
  const len = new Float32Array(FILE_COUNT);
  const angle = new Float32Array(FILE_COUNT);
  const order = new Float32Array(FILE_COUNT);
  const mess = new Float32Array(FILE_COUNT);

  let width = 0;
  let height = 0;
  let pawSize = 24;
  let inks: Inks = {dim: '#555', mid: '#888', ink: '#fff', red: '#d22', ground: '#000'};

  let combedAt = 0;
  let combed = false;
  let prints: Print[] = [];
  let strides: Print[] = [];
  let hits: Point[] = [];
  let hitAt: number[] = [Infinity, Infinity];
  let settled = false;
  let timers: number[] = [];

  const pointer = {x: -999, y: -999, on: false};
  let lastPrint: Point | null = null;
  let left = true;
  let rings: (Point & {born: number})[] = [];

  let frame = 0;
  let visible = true;
  let laidOut = false;
  let grassMoves = true;
  let lastFrame = 0;

  const readInks = () => {
    const css = getComputedStyle(canvas);
    const get = (name: string) => css.getPropertyValue(name).trim();
    inks = {
      dim: get('--sp-field-dim'),
      mid: get('--sp-field'),
      ink: get('--sp-ink-1'),
      red: get('--sp-red'),
      ground: get('--sp-ground'),
    };
  };

  /** Smooth lie of the grass, so order looks grown rather than ruled. */
  const lie = (i: number) =>
    -Math.PI / 2 +
    0.42 * Math.sin(x[i]! * 0.0085 + 0.6) +
    0.3 * Math.cos(y[i]! * 0.012 + x[i]! * 0.004);

  const layout = () => {
    const box = canvas.getBoundingClientRect();
    if (box.width < 2 || box.height < 2) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    width = box.width;
    height = box.height;
    canvas.width = sheet.width = Math.round(width * dpr);
    canvas.height = sheet.height = Math.round(height * dpr);
    ctx?.setTransform(dpr, 0, 0, dpr, 0, 0);
    grass?.setTransform(dpr, 0, 0, dpr, 0, 0);
    grassMoves = true;

    const cols = Math.max(1, Math.round(Math.sqrt((FILE_COUNT * width) / height)));
    const rows = Math.ceil(FILE_COUNT / cols);
    const px = width / cols;
    const py = height / rows;
    for (let i = 0; i < FILE_COUNT; i += 1) {
      const c = i % cols;
      const r = Math.floor(i / cols);
      x[i] = (c + 0.5 + (hash(i) - 0.5) * 0.75) * px;
      y[i] = (r + 0.62 + (hash(i + 9000) - 0.5) * 0.7) * py;
      len[i] = Math.min(px, py) * (0.62 + hash(i + 4000) * 0.75);
      mess[i] = hash(i + 7000) * Math.PI * 2;
    }
    pawSize = Math.max(17, Math.min(27, width / 26));
    hits = HITS.map((h) => ({x: h.u * width, y: h.v * height}));
    strides = walk();
  };

  /** Prints along a curve from the near edge, past each hit in turn. */
  const walk = (): Print[] => {
    const [a, b] = hits as [Point, Point];
    const start = {x: -10, y: height * 0.93};
    const bend: [Point, Point, Point][] = [
      [start, {x: width * 0.22, y: height * 0.84}, a],
      [a, {x: width * 0.68, y: height * 0.31}, b],
    ];
    const out: Print[] = [];
    let side = 1;
    bend.forEach(([p0, p1, p2], leg) => {
      const at = (t: number): Point => ({
        x: (1 - t) ** 2 * p0.x + 2 * t * (1 - t) * p1.x + t * t * p2.x,
        y: (1 - t) ** 2 * p0.y + 2 * t * (1 - t) * p1.y + t * t * p2.y,
      });
      let walked = 0;
      let prev = p0;
      const legPrints: Print[] = [];
      for (let k = 1; k <= 240; k += 1) {
        const p = at(k / 240);
        walked += Math.hypot(p.x - prev.x, p.y - prev.y);
        if (walked >= STEP_PX) {
          walked = 0;
          const dir = Math.atan2(p.y - prev.y, p.x - prev.x);
          const off = pawSize * 0.36 * side;
          side = -side;
          legPrints.push({
            x: p.x - Math.sin(dir) * off,
            y: p.y + Math.cos(dir) * off,
            angle: dir + Math.PI / 2,
            born: 0,
            life: Infinity,
            weight: 1,
          });
        }
        prev = p;
      }
      // Leave the matched stroke itself uncovered.
      const clear = legPrints.filter(
        (p) => Math.hypot(p.x - p2.x, p.y - p2.y) > pawSize * 1.1,
      );
      clear.forEach((p, i) => {
        p.born = leg * (WALK_MS + 260) + ((i + 1) / clear.length) * WALK_MS;
      });
      out.push(...clear);
    });
    return out;
  };

  /** Moves and paints every stroke. False once they are all at rest. */
  const drawGrass = (now: number, dt: number): boolean => {
    if (!grass) return false;
    let busy = false;
    const comb = ease(0.13, dt);
    const swing = ease(0.2, dt);
    grass.clearRect(0, 0, width, height);
    grass.lineWidth = Math.max(1.1, Math.min(1.7, width / 460));

    rings = rings.filter((r) => now - r.born < RING_MS);
    if (rings.length > 0) busy = true;

    const dim = new Path2D();
    const mid = new Path2D();
    const lit = new Path2D();

    for (let i = 0; i < FILE_COUNT; i += 1) {
      const xi = x[i]!;
      const yi = y[i]!;

      let want = 0;
      if (combed) {
        const delay = (xi / width) * 620 + (yi / height) * 160;
        want = now - combedAt > delay ? 1 : 0;
        if (!want) busy = true;
      }
      const o = order[i]!;
      const nextO = Math.abs(want - o) < 0.004 ? want : o + (want - o) * comb;
      if (nextO !== want) busy = true;
      order[i] = nextO;

      let target = mess[i]! + (lie(i) + Math.PI * 2 - mess[i]!) * nextO;
      let near = 0;
      if (pointer.on) {
        const dx = xi - pointer.x;
        const dy = yi - pointer.y;
        const d = Math.hypot(dx, dy);
        if (d < 84) {
          near = 1 - d / 84;
          // Shortest turn towards "away from the pointer".
          let turn = Math.atan2(dy, dx) - target;
          turn -= Math.PI * 2 * Math.round(turn / (Math.PI * 2));
          target += turn * near;
        }
      }
      for (const ring of rings) {
        const t = (now - ring.born) / RING_MS;
        const dx = xi - ring.x;
        const dy = yi - ring.y;
        const off = Math.abs(Math.hypot(dx, dy) - RING_REACH * (1 - (1 - t) ** 2));
        if (off > RING_BAND) continue;
        const push = (1 - off / RING_BAND) * (1 - t);
        let turn = Math.atan2(dy, dx) - target;
        turn -= Math.PI * 2 * Math.round(turn / (Math.PI * 2));
        target += turn * push;
        near = Math.max(near, push * 0.9);
      }
      const delta = target - angle[i]!;
      if (Math.abs(delta) > 0.003) {
        angle[i] = angle[i]! + delta * swing;
        busy = true;
      } else {
        angle[i] = target;
      }

      const l = len[i]! * (0.72 + nextO * 0.4);
      const dx = Math.cos(angle[i]!) * l * 0.5;
      const dy = Math.sin(angle[i]!) * l * 0.5;
      const path = near > 0.35 || (nextO > 0.05 && nextO < 0.85) ? lit : nextO >= 0.85 ? mid : dim;
      path.moveTo(xi - dx, yi - dy);
      path.lineTo(xi + dx, yi + dy);
    }
    grass.strokeStyle = inks.dim;
    grass.stroke(dim);
    grass.strokeStyle = inks.mid;
    grass.stroke(mid);
    grass.strokeStyle = inks.ink;
    grass.stroke(lit);
    return busy;
  };

  const draw = (now: number, dt: number): boolean => {
    if (!ctx) return false;
    if (grassMoves) grassMoves = drawGrass(now, dt);
    let busy = grassMoves;
    ctx.clearRect(0, 0, width, height);
    ctx.drawImage(sheet, 0, 0, width, height);

    prints = prints.filter((p) => now - p.born < p.life);
    for (const p of prints) {
      const age = now - p.born;
      if (age < 0) {
        busy = true;
        continue;
      }
      const land = Math.min(1, age / 170);
      if (land < 1 || p.life < Infinity) busy = true;
      const size = pawSize * (1.7 - 0.7 * (1 - (1 - land) ** 3));
      ctx.save();
      ctx.translate(p.x, p.y);
      ctx.rotate(p.angle);
      ctx.scale(size, size);
      const left = p.weight * land * (1 - (age / p.life) ** 3);
      // A worn patch of bare ground keeps each print legible over the grass.
      ctx.globalAlpha = p.weight < 1 ? 0 : left * 0.85;
      ctx.fillStyle = inks.ground;
      ctx.beginPath();
      ctx.arc(0, 0, 0.62, 0, Math.PI * 2);
      ctx.fill();
      ctx.globalAlpha = left;
      ctx.fillStyle = inks.red;
      ctx.fill(paw);
      ctx.restore();
    }

    hits.forEach((h, i) => {
      const age = now - hitAt[i]!;
      if (!(age >= 0)) {
        if (Number.isFinite(hitAt[i]!)) busy = true;
        return;
      }
      const grow = Math.min(1, age / 420);
      if (age < 900) busy = true;
      drawHit(h, HITS[i]!.name, 1 - (1 - grow) ** 3, age);
    });
    return busy;
  };

  /** The found file: one tall crimson stroke, a ring, and its name. */
  const drawHit = (h: Point, name: string, grow: number, age: number) => {
    if (!ctx) return;
    const small = width < 480;
    const font = small ? 15 : 19;
    ctx.save();
    if (age < 900) {
      const ring = age / 900;
      ctx.globalAlpha = 1 - ring;
      ctx.strokeStyle = inks.red;
      ctx.lineWidth = 3 * (1 - ring) + 0.5;
      ctx.beginPath();
      ctx.arc(h.x, h.y, 10 + 74 * (1 - (1 - ring) ** 3), 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.globalAlpha = grow;
    ctx.font = `600 ${font}px "IBM Plex Mono", ui-monospace, monospace`;
    const pad = font * 0.55;
    const w = ctx.measureText(name).width + pad * 2;
    const hgt = font * 1.75;
    const left0 = Math.min(h.x - 2, width - w - 8);
    const top = h.y - hgt - 20 * grow;
    ctx.strokeStyle = inks.red;
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(h.x, h.y + 10 * grow);
    ctx.lineTo(h.x, top + hgt);
    ctx.stroke();
    ctx.fillStyle = inks.ink;
    ctx.beginPath();
    ctx.rect(left0, top, w, hgt);
    ctx.fill();
    ctx.fillStyle = inks.ground;
    ctx.textBaseline = 'middle';
    ctx.fillText(name, left0 + pad, top + hgt / 2 + 1);
    ctx.restore();
  };

  const tick = (now: number) => {
    frame = 0;
    if (!visible || !laidOut) return;
    const dt = now - lastFrame;
    if (dt < MIN_FRAME_MS) {
      wake();
      return;
    }
    lastFrame = now;
    // After a rest the first step is one ordinary frame, not the whole pause.
    if (draw(now, dt > 250 ? 1000 / 60 : dt)) wake();
  };
  const wake = () => {
    if (!frame && visible) frame = requestAnimationFrame(tick);
  };

  const stir = () => {
    grassMoves = true;
    wake();
  };

  const clearTimers = () => {
    timers.forEach((id) => window.clearTimeout(id));
    timers = [];
  };

  const finish = () => {
    combed = true;
    combedAt = -1e6;
    order.fill(1);
    for (let i = 0; i < FILE_COUNT; i += 1) angle[i] = lie(i) + Math.PI * 2;
    prints = strides.map((p) => ({...p, born: -1e6}));
    hitAt = [-1e6, -1e6];
    settled = true;
  };

  const field: TrackField = {
    scatter() {
      combed = false;
      prints = [];
      hitAt = [Infinity, Infinity];
      settled = false;
      clearTimers();
      stir();
    },
    comb() {
      combed = true;
      combedAt = performance.now();
      stir();
    },
    track(onHit) {
      const now = performance.now();
      const arrivals = field.pace().hits;
      prints = strides.map((p) => ({...p, born: now + p.born}));
      hitAt = arrivals.map((ms) => now + ms);
      // Timers, not frames: the terminal must finish even while the canvas is
      // scrolled out of view and its loop is asleep.
      timers = arrivals.map((ms, i) =>
        window.setTimeout(() => {
          settled = i === arrivals.length - 1;
          onHit(i);
        }, ms),
      );
      wake();
    },
    pace() {
      return {
        steps: strides.map((p) => p.born),
        hits: [WALK_MS + 60, WALK_MS * 2 + 320],
      };
    },
    settle() {
      finish();
      stir();
    },
    repaint() {
      readInks();
      stir();
    },
    destroy() {
      cancelAnimationFrame(frame);
      clearTimers();
      resize.disconnect();
      sight.disconnect();
      host.removeEventListener('pointermove', move);
      host.removeEventListener('pointerleave', leave);
      host.removeEventListener('click', press);
    },
  };

  const host = canvas.parentElement ?? canvas;
  const still = window.matchMedia('(prefers-reduced-motion: reduce)');

  // The visitor leaves tracks too.
  const move = (e: PointerEvent) => {
    if (e.pointerType === 'touch' || still.matches) return;
    const box = canvas.getBoundingClientRect();
    pointer.x = e.clientX - box.left;
    pointer.y = e.clientY - box.top;
    pointer.on = true;
    if (!lastPrint) {
      lastPrint = {x: pointer.x, y: pointer.y};
    } else {
      const dx = pointer.x - lastPrint.x;
      const dy = pointer.y - lastPrint.y;
      if (Math.hypot(dx, dy) > 38) {
        const dir = Math.atan2(dy, dx);
        const off = pawSize * 0.36 * (left ? 1 : -1);
        left = !left;
        prints.push({
          x: pointer.x - Math.sin(dir) * off,
          y: pointer.y + Math.cos(dir) * off,
          angle: dir + Math.PI / 2,
          born: performance.now(),
          life: FADE_MS,
          weight: 0.5,
        });
        lastPrint = {x: pointer.x, y: pointer.y};
      }
    }
    stir();
  };
  const leave = () => {
    pointer.on = false;
    lastPrint = null;
    stir();
  };

  // A press is a paw put down: the grass around it gives way.
  const press = (e: MouseEvent) => {
    const box = canvas.getBoundingClientRect();
    const at = {x: e.clientX - box.left, y: e.clientY - box.top};
    const born = performance.now();
    left = !left;
    prints.push({
      ...at,
      angle: 0.75 + (left ? 0.3 : -0.3),
      born,
      life: PRESSED_MS,
      weight: 1,
    });
    if (!still.matches) rings = [...rings.slice(-3), {...at, born}];
    onPress(e.clientX);
    stir();
  };

  const resize = new ResizeObserver(() => {
    const box = canvas.getBoundingClientRect();
    if (laidOut && box.width === width && box.height === height) return;
    layout();
    laidOut = width > 0;
    if (settled) finish();
    wake();
  });
  const sight = new IntersectionObserver((entries) => {
    visible = entries.some((e) => e.isIntersecting);
    wake();
  });

  readInks();
  layout();
  laidOut = width > 0;
  for (let i = 0; i < FILE_COUNT; i += 1) angle[i] = mess[i]!;
  resize.observe(canvas);
  sight.observe(canvas);
  host.addEventListener('pointermove', move);
  host.addEventListener('pointerleave', leave);
  host.addEventListener('click', press);
  document.fonts?.ready.then(() => wake()).catch(() => undefined);

  return field;
}
