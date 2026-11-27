import fs from 'node:fs';
import path from 'node:path';
import { parseDocument } from 'yaml';
import { getTodayIST } from '../src/lib/dates.ts';
import { extractJobUrls } from '../src/lib/domains.ts';
import { jobSchema, type JobPosting } from '../src/lib/jobSchema.ts';
import {
  buildLinkCheckReport,
  classifyHttpResponse,
  extractErrorMessage,
  formatMarkdownReport,
  isTlsChainError,
  type LinkCheckResult,
} from '../src/lib/linkCheck.ts';

const REQUEST_TIMEOUT_MS = 15_000;
const MAX_RETRIES = 2; // 3 total attempts
const CONCURRENCY = 2;
const BACKOFF_MS = [1000, 2500] as const;

const REALISTIC_HEADERS: Record<string, string> = {
  'User-Agent':
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
  Accept: 'text/html,application/xhtml+xml,application/pdf;q=0.9,*/*;q=0.8',
  'Accept-Language': 'en-IN,en;q=0.9,hi;q=0.8',
};

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function parseYamlFile(raw: string): unknown {
  const doc = parseDocument(raw, {
    customTags: ['timestamp'],
    merge: true,
    schema: 'core',
  });
  if (doc.errors.length > 0) {
    throw doc.errors[0];
  }
  if (doc.contents === null) {
    return undefined;
  }
  return doc.toJS();
}

async function fetchWithTimeout(
  url: string,
  method: 'HEAD' | 'GET',
): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    return await fetch(url, {
      method,
      headers: REALISTIC_HEADERS,
      redirect: 'follow',
      signal: controller.signal,
    });
  } finally {
    clearTimeout(timer);
  }
}

async function checkSingleUrlOnce(
  url: string,
  allowSampleDomains: boolean,
): Promise<Omit<LinkCheckResult, 'jobId' | 'jobTitle' | 'cycle' | 'field' | 'url' | 'attempts'>> {
  let response: Response | null = null;

  try {
    response = await fetchWithTimeout(url, 'HEAD');
    const shouldFallbackGet =
      response.status === 405 ||
      response.status === 403 ||
      response.status === 400 ||
      response.status === 501;

    if (shouldFallbackGet) {
      await response.body?.cancel().catch(() => {});
      response = await fetchWithTimeout(url, 'GET');
    }
  } catch (headErr) {
    // Some government servers reset HEAD connections; fall back to GET before classifying
    if (isTlsChainError(headErr)) {
      return {
        status: 'blocked/manual-verify',
        detail: `TLS chain error: ${extractErrorMessage(headErr)}`,
      };
    }

    try {
      response = await fetchWithTimeout(url, 'GET');
    } catch (getErr) {
      if (isTlsChainError(getErr)) {
        return {
          status: 'blocked/manual-verify',
          detail: `TLS chain error: ${extractErrorMessage(getErr)}`,
        };
      }
      const msg = extractErrorMessage(getErr);
      const isTimeout =
        (getErr instanceof Error && getErr.name === 'AbortError') ||
        msg.toLowerCase().includes('aborted');
      return {
        status: 'unreachable/timeout',
        detail: isTimeout ? `Timed out after ${REQUEST_TIMEOUT_MS / 1000}s` : msg,
      };
    }
  }

  try {
    await response.body?.cancel().catch(() => {});
  } catch {
    // Ignore body cancellation errors
  }

  const finalUrl = response.url || url;
  const classified = classifyHttpResponse({
    originalUrl: url,
    finalUrl,
    redirected: response.redirected,
    httpStatus: response.status,
    allowSampleDomains,
  });

  return {
    status: classified.status,
    httpStatus: response.status,
    finalUrl: classified.finalUrl,
    redirectOutsideAllowlist: classified.redirectOutsideAllowlist,
    detail: classified.detail,
  };
}

async function checkUrlWithRetries(
  url: string,
  allowSampleDomains: boolean,
): Promise<Omit<LinkCheckResult, 'jobId' | 'jobTitle' | 'cycle' | 'field' | 'url'>> {
  let lastOutcome: Omit<LinkCheckResult, 'jobId' | 'jobTitle' | 'cycle' | 'field' | 'url' | 'attempts'> | null =
    null;

  for (let attempt = 1; attempt <= MAX_RETRIES + 1; attempt += 1) {
    const outcome = await checkSingleUrlOnce(url, allowSampleDomains);
    lastOutcome = outcome;

    const shouldRetry =
      attempt <= MAX_RETRIES &&
      (outcome.status === 'unreachable/timeout' ||
        outcome.status === 'server-error' ||
        outcome.httpStatus === 429);

    if (!shouldRetry) {
      return { ...outcome, attempts: attempt };
    }

    const delayMs = BACKOFF_MS[attempt - 1] ?? 2500;
    await sleep(delayMs);
  }

  return {
    ...(lastOutcome ?? { status: 'unreachable/timeout', detail: 'Unknown failure' }),
    attempts: MAX_RETRIES + 1,
  };
}

