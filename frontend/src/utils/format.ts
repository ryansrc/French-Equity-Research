/**
 * Formatting helpers. Missing (null / undefined / non-finite) values render as '—',
 * never 0 or 'null', per the FER data convention.
 */

export const MISSING = '—';

export function isMissing(value: unknown): boolean {
  if (value === null || value === undefined) return true;
  if (typeof value === 'number' && !Number.isFinite(value)) return true;
  if (typeof value === 'string' && value.trim() === '') return true;
  return false;
}

export function valueOrMissing(value: unknown): string {
  if (isMissing(value)) return MISSING;
  return String(value);
}

export function formatNumber(value: number | null | undefined, decimals = 2): string {
  if (value == null || !Number.isFinite(value)) return MISSING;
  return new Intl.NumberFormat('fr-FR', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

export function formatCurrency(value: number | null | undefined, decimals = 0): string {
  if (value == null || !Number.isFinite(value)) return MISSING;
  return new Intl.NumberFormat('fr-FR', {
    style: 'currency',
    currency: 'EUR',
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

export function formatPercent(value: number | null | undefined, decimals = 2): string {
  if (value == null || !Number.isFinite(value)) return MISSING;
  return new Intl.NumberFormat('fr-FR', {
    style: 'percent',
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
    signDisplay: 'exceptZero',
  }).format(value / 100);
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return MISSING;
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return MISSING;
  return new Intl.DateTimeFormat('fr-FR', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  }).format(d);
}

export function formatLabel(key: string): string {
  return key
    .split(/_|-/)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ');
}
