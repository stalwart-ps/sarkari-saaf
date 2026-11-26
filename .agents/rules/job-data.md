---
trigger: glob
globs: "src/content/**, src/content.config.ts, src/config/allowedDomains.ts, scripts/**, templates/**"
description: "Data modeling, cycle separation, and official-domain allowlist rules for recruitment YAML files."
---

# Job Data & Domain Rules

## Cycle Separation
- One YAML file per recruitment cycle in `src/content/jobs/` (e.g., `agniveer-army-2027.yaml`). Never combine multiple years/cycles into one file.
- File `id` must match the filename without extension.

## Schema Safety
- Optional fields must remain optional in Zod; UI components must hide missing sections rather than rendering empty headers.
- Unknown dates must be `null` (rendered as "Not announced yet").
- Support optional exact date-of-birth cutoffs (`dobMin`, `dobMax`) alongside `ageMin`/`ageMax`, and optional per-post eligibility overrides for multi-post notifications.
- Support optional `time` strings on deadlines (e.g., `17:00 IST`) when portals close before midnight.

## Domain Allowlist Enforcement
- Every URL in `links[].url`, `syllabusPdf`, and `sources[]` must pass `src/config/allowedDomains.ts`.
- `example.gov.in` is allowed **only** when sample mode (`PUBLIC_INCLUDE_SAMPLES=true`) is enabled.
- Validation and build scripts must fail loudly with the exact filename and offending URL if any link falls outside the allowlist.