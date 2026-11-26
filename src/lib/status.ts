import { daysSinceIso, diffDaysIST, getTodayIST } from './dates.ts';
import type { ComputedJobStatus, JobPosting } from './jobSchema.ts';

export type LinkStage = JobPosting['links'][number]['stage'];

export interface QuickActionLink {
  label: string;
  stage: LinkStage;
  url: string;
  hostname: string;
  lastVerified: string;
  verifiedDaysAgo: number;
  isStale: boolean;
  note?: string;
}

export interface DeadlineSummary {
  applicationStart: string | null;
  applicationEnd: string | null;
  applicationEndTime?: string;
  daysUntilDeadline: number | null;
  correctionStart: string | null;
  correctionEnd: string | null;
  isCorrectionActive: boolean;
  examDate: string | null;
  resultDate: string | null;
}

function getEventStartDate(
  item: JobPosting['importantDates'][number] | undefined,
): string | null {
  if (!item) return null;
  return item.date ?? item.start ?? null;
}

function getEventEndDate(
  item: JobPosting['importantDates'][number] | undefined,
): string | null {
  if (!item) return null;
  return item.end ?? item.date ?? item.start ?? null;
}

/**
 * Computes the effective job status in `Asia/Kolkata` when `status === 'auto'`,
 * or returns the explicit override status.
 */
export function computeJobStatus(
  job: Pick<JobPosting, 'status' | 'importantDates'>,
  todayIst: string = getTodayIST(),
): ComputedJobStatus {
  if (job.status !== 'auto') {
    return job.status;
  }

  const resultItem = job.importantDates.find((d) => d.type === 'result');
  const resultDate = getEventStartDate(resultItem);
  if (resultDate && resultDate <= todayIst) {
    return 'result-out';
  }

  const appStart = getEventStartDate(
    job.importantDates.find((d) => d.type === 'application-start'),
  );
  const appEnd = getEventEndDate(
    job.importantDates.find((d) => d.type === 'application-end'),
  );

  if (appStart && todayIst < appStart) {
    return 'upcoming';
  }

  if (appEnd) {
    const daysLeft = diffDaysIST(todayIst, appEnd);
    if (daysLeft < 0) {
      return 'closed';
    }
    if (daysLeft <= 7) {
      return 'closing-soon';
    }
    return 'open';
  }

  if (appStart && todayIst >= appStart) {
    return 'open';
  }

  return 'upcoming';
}

/**
 * Extracts key lifecycle dates and countdowns relative to `todayIst`.
 */
export function getDeadlineSummary(
  job: Pick<JobPosting, 'importantDates'>,
  todayIst: string = getTodayIST(),
): DeadlineSummary {
  const appStartItem = job.importantDates.find((d) => d.type === 'application-start');
  const appEndItem = job.importantDates.find((d) => d.type === 'application-end');
  const correctionItem = job.importantDates.find((d) => d.type === 'correction');
  const examItem = job.importantDates.find((d) => d.type === 'exam');
  const resultItem = job.importantDates.find((d) => d.type === 'result');

  const applicationStart = getEventStartDate(appStartItem);
  const applicationEnd = getEventEndDate(appEndItem);
  const correctionStart = correctionItem?.start ?? correctionItem?.date ?? null;
  const correctionEnd = correctionItem?.end ?? correctionItem?.date ?? null;

  const isCorrectionActive = Boolean(
    correctionStart &&
      correctionEnd &&
      todayIst >= correctionStart &&
      todayIst <= correctionEnd,
  );

  const daysUntilDeadline = applicationEnd
    ? diffDaysIST(todayIst, applicationEnd)
    : null;

  return {
    applicationStart,
    applicationEnd,
    applicationEndTime: appEndItem?.time,
    daysUntilDeadline,
    correctionStart,
    correctionEnd,
    isCorrectionActive,
    examDate: getEventStartDate(examItem),
    resultDate: getEventStartDate(resultItem),
  };
}

export function extractHostname(url: string): string {
  try {
    return new URL(url).hostname;
  } catch {
    return url;
  }
}

export function isLinkStale(lastVerified: string, todayIst: string = getTodayIST()): boolean {
  return daysSinceIso(lastVerified, todayIst) > 14;
}

/**
 * Selects up to 3 currently relevant links for the Quick Actions panel based on
 * today's IST date, active windows (e.g. correction), and computed status.
 */
export function getQuickActionLinks(
  job: Pick<JobPosting, 'status' | 'importantDates' | 'links'>,
  todayIst: string = getTodayIST(),
): QuickActionLink[] {
  const status = computeJobStatus(job, todayIst);
  const summary = getDeadlineSummary(job, todayIst);

  const admitCardItem = job.importantDates.find((d) => d.type === 'admit-card');
  const admitCardDate = getEventStartDate(admitCardItem);
  const answerKeyItem = job.importantDates.find((d) => d.type === 'answer-key');
  const answerKeyDate = getEventStartDate(answerKeyItem);

  let priorityStages: LinkStage[];

  if (status === 'result-out') {
    priorityStages = ['result', 'answer-key', 'notification'];
  } else if (summary.isCorrectionActive) {
    priorityStages = ['correction', 'login', 'notification'];
  } else if (status === 'open' || status === 'closing-soon') {
    priorityStages = ['apply', 'login', 'notification'];
  } else if (status === 'upcoming') {
    priorityStages = ['notification', 'syllabus', 'apply'];
  } else {
    // Closed: surface post-application links if available/active
    priorityStages = [];
    if (summary.resultDate && summary.resultDate <= todayIst) {
      priorityStages.push('result');
    }
    if (answerKeyDate && answerKeyDate <= todayIst) {
      priorityStages.push('answer-key');
    }
    if (admitCardDate && admitCardDate <= todayIst) {
      priorityStages.push('admit-card');
    }
    priorityStages.push('result', 'answer-key', 'admit-card', 'correction', 'login', 'notification');
  }

  const chosen: JobPosting['links'][number][] = [];
  const seenUrls = new Set<string>();

  for (const stage of priorityStages) {
    for (const link of job.links) {
      if (link.stage === stage && !seenUrls.has(`${link.stage}:${link.url}`)) {
        chosen.push(link);
        seenUrls.add(`${link.stage}:${link.url}`);
      }
    }
    if (chosen.length >= 3) break;
  }

  if (chosen.length === 0) {
    for (const link of job.links.slice(0, 2)) {
      chosen.push(link);
    }
  }

  return chosen.slice(0, 3).map((link) => {
    const verifiedDaysAgo = daysSinceIso(link.lastVerified, todayIst);
    return {
      label: link.label,
      stage: link.stage,
      url: link.url,
      hostname: extractHostname(link.url),
      lastVerified: link.lastVerified,
      verifiedDaysAgo,
      isStale: verifiedDaysAgo > 14,
      note: link.note,
    };
  });
}
