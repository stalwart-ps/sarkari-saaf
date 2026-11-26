# Content Guide — Adding & Verifying a Job Posting

Every recruitment **cycle/year** has its own YAML file in `src/content/jobs/`. Never combine two years (for example 2026 and 2027) in the same file.

## 1. Scaffold a New Posting

Run:

```bash
npm run new-job -- <job-id>
```

Example:

```bash
npm run new-job -- ssc-cgl-2027
```

This creates `src/content/jobs/ssc-cgl-2027.yaml` from [templates/job.template.yaml](templates/job.template.yaml) with `id` and `lastReviewed` prefilled in `Asia/Kolkata` (IST).

- Keep `id` identical to the filename without `.yaml` (lowercase kebab-case).
- Set `sample: false` for real postings. (`sample: true` entries are excluded from production builds.)

## 2. Fill Verified Official Details

1. **Dates (`importantDates`)**
   - Use `YYYY-MM-DD` dates in IST, or `null` if not announced yet (renders as `Not announced yet`).
   - Use `start` and `end` for date windows like `correction`.
   - Add `time: "17:00 IST"` when applications close before midnight.
   - Set `status: auto` so status updates automatically from dates, or override explicitly (`upcoming`, `open`, `closing-soon`, `closed`, `result-out`) when needed.
2. **Official Links (`links`)**
   - Every URL in `links[].url`, `syllabusPdf`, and `sources[]` must match [src/config/allowedDomains.ts](src/config/allowedDomains.ts) (`.gov.in`, `.nic.in`, or explicit official domains).
   - If a new legitimate official recruitment domain is needed, add it to `ALLOWED_EXPLICIT_DOMAINS` in `src/config/allowedDomains.ts`.
   - Record `lastVerified: YYYY-MM-DD` on every link. Links older than 14 days display a stale-check warning badge.
3. **Eligibility (`eligibility`)**
   - Provide `ageMin` / `ageMax` and `ageAsOn` whenever stated, and optionally exact `dobMin` / `dobMax` cutoffs when the notification specifies birth-date boundaries.
   - For multi-post notifications with differing limits, add `postOverrides` entries (`post`, `ageMin`, `ageMax`, `dobMin`, `dobMax`, `education`, `vacancies`).
4. **Related Cycles (`relatedCycles`)**
   - Link the previous/next cycle ID (e.g., `[ssc-cgl-2026]`) so visitors see the year-disambiguation banner. Referenced IDs must exist in `src/content/jobs/`.
5. **Optional Hindi Overrides**
   - Add `summary_hi` and `commonMistakes_hi` when Hindi copy is ready for `/hi/jobs/<id>`.

## 3. Validate & Check Links Before Committing

```bash
# Schema, date ordering, relatedCycles, and domain allowlist check
npm run validate

# Check live HTTP status of official URLs (outputs reports/link-check.md & .json)
npm run check-links

# Build static site + Pagefind search index
npm run build
```

To preview with `sample: true` placeholder entries locally:

```bash
PUBLIC_INCLUDE_SAMPLES=true npm run dev
```
