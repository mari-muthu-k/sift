// TODO: pull real series from backend once endpoints exist

function hashStr(s: string): number {
  let h = 0;
  for (let i = 0; i < s.length; i++) {
    h = (Math.imul(31, h) + s.charCodeAt(i)) | 0;
  }
  return Math.abs(h);
}

export function seededSparkline(
  seed: string,
  count: number,
  fromVal: number,
  toVal: number,
  noiseScale = 0.3,
): number[] {
  let state = hashStr(seed);

  function rand() {
    state = ((Math.imul(1664525, state) + 1013904223) >>> 0);
    return state / 0xffffffff;
  }

  const range = Math.abs(toVal - fromVal) || Math.abs(fromVal) * 0.1 || 1;
  return Array.from({ length: count }, (_, i) => {
    const t = i / (count - 1);
    const base = fromVal + (toVal - fromVal) * t;
    const noise = (rand() - 0.5) * range * noiseScale;
    return base + noise;
  });
}
