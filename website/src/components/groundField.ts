/**
 * A plate of bare ground, printed in dots, that takes a paw print wherever it
 * is pressed. The light falls from wherever the pointer is.
 *
 * Kept free of React. The ground is a height map of one value per dot; the
 * dots are its shading, thresholded the way a one-colour press would. It paints
 * only while something moves, so at rest it costs nothing.
 */
import {PAW_PATHS} from './paw';

/** CSS px per dot. */
const DOT = 2;
const MAX_PRINTS = 14;
const PRESS_MS = 300;
const HEAL_MS = 900;

const BAYER = Float32Array.from(
  [
    0, 32, 8, 40, 2, 34, 10, 42, 48, 16, 56, 24, 50, 18, 58, 26, 12, 44, 4, 36,
    14, 46, 6, 38, 60, 28, 52, 20, 62, 30, 54, 22, 3, 35, 11, 43, 1, 33, 9, 41,
    51, 19, 59, 27, 49, 17, 57, 25, 15, 47, 7, 39, 13, 45, 5, 37, 63, 31, 55,
    23, 61, 29, 53, 21,
  ],
  (n) => (n + 0.5) / 64,
);

type Print = {
  /** Corner of the stamp on the plate, in dots. */
  x: number;
  y: number;
  size: number;
  /** How deep each dot goes, 0 to 1, and the soil pushed up around it. */
  sunk: Float32Array;
  rim: Float32Array;
  born: number;
  /** Timestamp the ground begins to close over it. */
  heals: number;
};

type Rgb = readonly [number, number, number];

export type GroundField = {
  /** Leaves a print, at `x` and `y` in CSS px of the plate. */
  press: (x: number, y: number, angle: number, now?: boolean) => void;
  repaint: () => void;
  destroy: () => void;
};

function hash(x: number, y: number): number {
  const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453;
  return s - Math.floor(s);
}

/** Smooth noise, one bump per unit. */
function soil(x: number, y: number): number {
  const ix = Math.floor(x);
  const iy = Math.floor(y);
  const fx = x - ix;
  const fy = y - iy;
  const u = fx * fx * (3 - 2 * fx);
  const v = fy * fy * (3 - 2 * fy);
  const top = hash(ix, iy) * (1 - u) + hash(ix + 1, iy) * u;
  const low = hash(ix, iy + 1) * (1 - u) + hash(ix + 1, iy + 1) * u;
  return top * (1 - v) + low * v;
}

/** Three passes of a box are close enough to a Gaussian. */
function blur(from: Float32Array, size: number, radius: number): Float32Array {
  let a = from;
  for (let pass = 0; pass < 3; pass += 1) {
    for (const [step, line] of [
      [1, size],
      [size, 1],
    ] as const) {
      const b = new Float32Array(a.length);
      for (let l = 0; l < size; l += 1) {
        let sum = 0;
        for (let i = -radius; i < size + radius; i += 1) {
          const enters = i + radius;
          const leaves = i - radius - 1;
          if (enters < size) sum += a[l * line + enters * step]!;
          if (leaves >= 0) sum -= a[l * line + leaves * step]!;
          if (i >= 0 && i < size) b[l * line + i * step] = sum / (radius * 2 + 1);
        }
      }
      a = b;
    }
  }
  return a;
}

/** `width` is the paw's own, in dots; the stamp leaves room for its rim. */
function cutStamp(width: number, angle: number) {
  const size = Math.ceil(width * 1.7);
  const block = document.createElement('canvas');
  block.width = block.height = size;
  const ctx = block.getContext('2d', {willReadFrequently: true})!;
  ctx.translate(size / 2, size / 2);
  ctx.rotate(angle);
  ctx.scale(width / 84, width / 84);
  ctx.translate(-50, -52);
  PAW_PATHS.forEach((d) => ctx.fill(new Path2D(d)));
  const pixels = ctx.getImageData(0, 0, size, size).data;
  const flat = new Float32Array(size * size);
  for (let i = 0; i < flat.length; i += 1) flat[i] = pixels[i * 4 + 3]! / 255;
  const sunk = blur(flat, size, Math.max(1, Math.round(width / 44)));
  const wide = blur(flat, size, Math.max(2, Math.round(width / 15)));
  const rim = wide.map((v, i) => Math.max(0, v - sunk[i]!));
  return {size, sunk, rim};
}

