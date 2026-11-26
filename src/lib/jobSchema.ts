import { z } from 'zod';
import { isValidIsoDateString } from './dates.ts';

/**
 * Astro parses unquoted YAML dates (`2027-02-10`) into UTC midnight `Date` instances
 * via `yaml`'s `timestamp` custom tag, while quoted dates stay strings.
 * Normalize both into canonical `YYYY-MM-DD` strings.
 */
export const isoDateSchema = z
  .union([z.date(), z.string()])
  .transform((val, ctx): string => {
    if (val instanceof Date) {
      if (Number.isNaN(val.getTime())) {
        ctx.addIssue({ code: 'custom', message: 'Invalid date value' });
        return z.NEVER;
      }
      return val.toISOString().slice(0, 10);
    }

    const trimmed = val.trim();
    if (!isValidIsoDateString(trimmed)) {
      ctx.addIssue({
        code: 'custom',
        message: `Expected valid YYYY-MM-DD date, received "${val}"`,
      });
      return z.NEVER;
    }
    return trimmed;
  });

export const nullableIsoDateSchema = isoDateSchema.nullable();

export const jobStatusSchema = z.enum([
  'auto',
  'upcoming',
  'open',
  'closing-soon',
  'closed',
  'result-out',
]);

export const dateEventTypeSchema = z.enum([
  'notification',
  'application-start',
  'application-end',
  'fee-end',
  'correction',
  'admit-card',
  'exam',
  'answer-key',
  'result',
  'other',
]);

export const linkStageSchema = z.enum([
  'notification',
  'apply',
  'login',
  'correction',
  'admit-card',
  'answer-key',
  'result',
  'syllabus',
  'other',
]);

export const importantDateSchema = z.object({
  label: z.string().min(1),
  type: dateEventTypeSchema,
  date: nullableIsoDateSchema.optional(),
  start: nullableIsoDateSchema.optional(),
  end: nullableIsoDateSchema.optional(),
  time: z.string().min(1).optional(),
  note: z.string().min(1).optional(),
});

export const jobLinkSchema = z.object({
  label: z.string().min(1),
  stage: linkStageSchema,
  url: z.string().url(),
  lastVerified: isoDateSchema,
  note: z.string().min(1).optional(),
});

export const feeItemSchema = z.object({
  category: z.string().min(1),
  amount: z.number().nonnegative().nullable(),
  note: z.string().min(1).optional(),
});

export const postOverrideSchema = z.object({
  post: z.string().min(1),
  ageMin: z.number().nonnegative().nullable().optional(),
  ageMax: z.number().nonnegative().nullable().optional(),
  dobMin: nullableIsoDateSchema.optional(),
  dobMax: nullableIsoDateSchema.optional(),
  education: z.string().min(1).optional(),
  vacancies: z.number().int().nonnegative().nullable().optional(),
});

export const eligibilitySchema = z.object({
  ageMin: z.number().nonnegative().nullable().optional(),
  ageMax: z.number().nonnegative().nullable().optional(),
  ageAsOn: nullableIsoDateSchema.optional(),
  dobMin: nullableIsoDateSchema.optional(),
  dobMax: nullableIsoDateSchema.optional(),
  ageRelaxation: z
    .array(
      z.object({
        category: z.string().min(1),
        years: z.number().nonnegative(),
      }),
    )
    .optional(),
  education: z.string().min(1).optional(),
  nationality: z.string().min(1).optional(),
  physicalStandards: z
    .array(
      z.object({
        item: z.string().min(1),
        value: z.string().min(1),
      }),
    )
    .optional(),
  otherRequirements: z.array(z.string().min(1)).optional(),
  postOverrides: z.array(postOverrideSchema).optional(),
});

export const examPatternSchema = z.object({
  sections: z
    .array(
      z.object({
        section: z.string().min(1),
        questions: z.number().int().nonnegative().optional(),
        marks: z.number().nonnegative().optional(),
        duration: z.string().min(1).optional(),
      }),
    )
    .optional(),
  duration: z.string().min(1).optional(),
  negativeMarking: z.string().min(1).optional(),
  totalMarks: z.number().nonnegative().optional(),
  totalQuestions: z.number().int().nonnegative().optional(),
  mode: z.string().min(1).optional(),
});

export const syllabusSubjectSchema = z.object({
  subject: z.string().min(1),
  topics: z.array(z.string().min(1)).min(1),
});

export const uploadSpecSchema = z.object({
  item: z.string().min(1),
  format: z.string().min(1),
  size: z.string().min(1),
  dimensions: z.string().min(1).optional(),
  note: z.string().min(1).optional(),
});

export const jobSchema = z.object({
  id: z
    .string()
    .min(1)
    .regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/, 'id must be lowercase kebab-case'),
  title: z.string().min(1),
  shortTitle: z.string().min(1),
  cycle: z.string().min(1),
  organization: z.string().min(1),
  department: z.string().min(1),
  category: z.array(z.string().min(1)).min(1),
  state: z.string().min(1),
  qualification: z.array(z.string().min(1)).min(1),
  vacancies: z.number().int().nonnegative().nullable().optional(),
  vacancyBreakdown: z
    .array(
      z.object({
        post: z.string().min(1),
        count: z.number().int().nonnegative().nullable(),
      }),
    )
    .optional(),
  status: jobStatusSchema.default('auto'),
  summary: z.string().min(1),
  summary_hi: z.string().min(1).optional(),
  importantDates: z.array(importantDateSchema).min(1),
  links: z.array(jobLinkSchema).min(1),
  fees: z.array(feeItemSchema).optional(),
  paymentModes: z.array(z.string().min(1)).optional(),
  eligibility: eligibilitySchema.optional(),
  selectionProcess: z.array(z.string().min(1)).optional(),
  examPattern: examPatternSchema.optional(),
  syllabus: z.array(syllabusSubjectSchema).optional(),
  syllabusPdf: z.string().url().nullable().optional(),
  documentsChecklist: z.array(z.string().min(1)).optional(),
  uploadSpecs: z.array(uploadSpecSchema).optional(),
  commonMistakes: z.array(z.string().min(1)).optional(),
  commonMistakes_hi: z.array(z.string().min(1)).optional(),
  helpline: z
    .object({
      phone: z.string().min(1).optional(),
      email: z.string().min(1).optional(),
      hours: z.string().min(1).optional(),
    })
    .optional(),
  faqs: z
    .array(
      z.object({
        q: z.string().min(1),
        a: z.string().min(1),
      }),
    )
    .optional(),
  relatedCycles: z.array(z.string().min(1)).optional(),
  updates: z
    .array(
      z.object({
        date: isoDateSchema,
        text: z.string().min(1),
      }),
    )
    .optional(),
  sources: z.array(z.string().url()).min(1),
  sample: z.boolean().default(false),
  lastReviewed: isoDateSchema,
});

export type JobPosting = z.infer<typeof jobSchema>;
export type ComputedJobStatus = 'upcoming' | 'open' | 'closing-soon' | 'closed' | 'result-out';
