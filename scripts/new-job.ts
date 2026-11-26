import fs from 'node:fs';
import path from 'node:path';
import { getTodayIST } from '../src/lib/dates.ts';

const ID_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

function main(): void {
  const args = process.argv.slice(2).filter((arg) => arg !== '--');
  const jobId = args[0]?.trim();

  if (!jobId) {
    console.error('Usage: npm run new-job -- <job-id>');
    console.error('Example: npm run new-job -- ssc-cgl-2027');
    process.exit(1);
  }

  if (!ID_RE.test(jobId)) {
    console.error(
      `Invalid job id "${jobId}". Use lowercase letters, digits, and hyphens only (e.g. ssc-cgl-2027).`,
    );
    process.exit(1);
  }

  const rootDir = process.cwd();
  const templatePath = path.join(rootDir, 'templates', 'job.template.yaml');
  const jobsDir = path.join(rootDir, 'src', 'content', 'jobs');
  const targetPath = path.join(jobsDir, `${jobId}.yaml`);

  if (!fs.existsSync(templatePath)) {
    console.error(`Template not found at ${templatePath}`);
    process.exit(1);
  }

  if (fs.existsSync(targetPath)) {
    console.error(`Job file already exists: ${targetPath}`);
    process.exit(1);
  }

  fs.mkdirSync(jobsDir, { recursive: true });

  const todayIst = getTodayIST();
  const template = fs.readFileSync(templatePath, 'utf-8');
  const content = template
    .replaceAll('__JOB_ID__', jobId)
    .replaceAll('__TODAY_IST__', todayIst);

  fs.writeFileSync(targetPath, content, 'utf-8');
  console.log(`Created ${path.relative(rootDir, targetPath)}`);
  console.log('Next: fill in the official details and run `npm run validate`.');
}

main();
