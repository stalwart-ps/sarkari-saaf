import type { JobPosting } from './jobSchema';

/**
 * Builds schema.org `JobPosting` JSON-LD using only verified fields present on the posting.
 */
export function buildJobPostingJsonLd(
  job: JobPosting,
  pageUrl: string,
): Record<string, unknown> {
  const notifDate = job.importantDates.find((d) => d.type === 'notification')?.date ?? null;
  const startDate =
    job.importantDates.find((d) => d.type === 'application-start')?.date ?? null;
  const endItem = job.importantDates.find((d) => d.type === 'application-end');
  const endDate = endItem?.end ?? endItem?.date ?? null;

  const datePosted = notifDate ?? startDate ?? undefined;

  let validThrough: string | undefined;
  if (endDate) {
    validThrough = `${endDate}T23:59:59+05:30`;
  }

  const address: Record<string, string> = {
    '@type': 'PostalAddress',
    addressCountry: 'IN',
  };
  if (job.state.trim().toLowerCase() !== 'all india') {
    address.addressRegion = job.state;
  }

  const jsonLd: Record<string, unknown> = {
    '@context': 'https://schema.org',
    '@type': 'JobPosting',
    title: job.title,
    description: job.summary,
    url: pageUrl,
    hiringOrganization: {
      '@type': 'Organization',
      name: job.organization,
    },
    jobLocation: {
      '@type': 'Place',
      address,
    },
  };

  if (datePosted) {
    jsonLd.datePosted = datePosted;
  }
  if (validThrough) {
    jsonLd.validThrough = validThrough;
  }

  return jsonLd;
}
