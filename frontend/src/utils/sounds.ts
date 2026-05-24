// gain values are intentionally very low; UI feedback, not notifications

let ctx: AudioContext | null = null;

function getCtx(): AudioContext {
  if (!ctx) ctx = new AudioContext();
  if (ctx.state === 'suspended') ctx.resume();
  return ctx;
}

const MUTE_KEY = 'sift-muted';

export function isMuted(): boolean {
  return localStorage.getItem(MUTE_KEY) !== 'false';
}

export function setMuted(muted: boolean): void {
  localStorage.setItem(MUTE_KEY, String(muted));
}

export function toggleMute(): boolean {
  const next = !isMuted();
  setMuted(next);
  return next;
}

export function tick(): void {
  if (isMuted()) return;
  try {
    const c = getCtx();
    const osc = c.createOscillator();
    const gain = c.createGain();
    osc.connect(gain);
    gain.connect(c.destination);
    osc.type = 'sine';
    osc.frequency.value = 880;
    gain.gain.setValueAtTime(0.05, c.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, c.currentTime + 0.04);
    osc.start(c.currentTime);
    osc.stop(c.currentTime + 0.05);
  } catch { /* AudioContext unavailable in some environments */ }
}

export function confirm(): void {
  if (isMuted()) return;
  try {
    const c = getCtx();
    ([0, 0.025] as const).forEach((delay, i) => {
      const osc = c.createOscillator();
      const gain = c.createGain();
      osc.connect(gain);
      gain.connect(c.destination);
      osc.type = 'sine';
      osc.frequency.value = [523, 784][i];
      gain.gain.setValueAtTime(0.08, c.currentTime + delay);
      gain.gain.exponentialRampToValueAtTime(0.001, c.currentTime + delay + 0.12);
      osc.start(c.currentTime + delay);
      osc.stop(c.currentTime + delay + 0.14);
    });
  } catch { /* ignore */ }
}

export function alertSound(): void {
  if (isMuted()) return;
  try {
    const c = getCtx();
    const osc = c.createOscillator();
    const gain = c.createGain();
    osc.connect(gain);
    gain.connect(c.destination);
    osc.type = 'sine';
    osc.frequency.setValueAtTime(440, c.currentTime);
    osc.frequency.exponentialRampToValueAtTime(380, c.currentTime + 0.06);
    gain.gain.setValueAtTime(0.06, c.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, c.currentTime + 0.06);
    osc.start(c.currentTime);
    osc.stop(c.currentTime + 0.07);
  } catch { /* ignore */ }
}
