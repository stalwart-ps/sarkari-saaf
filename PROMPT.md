# Build: "Sarkari Saaf" — a clean, verified guide to Indian government job postings

> Working name only — rename freely. Read this whole document before writing any code. Work in the phases at the bottom, and stop after each phase to summarize what you built and what's next.

## 1. What this is

A fast, static website that helps people applying for Indian government jobs find the **right official links and information without digging through government portals**.

The core problem: official recruitment portals are confusing. Links for different years/cycles get mixed up (e.g. Agniveer 2026 vs 2027 application and correction links), important PDFs are buried, and existing aggregator sites are cluttered with ads and stale links. People waste 10–20 minutes per job figuring out which link is the right one.

This site does **not** handle registration, logins, or applications. It is a read-only guide that:
- lists job postings, organized by department and filterable,
- gives each posting a clear, single page with dates, eligibility, syllabus, fees, and **every official link labeled by stage and year**,
- links **only to official government domains**, with each link showing when it was last verified.

It is a private project and a public website, not an open-source project. No need for contributor docs, licenses, or community files.

## 2. Tech stack (use exactly this unless something is genuinely blocking)

- **Astro** (latest stable) with TypeScript, static output (`output: 'static'`).
- **Astro Content Collections** for job data — one YAML file per posting, validated with a **Zod schema**.
- **Plain CSS with custom properties** (design tokens) — no Tailwind, no UI component libraries. Scoped styles in `.astro` components.
- **Pagefind** for client-side static search.
- Minimal client-side JS: only for search, filters, the eligibility/age checker, and copy/share buttons. Use small vanilla TS islands. No React unless an island truly needs it.
- Deployment target: **Cloudflare Pages** (static). Add a short `DEPLOY.md` with steps.
- Node scripts in `/scripts` for link checking and scaffolding new jobs.

**Performance budget:** each page under ~100 KB of JS (ideally far less), fast on a cheap Android phone over a slow 3G connection. No web fonts larger than needed; subset and `font-display: swap`. No layout shift.

## 3. Design direction — IMPORTANT

**Do NOT make the generic AI-website look.** Explicitly banned:
- gradients of any kind (backgrounds, text, buttons, borders)
- glassmorphism / frosted blur, glowing shadows, neon
- purple-to-blue "SaaS" palettes
- huge hero sections with vague slogans, floating 3D blobs, decorative illustrations
- emoji used as icons
- excessive rounded "pill everything" styling and soft pastel cards

**Do this instead: bold, flat, confident, high-contrast, and practical.**
- Solid, saturated flat colors. Suggested palette (tune if needed, but keep it bold and flat):
  - Background: warm off-white `#FAF7F0`
  - Ink / text / borders: near-black `#111111`
  - Primary: strong blue `#1D3FD8`
  - Accent: bold yellow `#FFC700`
  - Status open / success: green `#0F9D58`
  - Status closing soon / warning: orange `#F26B1D`
  - Status closed / danger: red `#D62828`
  - Muted surface: `#EFEAE0`
- Thick, solid borders (2px, ink color) on cards, buttons, and inputs. Small corner radius (0–6px).
- Optional hard offset shadows (e.g. `4px 4px 0 #111`) on interactive cards — solid, never blurred.
- Typography: a sturdy grotesk for headings (e.g. **Archivo** or **Space Grotesk**, heavy weights), **Noto Sans** for body, and **Noto Sans Devanagari** loaded for Hindi text. Large, readable body text (17–18px base).
- Clear visual hierarchy: status badges, big dates, obvious primary buttons.
- Must pass **WCAG AA contrast**. Fully keyboard navigable, visible focus outlines (thick, yellow or blue).
- Light theme is the default. Dark theme is optional and lower priority; if added, keep it flat and bold too.
- Mobile-first. Most users are on phones.

**Must not look like an official government site.** No national emblem, no Ashoka chakra, no ministry logos, no tricolor-themed branding. Show a persistent, clearly visible note: *"Unofficial guide. Not affiliated with any government body. Always confirm on the official website."*

## 4. Data model

Each job posting is one YAML file in `src/content/jobs/`, named like `agniveer-army-2027.yaml`. Each **cycle/year is a separate file** — never mix years in one file. This is central to the whole product.

Define the Zod schema in `src/content.config.ts` (or the current Astro equivalent). Fields:

