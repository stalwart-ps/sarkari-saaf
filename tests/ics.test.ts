import { describe, expect, it } from 'vitest';
import { generateJobIcs } from '../src/lib/ics.ts';
import type { JobPosting } from '../src/lib/jobSchema.ts';

const sampleJob: JobPosting = {
  id: 'sample-ics-2027',
  title: 'Sample ICS Recruitment, 2027',
  shortTitle: 'Sample ICS 2027',
  cycle: '2027',
  organization: 'Sample Board; Dept',
  department: 'SSC',
  category: ['ssc'],
  state: 'All India',
  qualification: ['Graduate'],
  status: 'open',
  summary: 'Sample ICS test posting.',
  importantDates: [
    { label: 'Last date to apply', type: 'application-end', date: '2027-03-15', time: '17:00 IST' },
    { label: 'Correction window', type: 'correction', start: '2027-03-17', end: '2027-03-20' },
    { label: 'Exam date', type: 'exam', date: null },
  ],
  links: [
    {
      label: 'Apply online',
      stage: 'apply',
      url: 'https://ssc.gov.in/apply',
      lastVerified: '2027-02-01',
    },
  ],
  sources: ['https://ssc.gov.in/'],
  sample: false,
  lastReviewed: '2027-02-01',
};

describe('generateJobIcs', () => {
  it('emits RFC 5545 calendar events for known dates and ranges and skips null dates', () => {
    const ics = generateJobIcs(sampleJob, 'https://sarkari-saaf.pages.dev/jobs/sample-ics-2027');

    expect(ics).toContain('BEGIN:VCALENDAR\r\n');
    expect(ics).toContain('END:VCALENDAR\r\n');
    // Single date has exclusive DTEND = next day
    expect(ics).toContain('DTSTART;VALUE=DATE:20270315\r\n');
    expect(ics).toContain('DTEND;VALUE=DATE:20270316\r\n');
    // Date range 17..20 has exclusive DTEND = 21
    expect(ics).toContain('DTSTART;VALUE=DATE:20270317\r\n');
    expect(ics).toContain('DTEND;VALUE=DATE:20270321\r\n');
    // Null exam date is omitted
    expect(ics).not.toContain('Exam date');
    // Escaped commas/semicolons
    expect(ics.replaceAll('\r\n ', '')).toContain('Sample ICS Recruitment\\, 2027');
    expect(ics.replaceAll('\r\n ', '')).toContain('Sample Board\\; Dept');
  });

  it('folds lines to at most 75 octets', () => {
    const ics = generateJobIcs(sampleJob, 'https://sarkari-saaf.pages.dev/jobs/sample-ics-2027');
    const rawLines = ics.split('\r\n');
    const encoder = new TextEncoder();
    for (const line of rawLines) {
      expect(encoder.encode(line).length).toBeLessThanOrEqual(75);
    }
  });
});
