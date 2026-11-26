# Deploying Sarkari Saaf on Cloudflare Pages

Sarkari Saaf builds to a pure static site (`output: 'static'`) with Pagefind search assets generated in `dist/pagefind/`.

## 1. Cloudflare Pages Build Settings

Connect your Git repository in the Cloudflare Dashboard (**Workers & Pages -> Create -> Pages -> Connect to Git**) and configure:

- **Framework preset:** Astro (or None)
- **Build command:** `npm run build`
  - Runs `prebuild` (`npm run validate`), `astro build`, and `pagefind --site dist`.
- **Build output directory:** `dist`
- **Node.js version:** Set environment variable `NODE_VERSION = 22` (Node 22+ is required so `scripts/*.ts` run natively).

## 2. Environment Variables

Configure these in **Settings -> Environment variables** on your Cloudflare Pages project:

| Variable | Required? | Purpose |
| --- | --- | --- |
| `NODE_VERSION` | Yes (`22`) | Ensures native TypeScript execution for `npm run validate`. |
| `SITE_URL` | Recommended | Your production origin (e.g. `https://yourdomain.com`), used for canonical URLs, `sitemap.xml`, `robots.txt`, and `og:image`. Defaults to `https://sarkari-saaf.pages.dev`. |
| `PUBLIC_CF_ANALYTICS_TOKEN` | Optional | Enables cookie-free Cloudflare Web Analytics when set to your Web Analytics beacon token. |
| `PUBLIC_INCLUDE_SAMPLES` | Preview only | Keep unset (or `false`) in production so `sample: true` entries and `example.gov.in` links are excluded. |

## 3. Daily Scheduled Rebuild (18:35 UTC / 00:05 IST)

Job statuses (`upcoming`, `open`, `closing-soon`, `closed`, `result-out`) and deadline countdowns are computed at build time in `Asia/Kolkata`. To keep them current every day:

1. In Cloudflare Dashboard, open your Pages project -> **Settings -> Builds & deployments -> Deploy hooks**.
2. Click **Add deploy hook**, name it `Daily IST Rebuild`, select your production branch (e.g. `main`), and copy the generated webhook URL.
3. In your GitHub repository, go to **Settings -> Secrets and variables -> Actions -> New repository secret**.
4. Create a secret named **`CLOUDFLARE_DEPLOY_HOOK`** with the webhook URL.

The workflow [.github/workflows/scheduled-rebuild.yml](.github/workflows/scheduled-rebuild.yml) runs daily at `18:35 UTC` (`00:05 IST`) and can also be triggered manually via **Actions -> Daily Scheduled Rebuild -> Run workflow**.

## 4. Daily Official Link Check

[.github/workflows/link-check.yml](.github/workflows/link-check.yml) runs `npm run check-links` daily, uploads `reports/link-check.md` and `reports/link-check.json` as workflow artifacts, and opens or updates a single GitHub issue if any URL returns `404`/`410` or redirects off the official domain allowlist.

- HTTP `403` and TLS chain errors are classified as non-fatal `blocked/manual-verify` because many Indian government WAFs block GitHub Actions IP ranges.
