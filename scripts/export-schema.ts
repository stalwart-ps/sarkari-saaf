import fs from 'node:fs';
import path from 'node:path';
import { z } from 'zod';
import { jobSchema } from '../src/lib/jobSchema.ts';

const outputPath = path.resolve('shared/job.schema.json');
const schema = z.toJSONSchema(jobSchema, { io: 'input', unrepresentable: 'any' });
fs.mkdirSync(path.dirname(outputPath), { recursive: true });
fs.writeFileSync(outputPath, `${JSON.stringify(schema, null, 2)}\n`, 'utf8');
console.log(`Exported website job schema to ${path.relative(process.cwd(), outputPath)}`);
