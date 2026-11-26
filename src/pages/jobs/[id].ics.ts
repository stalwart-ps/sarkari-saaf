import type { APIRoute, GetStaticPaths } from 'astro';
import { generateJobIcs } from '../../lib/ics';
import { getActiveJobs, type JobEntry } from '../../lib/jobs';

export const getStaticPaths: GetStaticPaths = async () => {
  const jobs = await getActiveJobs();
  return jobs.map((job) => ({
    params: { id: job.id },
    props: { job },
  }));
};

export const GET: APIRoute = ({ props, site }) => {
  const { job } = props as { job: JobEntry };
  const canonicalUrl = site
    ? new URL(`/jobs/${job.id}`, site).toString()
    : undefined;

  const icsBody = generateJobIcs(job.data, canonicalUrl);

  return new Response(icsBody, {
    status: 200,
    headers: {
      'Content-Type': 'text/calendar; charset=utf-8',
      'Content-Disposition': `attachment; filename="${job.id}.ics"`,
    },
  });
};