function loadTargetJobs(jobsDir: string, includeSamples: boolean, filterId?: string, targetFile?: string): JobPosting[] {
  const files = targetFile
    ? [path.resolve(targetFile)]
    : fs.readdirSync(jobsDir, { withFileTypes: true })
        .filter((e) => e.isFile() && e.name.endsWith('.yaml'))
        .map((e) => path.join(jobsDir, e.name))
        .sort();

  const jobs: JobPosting[] = [];

  for (const filePath of files) {
    const fileName = path.basename(filePath);
    const raw = fs.readFileSync(filePath, 'utf-8');
    const parsed = jobSchema.safeParse(parseYamlFile(raw));
    if (!parsed.success) {
      throw new Error(`Invalid YAML schema in ${fileName}; run \`npm run validate\` first.`);
    }

    const job = parsed.data;
    if (filterId && job.id !== filterId) continue;
    if (job.sample && !includeSamples) continue;
    jobs.push(job);
  }

  return jobs;
}

async function main(): Promise<void> {
  const args = process.argv.slice(2);
  const idFlagIdx = args.indexOf('--id');
  const filterId = idFlagIdx >= 0 ? args[idFlagIdx + 1] : undefined;

  const rootDir = process.cwd();
  const jobsDir = path.join(rootDir, 'src', 'content', 'jobs');
  const reportsDir = path.join(rootDir, 'reports');
  const includeSamples = process.env.PUBLIC_INCLUDE_SAMPLES === 'true';
  const targetFile = process.env.SARKARI_SAAF_LINK_CHECK_FILE;

  const jobs = loadTargetJobs(jobsDir, includeSamples, filterId, targetFile);

  interface WorkItem {
    job: JobPosting;
    field: string;
    url: string;
  }

  const workItems: WorkItem[] = [];
  for (const job of jobs) {
    for (const { field, url } of extractJobUrls(job)) {
      workItems.push({ job, field, url });
    }
  }

  // Deduplicate actual network fetches per (url, allowSampleDomains)
  const uniqueFetchTasks = new Map<string, { url: string; allowSampleDomains: boolean }>();
  for (const item of workItems) {
    const allowSampleDomains = item.job.sample && includeSamples;
    const key = `${allowSampleDomains ? 'sample' : 'prod'}::${item.url}`;
    if (!uniqueFetchTasks.has(key)) {
      uniqueFetchTasks.set(key, { url: item.url, allowSampleDomains });
    }
  }

  const taskEntries = Array.from(uniqueFetchTasks.entries());
  const cachedResults = new Map<
    string,
    Omit<LinkCheckResult, 'jobId' | 'jobTitle' | 'cycle' | 'field' | 'url'>
  >();

  let cursor = 0;
  async function worker(): Promise<void> {
    while (cursor < taskEntries.length) {
      const idx = cursor;
      cursor += 1;
      const [key, task] = taskEntries[idx];
      const res = await checkUrlWithRetries(task.url, task.allowSampleDomains);
      cachedResults.set(key, res);
    }
  }

  const workerCount = Math.min(CONCURRENCY, Math.max(1, taskEntries.length));
  await Promise.all(Array.from({ length: workerCount }, () => worker()));

  const results: LinkCheckResult[] = workItems.map((item) => {
    const allowSampleDomains = item.job.sample && includeSamples;
    const key = `${allowSampleDomains ? 'sample' : 'prod'}::${item.url}`;
    const outcome = cachedResults.get(key) ?? {
      status: 'unreachable/timeout' as const,
      attempts: 1,
      detail: 'Missing cached outcome',
    };

    return {
      jobId: item.job.id,
      jobTitle: item.job.title,
      cycle: item.job.cycle,
      field: item.field,
      url: item.url,
      ...outcome,
    };
  });

  const report = buildLinkCheckReport({
    results,
    generatedAtUtc: new Date().toISOString(),
    generatedDateIst: getTodayIST(),
    includeSamples,
  });

  fs.mkdirSync(reportsDir, { recursive: true });
  const mdPath = path.join(reportsDir, 'link-check.md');
  const jsonPath = path.join(reportsDir, 'link-check.json');

  fs.writeFileSync(mdPath, formatMarkdownReport(report), 'utf-8');
  fs.writeFileSync(jsonPath, `${JSON.stringify(report, null, 2)}\n`, 'utf-8');

  console.log(
    `Link check complete: ${report.totals.totalUrls} URL(s) across ${jobs.length} job(s). ` +
      `ok=${report.totals.ok}, redirected=${report.totals.redirected}, ` +
      `blocked/manual-verify=${report.totals['blocked/manual-verify']}, ` +
      `server-error=${report.totals['server-error']}, ` +
      `unreachable/timeout=${report.totals['unreachable/timeout']}, ` +
      `not-found=${report.totals['not-found']}, fatal=${report.totals.fatalCount}.`,
  );
  console.log(`Reports written to ${path.relative(rootDir, mdPath)} and ${path.relative(rootDir, jsonPath)}.`);

  if (report.hasFatalErrors) {
    console.error('Fatal link errors found (404/410 or off-allowlist redirect). Exiting non-zero.');
    process.exit(1);
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
