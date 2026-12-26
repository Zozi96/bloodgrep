import {useSyncExternalStore, type ReactNode} from 'react';
import {onSoundChange, play, setSoundOn, soundOn} from '@site/src/lib/sound';
import styles from './SoundToggle.module.css';

/** Switches the sounds of the site on and off. The choice is remembered. */
export function SoundToggle(): ReactNode {
  const on = useSyncExternalStore(onSoundChange, soundOn, () => true);
  const label = on ? 'Turn sounds off' : 'Turn sounds on';
  return (
    <button
      type="button"
      className={styles.toggle}
      aria-label="Sounds"
      aria-pressed={on}
      title={label}
      onClick={() => {
        setSoundOn(!on);
        if (!on) play('found');
      }}>
      <svg viewBox="0 0 16 16" aria-hidden="true">
        <path d="M2.2 6.1h2.5L8.2 3v10L4.7 9.9H2.2z" />
        <path className={styles.near} d="M10.6 5.9a3 3 0 0 1 0 4.2" />
        <path className={styles.far} d="M12.5 4a5.6 5.6 0 0 1 0 8" />
        <path className={styles.mute} d="m10.6 6.1 3.8 3.8M14.4 6.1l-3.8 3.8" />
      </svg>
    </button>
  );
}
