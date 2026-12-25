import type {ReactNode} from 'react';
import type {Props} from '@theme/Footer/Copyright';
import {BloodDrop, OutArrow, SpoorPaw} from '@site/src/components/BloodPrimitives';

export default function FooterCopyright({copyright}: Props): ReactNode {
  return (
    <div className="sp-colophon">
      <div className="sp-colophon-mark">
        <span className="sp-colophon-icons" aria-hidden="true">
          <SpoorPaw className="sp-colophon-paw" />
          <span className="sp-colophon-x">×</span>
          <BloodDrop className="sp-colophon-drop" />
        </span>
        <span className="sp-colophon-spec">
          Forged in Blood 0.0.22 · spoor v0.3.0 · MIT
        </span>
        <span className="sp-colophon-links">
          <a
            href="https://blood-lang.org/"
            target="_blank"
            rel="noopener noreferrer">
            blood-lang.org <OutArrow />
          </a>
          <a
            href="https://github.com/Zozi96/spoor"
            target="_blank"
            rel="noopener noreferrer">
            Zozi96/spoor <OutArrow />
          </a>
        </span>
      </div>
      <div
        className="footer__copyright sp-colophon-copy"
        // eslint-disable-next-line react/no-danger
        dangerouslySetInnerHTML={{__html: copyright}}
      />
    </div>
  );
}
