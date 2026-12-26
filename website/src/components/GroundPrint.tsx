import {useEffect, useRef, type MouseEvent, type ReactNode} from 'react';
import {useColorMode} from '@docusaurus/theme-common';
import {prefersReducedMotion, useSeen} from '@site/src/lib/motion';
import {panOf, play} from '@site/src/lib/sound';
import {createGroundField, type GroundField} from './groundField';
import {Lab} from './Lab';
import styles from './GroundPrint.module.css';

/** Someone has walked here already: across the plate, a little uphill. */
const WALK = [
  {u: 0.1, v: 0.78},
  {u: 0.25, v: 0.5},
  {u: 0.42, v: 0.64},
  {u: 0.57, v: 0.35},
  {u: 0.75, v: 0.5},
  {u: 0.9, v: 0.22},
] as const;
const HEADING = 1.32;

/** What the name means, as a piece of ground to leave it in. */
export function GroundPrint(): ReactNode {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const plateRef = useRef<HTMLButtonElement>(null);
  const fieldRef = useRef<GroundField | null>(null);
  const seen = useSeen(plateRef, 0.4);
  const presses = useRef(0);
  const {colorMode} = useColorMode();

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return undefined;
    const field = createGroundField(canvas);
    fieldRef.current = field;
    return () => {
      field.destroy();
      fieldRef.current = null;
    };
  }, []);

  useEffect(() => {
    fieldRef.current?.repaint();
  }, [colorMode]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!seen || !canvas) return undefined;
    const still = prefersReducedMotion();
    const timers = WALK.map(({u, v}, i) =>
      window.setTimeout(
        () => {
          const {width, height} = canvas.getBoundingClientRect();
          fieldRef.current?.press(u * width, v * height, HEADING + (i % 2 ? 0.12 : -0.12), still);
        },
        still ? 0 : 200 + i * 210,
      ),
    );
    return () => timers.forEach((id) => window.clearTimeout(id));
  }, [seen]);

  const press = (e: MouseEvent<HTMLButtonElement>) => {
    const box = e.currentTarget.getBoundingClientRect();
    presses.current += 1;
    const n = presses.current;
    // From the keyboard there is no pointer: walk on from left to right.
    const byKey = e.detail === 0;
    const x = byKey ? ((n * 0.17) % 0.9) * box.width + 30 : e.clientX - box.left;
    const y = byKey ? (n % 2 ? 0.68 : 0.34) * box.height : e.clientY - box.top;
    fieldRef.current?.press(x, y, HEADING + Math.sin(n * 2.4) * 0.5);
    play('step', {pan: panOf(box.left + x), gain: 1.25});
  };

  return (
    <Lab about="spoor, noun: the track an animal leaves." prompt="press the ground.">
      <button
        ref={plateRef}
        type="button"
        className={styles.plate}
        aria-label="A plate of bare ground with a trail of paw prints. Press to leave another print."
        onClick={press}>
        <canvas ref={canvasRef} className={styles.ground} aria-hidden="true" />
      </button>
    </Lab>
  );
}
