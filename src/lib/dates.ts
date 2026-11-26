export const IST_TIMEZONE = 'Asia/Kolkata';

const MONTHS_SHORT = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
] as const;

const ISO_DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;

export function isValidIsoDateString(value: string): boolean {
  const match = ISO_DATE_RE.exec(value);
  if (!match) return false;

  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);

  if (month < 1 || month > 12 || day < 1 || day > 31) return false;

  const utc = new Date(Date.UTC(year, month - 1, day));
  return (
    utc.getUTCFullYear() === year &&
    utc.getUTCMonth() === month - 1 &&
    utc.getUTCDate() === day
  );
}

/**
 * Returns today's calendar date (`YYYY-MM-DD`) in `Asia/Kolkata`.
 */
export function getTodayIST(now: Date = new Date()): string {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: IST_TIMEZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(now);
}

/**
 * Formats a `YYYY-MM-DD` date in Indian style, e.g. `15 Mar 2027`.
 */
export function formatIndianDate(
  isoDate: string | null | undefined,
  fallback = 'Not announced yet',
): string {
  if (!isoDate) return fallback;

  const match = ISO_DATE_RE.exec(isoDate);
  if (!match) return isoDate;

  const year = match[1];
  const monthIdx = Number(match[2]) - 1;
  const day = Number(match[3]);
  const monthName = MONTHS_SHORT[monthIdx];
  if (!monthName) return isoDate;

  return `${day} ${monthName} ${year}`;
}

/**
 * Computes exact whole-day difference (`toIso - fromIso`) between two `YYYY-MM-DD` dates.
 */
export function diffDaysIST(fromIso: string, toIso: string): number {
  const fromMatch = ISO_DATE_RE.exec(fromIso);
  const toMatch = ISO_DATE_RE.exec(toIso);
  if (!fromMatch || !toMatch) {
    throw new Error(`Invalid ISO date passed to diffDaysIST: "${fromIso}", "${toIso}"`);
  }

  const fromUtc = Date.UTC(
    Number(fromMatch[1]),
    Number(fromMatch[2]) - 1,
    Number(fromMatch[3]),
  );
  const toUtc = Date.UTC(
    Number(toMatch[1]),
    Number(toMatch[2]) - 1,
    Number(toMatch[3]),
  );

  return Math.round((toUtc - fromUtc) / 86_400_000);
}

/**
 * Adds (or subtracts) calendar days to a `YYYY-MM-DD` string.
 */
export function addDaysIso(isoDate: string, days: number): string {
  const match = ISO_DATE_RE.exec(isoDate);
  if (!match) {
    throw new Error(`Invalid ISO date passed to addDaysIso: "${isoDate}"`);
  }
  const utc = Date.UTC(
    Number(match[1]),
    Number(match[2]) - 1,
    Number(match[3]) + days,
  );
  return new Date(utc).toISOString().slice(0, 10);
}

/**
 * Shifts a `YYYY-MM-DD` date by whole calendar years, clamping Feb 29 to Feb 28 in non-leap years.
 */
export function shiftYearsIso(isoDate: string, deltaYears: number): string {
  const match = ISO_DATE_RE.exec(isoDate);
  if (!match) {
    throw new Error(`Invalid ISO date passed to shiftYearsIso: "${isoDate}"`);
  }
  const targetYear = Number(match[1]) + deltaYears;
  const month = Number(match[2]);
  const day = Number(match[3]);
  const maxDayInMonth = new Date(Date.UTC(targetYear, month, 0)).getUTCDate();
  const clampedDay = Math.min(day, maxDayInMonth);
  const mm = String(month).padStart(2, '0');
  const dd = String(clampedDay).padStart(2, '0');
  return `${targetYear}-${mm}-${dd}`;
}

/**
 * Returns whole days elapsed since `pastIso` relative to `todayIso` (`todayIso - pastIso`).
 */
export function daysSinceIso(pastIso: string, todayIso: string = getTodayIST()): number {
  return diffDaysIST(pastIso, todayIso);
}
