const toe = (cx: number, cy: number, rx: number, ry: number, deg: number) => {
  const a = (deg * Math.PI) / 180;
  const dx = Math.sin(a) * ry;
  const dy = Math.cos(a) * ry;
  const from = `${(cx - dx).toFixed(2)} ${(cy + dy).toFixed(2)}`;
  const to = `${(cx + dx).toFixed(2)} ${(cy - dy).toFixed(2)}`;
  return `M${from}A${rx} ${ry} ${deg} 0 1 ${to}A${rx} ${ry} ${deg} 0 1 ${from}Z`;
};

/** The brand paw on its 0–100 grid, one path per pad, for a canvas. */
export const PAW_PATHS: readonly string[] = [
  toe(17.5, 43, 8.2, 12.2, -26),
  toe(38, 25.5, 8.6, 13.2, -10),
  toe(62, 25.5, 8.6, 13.2, 10),
  toe(82.5, 43, 8.2, 12.2, 26),
  'M50 45C62 45 71 57 75 71C78 81.5 71 89 61 87C56 86 54 83 50 83C46 83 44 86 39 87C29 89 22 81.5 25 71C29 57 38 45 50 45Z',
];
