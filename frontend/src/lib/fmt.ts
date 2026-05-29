/** Number / date formatters used across the dashboard. */

export const nf = new Intl.NumberFormat('en-US');
export const nf2 = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function fmtNum(v: number | null | undefined, decimals = 0): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return '—';
  return new Intl.NumberFormat('en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals
  }).format(v);
}

export function fmtPct(v: number | null | undefined, decimals = 1, withSign = true): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return '—';
  const sign = withSign && v > 0 ? '+' : '';
  return `${sign}${v.toFixed(decimals)}%`;
}

export function fmtPrice(v: number | null | undefined): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return '—';
  if (v >= 10_000) return new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 }).format(v);
  if (v >= 100) return v.toFixed(2);
  if (v >= 1) return v.toFixed(2);
  return v.toFixed(4);
}

export function fmtMcap(b: number | null | undefined): string {
  if (b === null || b === undefined || !Number.isFinite(b)) return '—';
  if (b >= 1000) return `$${(b / 1000).toFixed(2)}T`;
  if (b >= 1) return `$${b.toFixed(1)}B`;
  return `$${(b * 1000).toFixed(0)}M`;
}

export function fmtMoney(usd: number | null | undefined, opts: { compact?: boolean } = {}): string {
  if (usd === null || usd === undefined || !Number.isFinite(usd)) return '—';
  if (opts.compact) {
    if (Math.abs(usd) >= 1e9) return `${signed(usd, 1e9)}B`;
    if (Math.abs(usd) >= 1e6) return `${signed(usd, 1e6)}M`;
    if (Math.abs(usd) >= 1e3) return `${signed(usd, 1e3)}K`;
  }
  return `${usd < 0 ? '-' : ''}$${Math.abs(usd).toFixed(2)}`;
}
function signed(usd: number, div: number) {
  const v = usd / div;
  return `${v < 0 ? '-' : ''}$${Math.abs(v).toFixed(2)}`;
}

export function fmtDate(d: string | null | undefined, fmt: 'short' | 'long' = 'short'): string {
  if (!d) return '—';
  try {
    const dt = new Date(d);
    if (Number.isNaN(dt.getTime())) return d;
    if (fmt === 'short') {
      return dt.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
    }
    return dt.toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric' });
  } catch {
    return d;
  }
}

export function deltaClass(v: number | null | undefined): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return 'mute';
  if (v > 0) return 'up';
  if (v < 0) return 'down';
  return 'mute';
}

export function daysAgo(d: string | null | undefined): string {
  if (!d) return '—';
  const dt = new Date(d);
  if (Number.isNaN(dt.getTime())) return d;
  const days = Math.floor((Date.now() - dt.getTime()) / (1000 * 60 * 60 * 24));
  if (days === 0) return 'today';
  if (days === 1) return 'yesterday';
  if (days < 30) return `${days}d ago`;
  if (days < 365) return `${Math.floor(days / 30)}mo ago`;
  return `${Math.floor(days / 365)}y ago`;
}
