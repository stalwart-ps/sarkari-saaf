import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { jobSchema } from './lib/jobSchema';

const jobs = defineCollection({
  loader: glob({ pattern: '**/*.yaml', base: './src/content/jobs' }),
  schema: jobSchema,
});

export const collections = { jobs };
