/**
 * Writes src/css/dither.png: the printed grain of the red bars.
 *
 * Ordered (Bayer) dithering of a smooth noise, as a mask, so the colour stays
 * in CSS. One dot is 2 CSS px, drawn at 2x. The tile repeats sideways.
 *
 *   node scripts/make-dither.mjs
 */
import {writeFileSync} from 'node:fs';
import {crc32, deflateSync} from 'node:zlib';

const COLS = 256;
const ROWS = 12;
const DOT = 4;

const BAYER = [
  [0, 8, 2, 10],
  [12, 4, 14, 6],
  [3, 11, 1, 9],
  [15, 7, 13, 5],
];

/** Sines whose periods divide the width, so the right edge meets the left. */
const tone = (x, y) => {
  const u = (x / COLS) * Math.PI * 2;
  const v = y / ROWS;
  return (
    0.66 +
    0.2 * Math.sin(u * 3 + v * 2.1) +
    0.16 * Math.sin(u * 7 - v * 3.4 + 1.3) +
    0.12 * Math.sin(u * 13 + v * 5.2 + 4)
  );
};

const width = COLS * DOT;
const height = ROWS * DOT;
const stride = width / 8 + 1;
const raw = Buffer.alloc(stride * height);
for (let y = 0; y < height; y += 1) {
  for (let x = 0; x < width; x += 1) {
    const cx = Math.floor(x / DOT);
    const cy = Math.floor(y / DOT);
    const inked = tone(cx, cy) > (BAYER[cy % 4][cx % 4] + 0.5) / 16;
    if (inked) raw[y * stride + 1 + (x >> 3)] |= 0x80 >> (x & 7);
  }
}

const chunk = (type, data) => {
  const body = Buffer.concat([Buffer.from(type), data]);
  const out = Buffer.alloc(body.length + 8);
  out.writeUInt32BE(data.length, 0);
  body.copy(out, 4);
  out.writeUInt32BE(crc32(body), body.length + 4);
  return out;
};

const header = Buffer.alloc(13);
header.writeUInt32BE(width, 0);
header.writeUInt32BE(height, 4);
header.set([1, 3, 0, 0, 0], 8); // 1 bit, palette

writeFileSync(
  new URL('../src/css/dither.png', import.meta.url),
  Buffer.concat([
    Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
    chunk('IHDR', header),
    chunk('PLTE', Buffer.from([0, 0, 0, 0, 0, 0])),
    chunk('tRNS', Buffer.from([0, 255])),
    chunk('IDAT', deflateSync(raw, {level: 9})),
    chunk('IEND', Buffer.alloc(0)),
  ]),
);