export function createGroundField(canvas: HTMLCanvasElement): GroundField {
  const ctx = canvas.getContext('2d')!;
  const plate = canvas.parentElement ?? canvas;
  const still = window.matchMedia('(prefers-reduced-motion: reduce)');

  let cols = 0;
  let rows = 0;
  let bare = new Float32Array(0);
  let height = new Float32Array(0);
  let wet = new Float32Array(0);
  let image: ImageData | undefined;
  let prints: Print[] = [];
  let dotInk: Rgb = [255, 255, 255];
  let redInk: Rgb = [220, 31, 58];
  /** On paper the dots are shadow; on black they are light. */
  let paper = false;

  const light = {x: -0.62, y: -0.72};
  const aim = {...light};
  let frame = 0;
  let visible = true;
  let moved = true;
  let last = 0;

  const readInks = () => {
    const css = getComputedStyle(canvas);
    const probe = document.createElement('canvas').getContext('2d', {
      willReadFrequently: true,
    })!;
    const rgb = (name: string): Rgb => {
      probe.fillStyle = css.getPropertyValue(name).trim() || '#000';
      probe.fillRect(0, 0, 1, 1);
      const [r = 0, g = 0, b = 0] = probe.getImageData(0, 0, 1, 1).data;
      return [r, g, b];
    };
    dotInk = rgb('--sp-ink-1');
    redInk = rgb('--sp-red');
    const [r, g, b] = rgb('--sp-ground');
    paper = r + g + b > 380;
  };

  const layout = () => {
    const box = plate.getBoundingClientRect();
    const nextCols = Math.floor(box.width / DOT);
    const nextRows = Math.floor(box.height / DOT);
    if (nextCols < 8 || nextRows < 8) return;
    if (nextCols === cols && nextRows === rows) return;
    const wider = nextCols / (cols || nextCols);
    prints.forEach((p) => {
      p.x *= wider;
    });
    cols = canvas.width = nextCols;
    rows = canvas.height = nextRows;
    // Whole dots only: a stretched one would beat against its neighbours.
    canvas.style.width = `${cols * DOT}px`;
    canvas.style.height = `${rows * DOT}px`;
    image = ctx.createImageData(cols, rows);
    bare = new Float32Array(cols * rows);
    height = new Float32Array(cols * rows);
    wet = new Float32Array(cols * rows);
    for (let y = 0; y < rows; y += 1) {
      for (let x = 0; x < cols; x += 1) {
        bare[y * cols + x] =
          soil(x / 21, y / 17) * 1.5 + soil(x / 6 + 40, y / 6) * 0.5 + soil(x / 2 + 9, y / 2) * 0.2;
      }
    }
    moved = true;
  };

  /** How far down a print is: quick in, a little rebound, slow to close. */
  const depth = (p: Print, now: number) => {
    const t = Math.min(1, Math.max(0, (now - p.born) / PRESS_MS));
    const inward = 1 - (1 - t) ** 3 + 0.22 * Math.sin(t * Math.PI) * (1 - t);
    const gone = Math.min(1, Math.max(0, (now - p.heals) / HEAL_MS));
    return inward * (1 - gone);
  };

  const settleGround = (now: number): boolean => {
    prints = prints.filter((p) => now - p.heals < HEAL_MS);
    height.set(bare);
    wet.fill(0);
    let busy = false;
    for (const p of prints) {
      const deep = depth(p, now);
      if (now - p.born < PRESS_MS || now > p.heals) busy = true;
      const x0 = Math.round(p.x);
      const y0 = Math.round(p.y);
      for (let sy = Math.max(0, -y0); sy < p.size && y0 + sy < rows; sy += 1) {
        for (let sx = Math.max(0, -x0); sx < p.size && x0 + sx < cols; sx += 1) {
          const s = sy * p.size + sx;
          const sunk = p.sunk[s]!;
          const rim = p.rim[s]!;
          if (sunk < 0.004 && rim < 0.004) continue;
          const i = (y0 + sy) * cols + x0 + sx;
          // Pressed soil is smooth: the grain goes with the depth.
          height[i] = height[i]! * (1 - sunk * deep * 0.75) + (rim * 9 - sunk * 8.5) * deep;
          wet[i] = Math.max(wet[i]!, sunk * deep);
        }
      }
    }
    return busy;
  };

  const paint = () => {
    if (!image) return;
    const {data} = image;
    const {x: lx, y: ly} = light;
    for (let y = 0; y < rows; y += 1) {
      const up = y > 0 ? -cols : 0;
      const down = y < rows - 1 ? cols : 0;
      for (let x = 0; x < cols; x += 1) {
        const i = y * cols + x;
        const dx = height[i + (x < cols - 1 ? 1 : 0)]! - height[i - (x > 0 ? 1 : 0)]!;
        const dy = height[i + down]! - height[i + up]!;
        const lit = dx * lx + dy * ly;
        const blood = wet[i]!;
        // Bare ground is mostly paper; the print is mostly ink.
        let tone: number;
        let ink = dotInk;
        if (blood > 0.42) {
          ink = redInk;
          tone = paper ? 0.74 - lit * 0.36 : 0.6 + lit * 0.42;
        } else {
          tone = paper ? 0.13 - lit * 0.62 : 0.1 + lit * 0.7;
        }
        // The plate fades out towards its edges instead of ending.
        const edge = Math.min(x, cols - 1 - x, (y + 1) * 1.6, (rows - y) * 1.6) / 34;
        if (edge < 1) tone *= edge;
        const o = i * 4;
        if (tone > BAYER[(y & 7) * 8 + (x & 7)]!) {
          data[o] = ink[0];
          data[o + 1] = ink[1];
          data[o + 2] = ink[2];
          data[o + 3] = 255;
        } else {
          data[o + 3] = 0;
        }
      }
    }
    ctx.putImageData(image, 0, 0);
  };

  const tick = (now: number) => {
    frame = 0;
    if (!visible || cols === 0) return;
    const dt = Math.min(50, now - last);
    last = now;
    let busy = false;
    if (moved) {
      moved = settleGround(now);
      busy = moved;
    }
    const ease = 1 - 0.86 ** (dt / (1000 / 60));
    const gap = Math.hypot(aim.x - light.x, aim.y - light.y);
    if (gap > 0.004) {
      light.x += (aim.x - light.x) * ease;
      light.y += (aim.y - light.y) * ease;
      busy = true;
    }
    paint();
    // A print that is due to heal wakes the plate by itself.
    if (busy || prints.some((p) => p.heals < Infinity)) wake();
  };
  const wake = () => {
    if (!frame && visible) frame = requestAnimationFrame(tick);
  };

  const point = (e: PointerEvent) => {
    if (still.matches) return;
    const box = canvas.getBoundingClientRect();
    const x = ((e.clientX - box.left) / box.width) * 2 - 1;
    const y = ((e.clientY - box.top) / box.height) * 2 - 1;
    const far = Math.max(0.35, Math.hypot(x, y));
    aim.x = (x / far) * 0.95;
    aim.y = (y / far) * 0.95;
    wake();
  };

  const resize = new ResizeObserver(() => {
    layout();
    wake();
  });
  const sight = new IntersectionObserver((entries) => {
    visible = entries.some((e) => e.isIntersecting);
    wake();
  });

  readInks();
  layout();
  resize.observe(plate);
  sight.observe(canvas);
  canvas.addEventListener('pointermove', point);
  wake();

  return {
    press(x, y, angle, now = false) {
      const at = performance.now();
      const width = Math.max(34, Math.min(58, cols / 7.5));
      const {size, sunk, rim} = cutStamp(width, angle);
      const settled = now || still.matches;
      prints.push({
        x: x / DOT - size / 2,
        y: y / DOT - size / 2,
        size,
        sunk,
        rim,
        born: settled ? at - PRESS_MS : at,
        heals: Infinity,
      });
      const open = prints.filter((p) => p.heals === Infinity);
      if (open.length > MAX_PRINTS) open[0]!.heals = at;
      moved = true;
      wake();
    },
    repaint() {
      readInks();
      wake();
    },
    destroy() {
      cancelAnimationFrame(frame);
      resize.disconnect();
      sight.disconnect();
      canvas.removeEventListener('pointermove', point);
    },
  };
}
