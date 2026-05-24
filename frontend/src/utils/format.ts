const USD_FMT = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
});

export function fmtCurrency(n: number): string {
  return USD_FMT.format(n);
}

export function fmtPct(n: number, decimals = 0): string {
  return `${(n * 100).toFixed(decimals)}%`;
}

export function fmtPctDiff(a: number, b: number): string {
  const diff = (b - a) * 100;
  return `${diff >= 0 ? '+' : ''}${diff.toFixed(0)} points`;
}

export function fmtDate(s: string): string {
  return new Intl.DateTimeFormat('en-US', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(s));
}

export function fmtDateShort(s: string): string {
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
  }).format(new Date(s));
}
