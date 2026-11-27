import fs from 'node:fs';
import path from 'node:path';
import { parseDocument } from 'yaml';
import { extractJobUrls, isAllowedUrl } from '../src/lib/domains.ts';
import { jobSchema, type JobPosting } from '../src/lib/jobSchema.ts';

interface ValidationError {
  file: string;
  message: string;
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

function checkDateOrdering(file: string, job: JobPosting, errors: ValidationError[]): void {
  for (const [idx, item] of job.importantDates.entries()) {
    if (item.start && item.end && item.end < item.start) {
      errors.push({
        file,
        message: `importantDates[${idx}] ("${item.label}"): end date (${item.end}) is before start date (${item.start})`,
      });
    }
  }

  const findSingleDate = (type: JobPosting['importantDates'][number]['type']): string | null => {
    const match = job.importantDates.find((d) => d.type === type);
    return match?.date ?? match?.start ?? null;
  };

  const notificationDate = findSingleDate('notification');
  const appStart = findSingleDate('application-start');
  const appEndItem = job.importantDates.find((d) => d.type === 'application-end');
  const appEnd = appEndItem?.date ?? appEndItem?.end ?? null;
  const feeEnd = findSingleDate('fee-end');
  const examDate = findSingleDate('exam');
  const resultDate = findSingleDate('result');

  if (notificationDate && appStart && appStart < notificationDate) {
    errors.push({
      file,
      message: `application-start (${appStart}) is before notification (${notificationDate})`,
    });
  }

  if (appStart && appEnd && appEnd < appStart) {
    errors.push({
      file,
      message: `application-end (${appEnd}) is before application-start (${appStart})`,
    });
  }

  if (appStart && feeEnd && feeEnd < appStart) {
    errors.push({
      file,
      message: `fee-end (${feeEnd}) is before application-start (${appStart})`,
    });
  }

  if (appEnd && examDate && examDate < appEnd) {
    errors.push({
      file,
      message: `exam date (${examDate}) is before application-end (${appEnd})`,
    });
  }

  if (examDate && resultDate && resultDate < examDate) {
    errors.push({
      file,
      message: `result date (${resultDate}) is before exam date (${examDate})`,
    });
  }

  if (job.eligibility) {
    const { ageMin, ageMax, dobMin, dobMax, postOverrides } = job.eligibility;
    if (ageMin != null && ageMax != null && ageMax < ageMin) {
      errors.push({
        file,
        message: `eligibility.ageMax (${ageMax}) is less than ageMin (${ageMin})`,
      });
    }
    if (dobMin && dobMax && dobMax < dobMin) {
      errors.push({
        file,
        message: `eligibility.dobMax (${dobMax}) is before dobMin (${dobMin})`,
      });
    }
    for (const [idx, override] of (postOverrides ?? []).entries()) {
      if (
        override.ageMin != null &&
        override.ageMax != null &&
        override.ageMax < override.ageMin
      ) {
        errors.push({
          file,
          message: `eligibility.postOverrides[${idx}] ("${override.post}"): ageMax (${override.ageMax}) is less than ageMin (${override.ageMin})`,
        });
      }
      if (override.dobMin && override.dobMax && override.dobMax < override.dobMin) {
        errors.push({
          file,
          message: `eligibility.postOverrides[${idx}] ("${override.post}"): dobMax (${override.dobMax}) is before dobMin (${override.dobMin})`,
        });
      }
    }
  }
}

function main(): void {
  const rootDir = process.cwd();
  const jobsDir = path.join(rootDir, 'src', 'content', 'jobs');
  const includeSamples = process.env.PUBLIC_INCLUDE_SAMPLES === 'true';
  const draftFile = process.env.SARKARI_SAAF_VALIDATE_FILE;

  if (!fs.existsSync(jobsDir)) {
    console.error(`Jobs directory not found: ${jobsDir}`);
    process.exit(1);
  }

  const allEntries = fs.readdirSync(jobsDir, { withFileTypes: true });
  const badExt = draftFile ? [] : allEntries.filter((e) => e.isFile() && e.name.endsWith('.yml'));
  const yamlFiles = draftFile
    ? [path.resolve(draftFile)]
    : allEntries.filter((e) => e.isFile() && e.name.endsWith('.yaml')).map((e) => e.name).sort();

  const errors: ValidationError[] = [];

  for (const file of badExt) {
    errors.push({
      file: file.name,
      message: 'Use ".yaml" extension instead of ".yml" so Astro Content Loader picks up the file.',
    });
  }

  const parsedJobs = new Map<string, { file: string; data: JobPosting }>();
  const seenIds = new Set<string>();

  for (const fileName of yamlFiles) {
    const filePath = draftFile ? fileName : path.join(jobsDir, fileName);
    const displayName = path.basename(fileName);
    const expectedId = displayName.replace(/\.yaml$/, '');
    const raw = fs.readFileSync(filePath, 'utf-8');

    let parsedRaw: unknown;
    try {
      parsedRaw = parseYamlFile(raw);
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      errors.push({ file: displayName, message: `YAML parse error: ${msg}` });
      continue;
    }

    const result = jobSchema.safeParse(parsedRaw);
    if (!result.success) {
      for (const issue of result.error.issues) {
        const pathStr = issue.path.length > 0 ? issue.path.join('.') : '<root>';
        errors.push({
          file: displayName,
          message: `Schema error at "${pathStr}": ${issue.message}`,
        });
      }
      continue;
    }

    const job = result.data;

    if (job.id !== expectedId) {
      errors.push({
        file: displayName,
        message: `Field "id" ("${job.id}") does not match filename ("${expectedId}")`,
      });
    }

    if (seenIds.has(job.id)) {
      errors.push({
        file: displayName,
        message: `Duplicate job id "${job.id}"`,
      });
    } else {
      seenIds.add(job.id);
    }

    checkDateOrdering(displayName, job, errors);

    // Domain allowlist checks:
    // - Production postings (`sample: false`) NEVER allow `example.gov.in`.
    // - Sample postings (`sample: true`) are only built/domain-checked in sample mode;
    //   when `PUBLIC_INCLUDE_SAMPLES=true`, `example.gov.in` is allowed for `sample: true` entries only.
    if (!job.sample || includeSamples) {
      const allowSampleDomains = job.sample && includeSamples;
      for (const { field, url } of extractJobUrls(job)) {
        const check = isAllowedUrl(url, { allowSampleDomains });
        if (!check.allowed) {
          errors.push({
            file: displayName,
            message: `Disallowed URL in ${field}: "${url}" (${check.reason})`,
          });
        }
      }
    }

    parsedJobs.set(job.id, { file: displayName, data: job });
  }

  // Verify relatedCycles references
  if (!draftFile) {
    for (const [id, { file, data }] of parsedJobs.entries()) {
      for (const relatedId of data.relatedCycles ?? []) {
        if (relatedId === id) {
          errors.push({
            file,
            message: `relatedCycles cannot reference itself ("${relatedId}")`,
          });
        } else if (!parsedJobs.has(relatedId)) {
          errors.push({
            file,
            message: `relatedCycles references missing posting "${relatedId}"`,
          });
        }
      }
    }
  }

  if (errors.length > 0) {
    console.error(`\nValidation failed with ${errors.length} error(s):\n`);
    for (const err of errors) {
      console.error(`  - [${err.file}] ${err.message}`);
    }
    console.error('');
    process.exit(1);
  }

  const totalCount = parsedJobs.size;
  const sampleCount = [...parsedJobs.values()].filter((j) => j.data.sample).length;
  const prodCount = totalCount - sampleCount;

  if (includeSamples) {
    console.log(
      `Validated ${totalCount} job file(s) (${prodCount} production, ${sampleCount} sample; sample mode ON).`,
    );
  } else {
    console.log(
      `Validated ${totalCount} job file(s) schema & dates (${prodCount} production domain-checked; ${sampleCount} sample excluded from production build).`,
    );
  }
}

main();
