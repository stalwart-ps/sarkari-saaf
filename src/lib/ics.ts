import { addDaysIso } from './dates.ts';
import type { JobPosting } from './jobSchema.ts';

function toIcsDate(isoDate: string): string {
  return isoDate.replaceAll('-', '');
}

function toIcsTimestamp(isoDate: string): string {
  return `${toIcsDate(isoDate)}T000000Z`;
}

function escapeIcsText(value: string): string {
  return value
    .replaceAll('\\', '\\\\')
    .replaceAll(';', '\\;')
    .replaceAll(',', '\\,')
    .replaceAll('\r\n', '\\n')
    .replaceAll('\n', '\\n');
}

/**
 * Folds an RFC 5545 content line at 75 octets using CRLF + single space.
 */
function foldIcsLine(line: string): string {
  const maxOctets = 75;
  const encoder = new TextEncoder();
  if (encoder.encode(line).length <= maxOctets) {
    return line;
  }

  const chunks: string[] = [];
  let current = '';
  let currentBytes = 0;

  for (const ch of line) {
    const chBytes = encoder.encode(ch).length;
    const limit = chunks.length === 0 ? maxOctets : maxOctets - 1;
    if (currentBytes + chBytes > limit && current.length > 0) {
      chunks.push(current);
      current = ch;
      currentBytes = chBytes;
    } else {
      current += ch;
      currentBytes += chBytes;
    }
  }

  if (current.length > 0) {
    chunks.push(current);
  }

  return chunks.join('\r\n ');
}

/**
 * Generates an RFC 5545 iCalendar (.ics) file containing all known dates for a job posting.
 */
export function generateJobIcs(job: JobPosting, canonicalJobUrl?: string): string {
  const lines: string[] = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//Sarkari Saaf//Recruitment Dates//EN',
    'CALSCALE:GREGORIAN',
    'METHOD:PUBLISH',
    `X-WR-CALNAME:${escapeIcsText(`${job.shortTitle} (${job.cycle})`)}`,
  ];

  const dtStamp = toIcsTimestamp(job.lastReviewed);
  const primaryOfficialLink =
    job.links.find((l) => l.stage === 'apply')?.url ?? job.links[0]?.url;

  job.importantDates.forEach((item, index) => {
    const startIso = item.date ?? item.start ?? null;
    if (!startIso) return;

    const endInclusiveIso = item.date ? item.date : (item.end ?? startIso);
    const endExclusiveIso = addDaysIso(endInclusiveIso, 1);

    const descParts: string[] = [`${job.title} (Cycle ${job.cycle}) — ${job.organization}`];
    if (item.time) descParts.push(`Closing/Event time: ${item.time}`);
    if (item.note) descParts.push(`Note: ${item.note}`);
    if (primaryOfficialLink) descParts.push(`Official link: ${primaryOfficialLink}`);
    if (canonicalJobUrl) descParts.push(`Guide page: ${canonicalJobUrl}`);
    descParts.push('Unofficial guide. Always confirm on the official website.');

    lines.push('BEGIN:VEVENT');
    lines.push(`UID:${job.id}-date-${index}@sarkarisaaf.local`);
    lines.push(`DTSTAMP:${dtStamp}`);
    lines.push(`DTSTART;VALUE=DATE:${toIcsDate(startIso)}`);
    lines.push(`DTEND;VALUE=DATE:${toIcsDate(endExclusiveIso)}`);
    lines.push(`SUMMARY:${escapeIcsText(`${job.shortTitle}: ${item.label}`)}`);
    lines.push(`DESCRIPTION:${escapeIcsText(descParts.join('\n'))}`);
    if (primaryOfficialLink) {
      lines.push(`URL:${primaryOfficialLink}`);
    }
    lines.push('STATUS:CONFIRMED');
    lines.push('TRANSP:TRANSPARENT');
    lines.push('END:VEVENT');
  });

  lines.push('END:VCALENDAR');

  return `${lines.map(foldIcsLine).join('\r\n')}\r\n`;
}
