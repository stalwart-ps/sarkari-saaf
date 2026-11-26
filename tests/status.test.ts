import { describe, expect, it } from 'vitest';
import type { JobPosting } from '../src/lib/jobSchema.ts';
import { computeJobStatus, getDeadlineSummary, getQuickActionLinks } from '../src/lib/status.ts';

function makeJob(overrides: Partial<JobPosting> = {}): JobPosting {
  return {
    id: 'sample-test-2027',
    title: 'Sample Test 2027',
    shortTitle: 'Sample Test 2027',
    cycle: '2027',
    organization: 'Sample Portal',
    department: 'SSC',
    category: ['ssc'],
    state: 'All India',
    qualification: ['Graduate'],
    status: 'auto',
    summary: 'Summary',
    importantDates: [
      { label: 'Notification', type: 'notification', date: '2026-11-01' },
      { label: 'Start', type: 'application-start', date: '2026-11-10' },
      { label: 'End', type: 'application-end', date: '2026-12-05' },
      { label: 'Correction', type: 'correction', start: '2026-12-07', end: '2026-12-10' },
      { label: 'Exam', type: 'exam', date: '2027-01-20' },
      { label: 'Result', type: 'result', date: '2027-03-01' },
    ],
    links: [
      {
        label: 'Notification PDF',
        stage: 'notification',
        url: 'https://ssc.gov.in/notif.pdf',
        lastVerified: '2026-11-25',
      },
      {
        label: 'Apply online',
        stage: 'apply',
        url: 'https://ssc.gov.in/apply',
        lastVerified: '2026-11-25',
      },
      {
        label: 'Correction window',
        stage: 'correction',
        url: 'https://ssc.gov.in/correct',
        lastVerified: '2026-11-25',
      },
      {
        label: 'Final Result',
        stage: 'result',
        url: 'https://ssc.gov.in/result',
        lastVerified: '2026-11-25',
      },
    ],
    sources: ['https://ssc.gov.in/'],
    sample: false,
    lastReviewed: '2026-11-25',
    ...overrides,
  };
}

describe('computeJobStatus', () => {
  it('computes upcoming, open, closing-soon, closed, and result-out from IST dates', () => {
    const job = makeJob();

    expect(computeJobStatus(job, '2026-11-05')).toBe('upcoming');
    expect(computeJobStatus(job, '2026-11-15')).toBe('open');
    expect(computeJobStatus(job, '2026-11-28')).toBe('closing-soon'); // 7 days left
    expect(computeJobStatus(job, '2026-12-05')).toBe('closing-soon'); // 0 days left (closes today)
    expect(computeJobStatus(job, '2026-12-06')).toBe('closed');
    expect(computeJobStatus(job, '2027-03-01')).toBe('result-out');
  });

  it('respects explicit status overrides', () => {
    const job = makeJob({ status: 'open' });
    expect(computeJobStatus(job, '2027-04-01')).toBe('open');
  });

  it('prioritizes correction links during active correction window and apply links when open', () => {
    const job = makeJob();
    const openLinks = getQuickActionLinks(job, '2026-11-20');
    expect(openLinks[0]?.stage).toBe('apply');

    const summaryDuringCorrection = getDeadlineSummary(job, '2026-12-08');
    expect(summaryDuringCorrection.isCorrectionActive).toBe(true);

    const correctionLinks = getQuickActionLinks(job, '2026-12-08');
    expect(correctionLinks[0]?.stage).toBe('correction');
  });
});
