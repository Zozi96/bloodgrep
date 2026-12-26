/**
 * The sounds of the site: a walk through dry ground, made in the browser.
 *
 * There are no audio files. Each voice is filtered noise plus, for the wooden
 * ones, a few short partials that do not form a chord, so nothing here beeps.
 *
 * Only an action of the visitor may make a sound. Callers play from event
 * handlers, never from an effect, a timer of their own or a scroll position.
 */

export type Sound =
  /** A paw on soil: following a link, pressing the ground. */
  | 'step'
  /** A dry twig: choosing one of several things. */
  | 'twig'
  /** A rubber stamp on paper: copied. */
  | 'stamp'
  /** Grass being combed: a drawing starts over. */
  | 'rustle'
  /** A pencil stroke: a letter typed. */
  | 'scratch'
  /** Two knocks on a hollow log: found. */
  | 'found'
  /** A seed in a pod: one notch of a slider. */
  | 'seed'
  /** Ink soaking into paper: the theme changes. */
  | 'soak';

export type Cue = {
  sound: Sound;
  /** Seconds from now. */
  at?: number;
  /** -1 (left) to 1 (right). */
  pan?: number;
  /** 0 to 1: how far along something is. Raises the pitch a little. */
  level?: number;
  /** Loudness against the voice's own, 1 by default. */
  gain?: number;
};

type Bench = {ac: AudioContext | OfflineAudioContext; noise: AudioBuffer};

const STORE = 'spoor:sound';
const MASTER = 0.6;
/** The same sound twice within this many seconds is one sound. */
const TWICE = 0.03;

/* ---- Parts ---------------------------------------------------------------- */

type Shape = {
  /** Seconds. */
  at: number;
  /** Seconds to full loudness. */
  rise?: number;
  /** Seconds from there to silence. */
  fall: number;
  gain: number;
};

function envelope({ac}: Bench, out: AudioNode, {at, rise = 0.002, fall, gain}: Shape) {
  const amp = ac.createGain();
  amp.gain.setValueAtTime(0, at);
  amp.gain.linearRampToValueAtTime(gain, at + rise);
  amp.gain.exponentialRampToValueAtTime(0.0001, at + rise + fall);
  amp.connect(out);
  return amp;
}

/** A burst of noise through one filter, which may slide to `to` Hz. */
function grain(
  bench: Bench,
  out: AudioNode,
  shape: Shape,
  type: BiquadFilterType,
  hz: number,
  q = 0.7,
  to?: number,
) {
  const {ac, noise} = bench;
  const length = (shape.rise ?? 0.002) + shape.fall;
  const source = ac.createBufferSource();
  source.buffer = noise;
  source.loop = true;
  const filter = ac.createBiquadFilter();
  filter.type = type;
  filter.Q.value = q;
  filter.frequency.setValueAtTime(hz, shape.at);
  if (to) filter.frequency.exponentialRampToValueAtTime(to, shape.at + length);
  source.connect(filter).connect(envelope(bench, out, shape));
  source.start(shape.at, Math.random() * (noise.duration - 0.01));
  source.stop(shape.at + length + 0.02);
}

/** One partial of something struck. `to` lets it sag, as soft ground does. */
function partial(bench: Bench, out: AudioNode, shape: Shape, hz: number, to?: number) {
  const {ac} = bench;
  const length = (shape.rise ?? 0.002) + shape.fall;
  const tone = ac.createOscillator();
  tone.frequency.setValueAtTime(hz, shape.at);
  if (to) tone.frequency.exponentialRampToValueAtTime(to, shape.at + length * 0.7);
  tone.connect(envelope(bench, out, shape));
  tone.start(shape.at);
  tone.stop(shape.at + length + 0.02);
}

const near = (value: number, spread: number) =>
  value * (1 + (Math.random() - 0.5) * 2 * spread);

/* ---- Voices --------------------------------------------------------------- */

let foot = 0;

type Voice = (bench: Bench, out: AudioNode, at: number, level: number) => void;