```yaml
id: agniveer-army-2027            # matches filename
title: "Agniveer (Army) Recruitment 2027"
shortTitle: "Army Agniveer 2027"
cycle: "2027"                      # the recruitment year/cycle, shown prominently
organization: "Indian Army"
department: "Defence"              # used for grouping/filtering
category: [defence]                # tags: defence, railway, ssc, banking, police, teaching, psc, state, psu, medical...
state: "All India"                 # or a specific state
qualification: ["10th", "12th"]    # 8th, 10th, 12th, ITI, diploma, graduate, postgraduate...
vacancies: 25000                   # number or null if not announced
vacancyBreakdown:                  # optional
  - post: "Agniveer General Duty"
    count: null
status: auto                       # auto (computed from dates) or override: upcoming|open|closed|result-out
summary: "One or two plain-language sentences about what this recruitment is."

importantDates:                    # ordered; each with type for status logic and calendar export
  - label: "Notification released"
    type: notification
    date: 2027-02-10
  - label: "Online application starts"
    type: application-start
    date: 2027-02-13
  - label: "Last date to apply"
    type: application-end
    date: 2027-03-15
  - label: "Correction window"
    type: correction
    start: 2027-03-17
    end: 2027-03-20
  - label: "Admit card"
    type: admit-card
    date: null
    note: "Expected April 2027"
  - label: "Exam date"
    type: exam
    date: null
  - label: "Result"
    type: result
    date: null

links:                             # every link must be on an allowed official domain
  - label: "Official notification (PDF)"
    stage: notification            # notification | apply | login | correction | admit-card | answer-key | result | syllabus | other
    url: "https://..."
    lastVerified: 2027-02-14
    note: "Use this one for the 2027 cycle. The 2026 PDF is still on the site; don't confuse them."
  - label: "Apply online / new registration"
    stage: apply
    url: "https://..."
    lastVerified: 2027-02-14
  - label: "Login to existing application / edit form"
    stage: login
    url: "https://..."
    lastVerified: 2027-02-14

fees:
  - category: "General / OBC / EWS"
    amount: 250
  - category: "SC / ST"
    amount: 250
  paymentModes: ["UPI", "Debit card", "Net banking"]

eligibility:
  ageMin: 17.5
  ageMax: 21
  ageAsOn: 2027-10-01              # date the age is calculated on
  ageRelaxation:
    - category: "OBC"
      years: 0
  education: "10th pass with 45% aggregate and 33% in each subject (for GD)."
  nationality: "Indian / Nepal Gorkha as per notification"
  physicalStandards:               # optional
    - item: "Height (male)"
      value: "Varies by region, typically 160–170 cm"
  otherRequirements: []

selectionProcess:                  # ordered stages
  - "Online Common Entrance Exam (CEE)"
  - "Recruitment rally: physical fitness & measurement"
  - "Medical examination"
  - "Merit list"

examPattern:                       # optional table
  - section: "General Knowledge"
    questions: 15
    marks: 30
  duration: "60 minutes"
  negativeMarking: "0.5 marks per wrong answer"

syllabus:                          # grouped by subject, plain bullet topics
  - subject: "General Knowledge"
    topics: ["Current affairs", "Indian history", "Geography"]
  - subject: "Mathematics"
    topics: ["Number system", "Percentages"]
  syllabusPdf: "https://..."       # optional official PDF

documentsChecklist:                # what to keep ready before applying
  - "10th marksheet"
  - "Aadhaar card"
  - "Domicile certificate"

uploadSpecs:                       # photo/signature requirements — a huge time saver
  - item: "Photograph"
    format: "JPG"
    size: "10–20 KB"
    dimensions: "3.5cm x 4.5cm, white background"
  - item: "Signature"
    format: "JPG"
    size: "5–10 KB"

commonMistakes:                    # short plain-language warnings
  - "Don't use the 2026 login link; create a new registration for 2027."

helpline:
  phone: "..."
  email: "..."

faqs:
  - q: "Can I edit my form after submitting?"
    a: "Yes, only during the correction window listed above."

relatedCycles: [agniveer-army-2026]   # links to other years of the same recruitment
updates:                              # changelog for this posting, newest first
  - date: 2027-02-14
    text: "Notification added."

sources: ["https://..."]              # official pages used to fill this entry
sample: false                         # true = placeholder data, excluded from production builds
lastReviewed: 2027-02-14
```

