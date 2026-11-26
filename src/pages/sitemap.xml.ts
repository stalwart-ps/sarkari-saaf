import type { APIRoute } from 'astro';
import { localePath } from '../i18n';
import { getActiveJobs, getDepartmentCatalog } from '../lib/jobs';

function escapeXml(value: string): string {
  return value
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&apos;');
}

export const GET: APIRoute = async ({ site, url }) => {
  const baseUrl = site ?? new URL(url.origin);
  const jobs = await getActiveJobs();
  const departments = getDepartmentCatalog(jobs);

  const entries: Array<{ loc: string; lastmod?: string }> = [];
  const staticRoutes = ['/', '/closing-soon', '/search', '/about'];

  for (const route of staticRoutes) {
    entries.push({ loc: new URL(localePath(route, 'en'), baseUrl).toString() });
    entries.push({ loc: new URL(localePath(route, 'hi'), baseUrl).toString() });
  }

  for (const dept of departments) {
    const route = `/department/${dept.slug}`;
    entries.push({ loc: new URL(localePath(route, 'en'), baseUrl).toString() });
    entries.push({ loc: new URL(localePath(route, 'hi'), baseUrl).toString() });
  }

  for (const job of jobs) {
    const route = `/jobs/${job.id}`;
    entries.push({
      loc: new URL(localePath(route, 'en'), baseUrl).toString(),
      lastmod: job.data.lastReviewed,
    });
    entries.push({
      loc: new URL(localePath(route, 'hi'), baseUrl).toString(),
      lastmod: job.data.lastReviewed,
    });
  }

  const urlsXml = entries
    .map((entry) => {
      const lastmodTag = entry.lastmod ? `<lastmod>${escapeXml(entry.lastmod)}</lastmod>` : '';
      return `<url><loc>${escapeXml(entry.loc)}</loc>${lastmodTag}</url>`;
    })
    .join('\n  ');

  const xml = `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n  ${urlsXml}\n</urlset>\n`;

  return new Response(xml, {
    status: 200,
    headers: {
      'Content-Type': 'application/xml; charset=utf-8',
    },
  });
};