const VOICES: Record<Sound, Voice> = {
  step(b, out, at) {
    // Left and right feet differ, or a walk sounds like a machine.
    foot = 1 - foot;
    const k = near(foot ? 1 : 0.88, 0.05);
    partial(b, out, {at, fall: 0.12, gain: 0.7}, 176 * k, 74 * k);
    // Laptop speakers drop everything under 200 Hz: the soil has to carry it.
    grain(b, out, {at, rise: 0.003, fall: 0.085, gain: 1.3}, 'bandpass', 520 * k, 0.8, 260 * k);
    grain(b, out, {at: at + 0.011, rise: 0.006, fall: 0.06, gain: 0.3}, 'bandpass', 2500 * k, 0.8);
  },

  twig(b, out, at, level) {
    const k = near(1 + level * 0.28, 0.06);
    grain(b, out, {at, rise: 0.0008, fall: 0.022, gain: 3.6}, 'bandpass', 2700 * k, 5);
    grain(b, out, {at: at + near(0.013, 0.3), rise: 0.0008, fall: 0.034, gain: 2.6}, 'bandpass', 1650 * k, 6);
    partial(b, out, {at, rise: 0.001, fall: 0.03, gain: 0.2}, 610 * k, 480 * k);
  },

  stamp(b, out, at) {
    partial(b, out, {at, fall: 0.15, gain: 0.75}, 188, 146);
    partial(b, out, {at, fall: 0.08, gain: 0.4}, 331);
    partial(b, out, {at, fall: 0.04, gain: 0.12}, 569);
    grain(b, out, {at, rise: 0.001, fall: 0.045, gain: 0.8}, 'lowpass', 950);
    grain(b, out, {at, rise: 0.001, fall: 0.028, gain: 0.22}, 'highpass', 3200);
    // The rubber lets go of the paper.
    grain(b, out, {at: at + 0.115, rise: 0.022, fall: 0.04, gain: 0.3}, 'bandpass', 900, 1.6, 2100);
  },

  rustle(b, out, at) {
    for (let i = 0; i < 9; i += 1) {
      const swell = Math.sin(((i + 0.7) / 9) * Math.PI);
      grain(
        b,
        out,
        {at: at + near(i * 0.055, 0.2), rise: 0.03, fall: 0.09, gain: 0.24 * swell},
        'bandpass',
        near(1900 + 1700 * swell, 0.2),
        0.9,
      );
    }
  },

  scratch(b, out, at) {
    grain(b, out, {at, rise: 0.007, fall: 0.034, gain: 0.75}, 'bandpass', near(3300, 0.16), 1.5, near(2300, 0.1));
    grain(b, out, {at, fall: 0.022, gain: 0.5}, 'lowpass', 420);
  },

  found(b, out, at) {
    [1, 1.21].forEach((k, i) => {
      const when = at + i * 0.115;
      const loud = i ? 0.42 : 0.5;
      partial(b, out, {at: when, fall: 0.12, gain: 0.62 * loud}, 236 * k, 226 * k);
      partial(b, out, {at: when, fall: 0.055, gain: 0.24 * loud}, 571 * k);
      partial(b, out, {at: when, fall: 0.03, gain: 0.13 * loud}, 967 * k);
      grain(b, out, {at: when, rise: 0.001, fall: 0.016, gain: 0.5 * loud}, 'bandpass', 1250 * k, 1.2);
    });
  },

  seed(b, out, at, level) {
    const k = near(0.8 + level * 0.7, 0.05);
    grain(b, out, {at, rise: 0.0008, fall: 0.015, gain: 2.1}, 'bandpass', 3900 * k, 4.5);
    grain(b, out, {at, rise: 0.0008, fall: 0.013, gain: 0.9}, 'bandpass', 1100 * k, 2);
  },

  soak(b, out, at) {
    grain(b, out, {at, rise: 0.16, fall: 0.38, gain: 0.55}, 'lowpass', 260, 3, 900);
    grain(b, out, {at: at + 0.05, rise: 0.2, fall: 0.3, gain: 0.07}, 'bandpass', 1500, 0.8, 4200);
  },
};

/* ---- Desk ----------------------------------------------------------------- */

function bench(ac: Bench['ac']): Bench {
  const noise = ac.createBuffer(1, ac.sampleRate, ac.sampleRate);
  const data = noise.getChannelData(0);
  for (let i = 0; i < data.length; i += 1) data[i] = Math.random() * 2 - 1;
  return {ac, noise};
}