Make optional fields actually optional in the schema, and make pages degrade gracefully when sections are missing (hide the section, don't show empty headers). Dates that are unknown are `null` and render as "Not announced yet".

### Allowed domains rule
Create `src/config/allowedDomains.ts` with an allowlist (suffixes like `.gov.in`, `.nic.in`, plus explicit entries such as `joinindianarmy.nic.in`, `ssc.gov.in`, `upsc.gov.in`, `rrbcdg.gov.in`, `ibps.in`, and any others I add later). **The build must fail** if any `links[].url`, `syllabusPdf`, or `sources` URL is not on the allowlist. Print a clear error naming the file and the bad URL.

### DO NOT INVENT REAL DATA
You cannot verify real recruitment details. **Do not invent real-looking URLs, dates, vacancy counts, or fees and present them as real.** For seed content, create 6–8 **sample** postings across different departments (defence, railway, SSC, banking, state police, teaching) with `sample: true`, obviously fake values, and URLs on `example.gov.in`, which you add to the allowlist **only when sample mode is on**. Sample entries render in dev with a big "SAMPLE DATA" banner and are excluded when `PUBLIC_INCLUDE_SAMPLES` is not `true`. I will add real data myself.

## 5. Pages and features

### Home page `/`
- Compact header: site name, search box, language toggle (EN / हिं, see i18n below). No giant hero.
- One-line explanation of what the site does, plus the unofficial disclaimer.
- **"Closing soon"** strip: postings whose application ends within 7 days, sorted by deadline, with a countdown ("3 days left").
- **"Open now"** and **"Upcoming"** sections.
- **Browse by department** grid: bold flat tiles (Defence, Railway, SSC, Banking, Police, Teaching, PSC, PSU, State jobs…) with live counts.
- Filters (work without page reload; state is kept in the URL query string so filtered views are shareable):
  - status (open / closing soon / upcoming / closed / result out)
  - department / category
  - qualification (10th, 12th, graduate…)
  - state
- Job cards show: short title, **big cycle/year badge**, organization, status badge, key deadline, vacancies, qualification chips.

### Department page `/department/[slug]`
All postings for that department, grouped by status, using the same filters.

### Job page `/jobs/[id]` — the heart of the site
Order of sections (each with an anchor and a sticky mini table of contents on desktop or jump chips on mobile):

1. **Header**: title, huge cycle/year badge, organization, status badge, "last reviewed" date, share button.
2. **Year-disambiguation banner** if `relatedCycles` exist: "You're viewing the **2027** cycle. Looking for 2026? →". Make it impossible to confuse years.
3. **Quick actions panel** (above the fold): big buttons for the currently relevant links based on today's date and status, e.g. while applications are open show "Apply now" and "Login / edit form"; during the correction window show "Correction window"; later show "Admit card" or "Result". Each button shows the destination domain in small text (e.g. `joinindianarmy.nic.in`) and a "verified X days ago" label.
4. **Key facts**: vacancies, age limit, qualification, fee, application mode, as a scannable grid.
5. **Important dates timeline**: vertical timeline marking past, current, and upcoming events, with today's position. "Add to calendar" button that downloads an **.ics** file with all known dates (generated at build time, one file per job).
6. **All official links, grouped by stage** (Notification, Apply, Login/Edit, Correction, Admit card, Answer key, Result, Syllabus, Other). Each link shows label, domain, last-verified date, optional note, and a **copy link** button. Links open in a new tab with `rel="noopener noreferrer"`. Show a warning badge if `lastVerified` is older than 14 days.
7. **Eligibility**: age (with relaxation table), education, nationality, physical standards.
8. **Eligibility checker** (small JS island): user enters date of birth and picks category and qualification; it calculates age as on `ageAsOn` including relaxation and says clearly "Eligible by age" or "Not eligible by age (you are X years Y months on DATE)". Note that this is a guide only.
9. **Application fee** table and payment modes.
10. **Selection process** as numbered steps.
11. **Exam pattern** table.
12. **Syllabus** as collapsible subject sections (`<details>`), plus a link to the official syllabus PDF.
13. **Before you apply checklist**: documents checklist + upload specs (photo/signature size, format, dimensions) as an interactive checklist (checkbox state saved in `localStorage`, wrapped in try/catch).
14. **Common mistakes** callout box.
15. **FAQs** (`<details>`).
16. **Helpline**.
17. **Updates / changelog** for this posting.
18. **Sources** (official pages this info came from) + disclaimer + "Report a wrong or broken link" (a `mailto:` link prefilled with the job id and page URL, or a simple form handled later).

Also on the job page:
- **Share on WhatsApp** button (`https://wa.me/?text=` with title, deadline, and page URL) and native Web Share API where available.
- **Print-friendly stylesheet**: a clean one-page summary with dates, links (URLs printed), checklist.
- Status is **computed at build time from dates** (unless overridden), and the site gets rebuilt daily (see automation) so statuses stay fresh.

### Other pages
- `/search`: Pagefind UI, styled to match the design (override Pagefind's default CSS).
- `/about`: what the site is, the disclaimer, how links are verified.
- `/closing-soon`: full list.
- `404` page in the same style.

## 6. Internationalization
- Build i18n-ready from day one: all UI strings in `src/i18n/en.ts` and `src/i18n/hi.ts`.
- Phase 1: UI chrome (buttons, labels, section headings, status names) translated to Hindi. Job content can stay English initially; support optional `hi` overrides per job later (e.g. `summary_hi`, `commonMistakes_hi`) without breaking the schema.
- Language toggle persists choice; use `/hi/...` routes for Hindi pages.

## 7. SEO and sharing
- Per-page `<title>`, meta description, canonical URL, Open Graph tags. Generate simple, bold, flat OG images per job at build time (title + cycle + status on a solid color; no gradients) if practical, otherwise one static default.
- `sitemap.xml` and `robots.txt`.
- Structured data: `JobPosting` JSON-LD where data supports it (title, hiringOrganization, datePosted, validThrough, jobLocation, description). Don't emit fields we don't have.
- Clean, readable URLs.

## 8. Automation and maintenance scripts
1. `npm run new-job -- <id>`: scaffolds a new YAML file from a commented template with every field.
2. `npm run validate`: runs schema validation + allowed-domain check + sanity checks (dates in order, `application-end` after `application-start`, `relatedCycles` ids exist, no duplicate ids, `id` matches filename). Runs automatically before `build`.
3. `npm run check-links`: checks every official URL.
   - Use HEAD then fallback GET, a realistic User-Agent, a 15s timeout, 2 retries with backoff, low concurrency (government servers are slow and some block bots).
   - Classify results: `ok`, `redirected` (record the final URL and flag if the redirect leaves the allowlist), `not-found` (404/410), `server-error`, `unreachable/timeout`. Treat timeouts as "unreachable", not "dead".
   - Output a Markdown report (`reports/link-check.md`) and JSON grouped by job, and exit non-zero only for `not-found` or off-allowlist redirects.
4. GitHub Actions:
   - `link-check.yml`: runs daily, uploads the report, and opens/updates a single GitHub issue listing broken links.
   - Daily scheduled rebuild via a Cloudflare Pages deploy hook (document how to set the secret) so date-based statuses and countdowns stay current.
5. Cookie-free analytics placeholder: Cloudflare Web Analytics snippet behind an env var.

## 9. Quality bar
- TypeScript strict mode. No `any` unless commented.
- Lighthouse targets on mobile: Performance ≥ 95, Accessibility 100, Best Practices ≥ 95, SEO 100.
- Semantic HTML (`<main>`, `<nav>`, `<article>`, proper heading order, `<time datetime>` for dates).
- All interactive elements are reachable by keyboard and labeled for screen readers.
- Dates displayed in Indian format (`15 Mar 2027`) and computed in **Asia/Kolkata** timezone.
- Works with JS disabled for all core content (links, dates, syllabus); only search, filters, checker, and checklist need JS.
- Add a few unit tests (Vitest) for: status computation from dates, age calculation with relaxation, allowed-domain checking, and `.ics` generation.

## 10. Project structure (suggested)
```
src/
  components/      # JobCard, StatusBadge, CycleBadge, Timeline, LinkGroup, QuickActions, EligibilityChecker, Checklist, Disclaimer, Filters...
  content/jobs/    # one YAML per posting/cycle
  content.config.ts
  config/allowedDomains.ts
  i18n/
  layouts/
  lib/             # status.ts, dates.ts, age.ts, ics.ts, domains.ts
  pages/
  styles/tokens.css, global.css, print.css
scripts/           # new-job.ts, validate.ts, check-links.ts
templates/job.template.yaml
reports/
.github/workflows/
DEPLOY.md
CONTENT_GUIDE.md   # how I add and verify a new job, step by step
```

## 11. Phases — stop and report after each

**Phase 1: Foundation.** Astro setup, design tokens, global styles, base layout, header/footer with disclaimer, content schema, allowed-domain validation, 6–8 sample jobs, `new-job` and `validate` scripts. Show me the design system (a simple `/styleguide` page in dev only with colors, type, buttons, badges, cards).

**Phase 2: Job page.** Full job page with every section above, quick actions logic, timeline, .ics, copy/share buttons, eligibility checker, checklist, print stylesheet.

**Phase 3: Browsing.** Home page, department pages, filters with URL state, closing-soon logic, Pagefind search.

**Phase 4: Polish.** i18n (EN/HI UI), SEO + JSON-LD + sitemap + OG images, 404/about pages, accessibility pass, Lighthouse check, unit tests.

**Phase 5: Ops.** Link checker script, GitHub Actions (link check + scheduled rebuild), `DEPLOY.md` for Cloudflare Pages, `CONTENT_GUIDE.md`.

At each stop, tell me: what was built, how to run/see it, any decisions you made that I should know about, and anything you were unsure about. Ask before adding any dependency that isn't listed here.
