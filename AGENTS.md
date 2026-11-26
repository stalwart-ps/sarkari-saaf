# Sarkari Saaf — Core Project Invariants

## Stack & Architecture
- Astro (latest stable) with TypeScript strict mode (`output: 'static'`). Check installed Astro version before writing `src/content.config.ts` (use Content Layer `glob()` loader on Astro v5+).
- Plain CSS with custom properties (`src/styles/tokens.css`). Never install Tailwind, Bootstrap, or any UI component library.
- Minimal client-side JS: vanilla TS islands only for search (Pagefind), filters, eligibility checker, checklist, and copy/share. Do not install React unless explicitly approved.
- Performance target: under 100 KB JS per page, zero layout shift, usable with JS disabled for all core content.

## Hard Constraints
- Never invent real-looking government URLs, dates, fees, or vacancy numbers. All seed content must use `sample: true` and `example.gov.in`.
- Never add dependencies outside `PROMPT.md` without asking first.
- All dates must be computed in `Asia/Kolkata` timezone and formatted in Indian style (e.g., `15 Mar 2027`).
- Never use national emblems, Ashoka Chakra, ministry logos, or tricolor branding. Keep the unofficial disclaimer persistent.

## Phase Discipline
- Follow the 5 phases in `PROMPT.md` strictly in order.
- Do not create files for future phases while working on the current phase.
- Stop at the end of every phase and wait for explicit approval before starting the next.