/** Everything meets here, held back so that no pile of sounds can shout. */
function mixer({ac}: Bench): AudioNode {
  const main = ac.createGain();
  main.gain.value = MASTER;
  const limit = ac.createDynamicsCompressor();
  limit.threshold.value = -14;
  limit.knee.value = 8;
  limit.ratio.value = 7;
  limit.attack.value = 0.002;
  limit.release.value = 0.09;
  main.connect(limit).connect(ac.destination);
  return main;
}

function cue(b: Bench, out: AudioNode, now: number, c: Cue) {
  const {sound, at = 0, pan = 0, level = 0, gain = 1} = c;
  const amp = b.ac.createGain();
  amp.gain.value = gain;
  const side = b.ac.createStereoPanner();
  side.pan.value = Math.max(-0.7, Math.min(0.7, pan));
  amp.connect(side).connect(out);
  VOICES[sound](b, amp, now + at, level);
}

/** Every voice into one buffer, to look at or listen to away from the page. */
export async function render(cues: readonly Cue[], seconds: number): Promise<AudioBuffer> {
  const ac = new OfflineAudioContext(2, Math.ceil(44100 * seconds), 44100);
  const b = bench(ac);
  const out = mixer(b);
  cues.forEach((c) => cue(b, out, 0.005, c));
  return ac.startRendering();
}

/* ---- The page's own ------------------------------------------------------- */

let live: {b: Bench; out: AudioNode} | undefined;
const heard = new Map<Sound, number>();
const listeners = new Set<() => void>();
let on: boolean | undefined;

function stored(): string | null {
  try {
    return window.localStorage.getItem(STORE);
  } catch {
    return null;
  }
}

/** On unless switched off. Asking for less motion also asks for quiet. */
export function soundOn(): boolean {
  if (typeof window === 'undefined') return true;
  if (on === undefined) {
    const choice = stored();
    on = choice
      ? choice === 'on'
      : !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }
  return on;
}

export function setSoundOn(next: boolean): void {
  on = next;
  try {
    window.localStorage.setItem(STORE, next ? 'on' : 'off');
  } catch {
    // Private mode: the choice lasts as long as the page.
  }
  if (!next) {
    void (live?.b.ac as AudioContext | undefined)?.close();
    live = undefined;
  }
  listeners.forEach((tell) => tell());
}

export function onSoundChange(tell: () => void): () => void {
  listeners.add(tell);
  return () => {
    listeners.delete(tell);
  };
}

function desk() {
  if (!live) {
    if (typeof AudioContext === 'undefined') return undefined;
    const b = bench(new AudioContext({latencyHint: 'interactive'}));
    live = {b, out: mixer(b)};
  }
  return live;
}

const silence = () => undefined;

/**
 * Plays cues together, on one clock. Returns a way to cut short what has not
 * sounded yet, for a drawing that starts over before it is done.
 */
export function playAll(cues: readonly Cue[]): () => void {
  if (typeof window === 'undefined' || cues.length === 0 || !soundOn()) return silence;
  const d = desk();
  if (!d) return silence;
  const {ac} = d.b;
  const group = ac.createGain();
  group.connect(d.out);
  let cut = false;

  const start = () => {
    if (cut || live !== d) return;
    const now = ac.currentTime + 0.004;
    cues.forEach((c) => cue(d.b, group, now, c));
    const last = Math.max(...cues.map((c) => c.at ?? 0));
    window.setTimeout(() => group.disconnect(), (last + 1.5) * 1000);
  };
  if (ac.state === 'running') start();
  else (ac as AudioContext).resume().then(start, silence);

  return () => {
    cut = true;
    group.gain.setTargetAtTime(0, ac.currentTime, 0.012);
  };
}

export function play(sound: Sound, options: Omit<Cue, 'sound'> = {}): void {
  const now = typeof performance === 'undefined' ? 0 : performance.now() / 1000;
  if (now - (heard.get(sound) ?? -1) < TWICE) return;
  heard.set(sound, now);
  playAll([{sound, ...options}]);
}

/** Where on the screen something is, as a side to hear it from. */
export function panOf(clientX: number): number {
  return ((clientX / window.innerWidth) * 2 - 1) * 0.5;
}
