import { getCollection, type CollectionEntry } from 'astro:content';
import { getTodayIST } from './dates';
import { extractJobUrls, isAllowedUrl } from './domains';
import type { ComputedJobStatus, JobPosting } from './jobSchema';
import { computeJobStatus, getDeadlineSummary, type DeadlineSummary } from './status';

export type JobEntry = CollectionEntry<'jobs'>;

export interface EnrichedJob {
  entry: JobEntry;
  status: ComputedJobStatus;
  deadline: DeadlineSummary;
  isClosingSoon: boolean;
}

export interface DepartmentSummary {
  slug: string;
  label: string;
  count: number;
}

export const CANONICAL_DEPARTMENTS: ReadonlyArray<{ slug: string; label: string }> = [
  { slug: 'defence', label: 'Defence' },
  { slug: 'railway', label: 'Railway' },
  { slug: 'ssc', label: 'SSC' },
  { slug: 'banking', label: 'Banking' },
  { slug: 'police', label: 'Police' },
  { slug: 'teaching', label: 'Teaching' },
  { slug: 'psc', label: 'PSC' },
  { slug: 'psu', label: 'PSU' },
  { slug: 'state', label: 'State jobs' },
];

export const STATUS_DISPLAY_ORDER: readonly ComputedJobStatus[] = [
  'closing-soon',
  'open',
  'upcoming',
  'result-out',
  'closed',
];

export function slugifyValue(value: string): string {
  return value
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

export function isSampleModeEnabled(): boolean {
  return import.meta.env.DEV || import.meta.env.PUBLIC_INCLUDE_SAMPLES === 'true';
}

/**
 * Loads job entries for the current environment, enforcing the official-domain
 * allowlist at build/render time so disallowed URLs fail loudly even if
 * `astro build` is invoked directly.
 */
export async function getActiveJobs(): Promise<JobEntry[]> {
  const includeSamples = isSampleModeEnabled();
  const entries = await getCollection('jobs');

  const visible = entries.filter((entry) => includeSamples || !entry.data.sample);

  for (const entry of visible) {
    const allowSampleDomains = entry.data.sample && includeSamples;
    for (const { field, url } of extractJobUrls(entry.data)) {
      const check = isAllowedUrl(url, { allowSampleDomains });
      if (!check.allowed) {
        throw new Error(
          `[allowedDomains] File "${entry.id}.yaml" has disallowed URL in ${field}: "${url}" (${check.reason})`,
        );
      }
    }
  }

  return visible;
}

/**
 * Resolves `relatedCycles` IDs against currently visible job entries.
 */
export function getRelatedCycleJobs(
  jobId: string,
  relatedCycles: string[] | undefined,
  allJobs: JobEntry[],
): JobEntry[] {
  if (!relatedCycles || relatedCycles.length === 0) return [];
  const byId = new Map(allJobs.map((entry) => [entry.id, entry]));
  const result: JobEntry[] = [];
  for (const relatedId of relatedCycles) {
    if (relatedId === jobId) continue;
    const match = byId.get(relatedId);
    if (match) result.push(match);
  }
  return result;
}

/**
 * Enriches active jobs with computed status and deadline metadata, sorted by
 * lifecycle urgency and soonest deadline.
 */
export function enrichJobs(
  jobs: JobEntry[],
  todayIst: string = getTodayIST(),
): EnrichedJob[] {
  const statusRank = new Map(STATUS_DISPLAY_ORDER.map((s, idx) => [s, idx]));

  return jobs
    .map((entry) => {
      const status = computeJobStatus(entry.data, todayIst);
      const deadline = getDeadlineSummary(entry.data, todayIst);
      const isClosingSoon =
        status === 'closing-soon' ||
        (deadline.daysUntilDeadline !== null &&
          deadline.daysUntilDeadline >= 0 &&
          deadline.daysUntilDeadline <= 7 &&
          status !== 'closed' &&
          status !== 'result-out');

      return { entry, status, deadline, isClosingSoon };
    })
    .sort((a, b) => {
      const rankDiff = (statusRank.get(a.status) ?? 99) - (statusRank.get(b.status) ?? 99);
      if (rankDiff !== 0) return rankDiff;

      const aEnd = a.deadline.applicationEnd;
      const bEnd = b.deadline.applicationEnd;
      if (aEnd && bEnd && aEnd !== bEnd) {
        return aEnd.localeCompare(bEnd);
      }
      if (aEnd && !bEnd) return -1;
      if (!aEnd && bEnd) return 1;

      return b.entry.data.lastReviewed.localeCompare(a.entry.data.lastReviewed);
    });
}

export function getClosingSoonJobs(enriched: EnrichedJob[]): EnrichedJob[] {
  return enriched
    .filter((item) => item.isClosingSoon)
    .sort((a, b) => {
      const aDays = a.deadline.daysUntilDeadline ?? 999;
      const bDays = b.deadline.daysUntilDeadline ?? 999;
      if (aDays !== bDays) return aDays - bDays;
      return a.entry.data.shortTitle.localeCompare(b.entry.data.shortTitle);
    });
}

export function matchesDepartmentSlug(job: JobPosting, slug: string): boolean {
  if (slugifyValue(job.department) === slug) return true;
  if (job.category.some((cat) => slugifyValue(cat) === slug)) return true;
  if (slug === 'state' && job.state.trim().toLowerCase() !== 'all india') return true;
  return false;
}

/**
 * Returns canonical departments plus any extra department values present in active jobs,
 * with live posting counts matching `/department/[slug]`.
 */
export function getDepartmentCatalog(jobs: JobEntry[]): DepartmentSummary[] {
  const seen = new Map<string, string>();
  for (const dept of CANONICAL_DEPARTMENTS) {
    seen.set(dept.slug, dept.label);
  }
  for (const job of jobs) {
    const slug = slugifyValue(job.data.department);
    if (slug && !seen.has(slug)) {
      seen.set(slug, job.data.department);
    }
  }

  return Array.from(seen.entries()).map(([slug, label]) => ({
    slug,
    label,
    count: jobs.filter((job) => matchesDepartmentSlug(job.data, slug)).length,
  }));
}

export function getFilterChoices(jobs: JobEntry[]) {
  const departments = getDepartmentCatalog(jobs);
  const qualifications = new Set<string>();
  const states = new Set<string>();

  for (const job of jobs) {
    for (const q of job.data.qualification) {
      qualifications.add(q);
    }
    states.add(job.data.state);
  }

  const orderedQuals = ['8th', '10th', '12th', 'ITI', 'Diploma', 'Graduate', 'Postgraduate'];
  const sortedQualifications = Array.from(qualifications).sort((a, b) => {
    const ia = orderedQuals.indexOf(a);
    const ib = orderedQuals.indexOf(b);
    if (ia >= 0 && ib >= 0) return ia - ib;
    if (ia >= 0) return -1;
    if (ib >= 0) return 1;
    return a.localeCompare(b);
  });

  const sortedStates = Array.from(states).sort((a, b) => {
    if (a === 'All India') return -1;
    if (b === 'All India') return 1;
    return a.localeCompare(b);
  });

  return {
    departments,
    qualifications: sortedQualifications,
    states: sortedStates,
  };
}
