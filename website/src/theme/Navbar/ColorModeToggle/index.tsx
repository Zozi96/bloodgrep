import type {ReactNode} from 'react';
import ColorModeToggle from '@theme-original/Navbar/ColorModeToggle';
import type {Props} from '@theme/Navbar/ColorModeToggle';
import {SoundToggle} from '@site/src/components/SoundToggle';

/** The stock theme switch, with the sound switch beside it. */
export default function NavbarColorModeToggle(props: Props): ReactNode {
  return (
    <>
      <SoundToggle />
      <ColorModeToggle {...props} />
    </>
  );
}
