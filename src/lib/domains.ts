import {
  ALLOWED_DOMAIN_SUFFIXES,
  ALLOWED_EXPLICIT_DOMAINS,
  SAMPLE_ONLY_DOMAINS,
} from '../config/allowedDomains.ts';

export interface DomainCheckResult {
  allowed: boolean;
  hostname?: string;
  reason?: string;
}

function normalizeHost(hostname: string): string {
  return hostname.trim().toLowerCase().replace(/\.$/, '');
}

function matchesHostOrSubdomain(host: string, domain: string): boolean {
  return host === domain || host.endsWith(`.${domain}`);
}

export function isSampleHostname(hostname: string): boolean {
  const host = normalizeHost(hostname);
  return SAMPLE_ONLY_DOMAINS.some((domain) => matchesHostOrSubdomain(host, domain));
}

export function isAllowedUrl(
  rawUrl: string,
  options: { allowSampleDomains?: boolean } = {},
): DomainCheckResult {
  let parsed: URL;
  try {
    parsed = new URL(rawUrl);
  } catch {
    return { allowed: false, reason: 'Invalid URL syntax' };
  }

  if (parsed.protocol !== 'https:' && parsed.protocol !== 'http:') {
    return {
      allowed: false,
      hostname: parsed.hostname,
      reason: `Unsupported URL protocol "${parsed.protocol}" (expected https: or http:)`,
    };
  }

  const host = normalizeHost(parsed.hostname);
  if (!host) {
    return { allowed: false, reason: 'URL is missing a hostname' };
  }

  if (isSampleHostname(host)) {
    if (options.allowSampleDomains) {
      return { allowed: true, hostname: host };
    }
    return {
      allowed: false,
      hostname: host,
      reason: `"${host}" is a sample-only domain and is disallowed outside sample mode`,
    };
  }

  const matchesExplicit = ALLOWED_EXPLICIT_DOMAINS.some((domain) =>
    matchesHostOrSubdomain(host, domain.toLowerCase()),
  );
  if (matchesExplicit) {
    return { allowed: true, hostname: host };
  }

  const matchesSuffix = ALLOWED_DOMAIN_SUFFIXES.some((suffix) => {
    const normalizedSuffix = suffix.toLowerCase();
    return host.endsWith(normalizedSuffix) && host.length > normalizedSuffix.length;
  });
  if (matchesSuffix) {
    return { allowed: true, hostname: host };
  }

  return {
    allowed: false,
    hostname: host,
    reason: `Domain "${host}" is not in the official domain allowlist`,
  };
}

export interface JobUrlField {
  field: string;
  url: string;
}

export function extractJobUrls(job: {
  links: Array<{ url: string; label?: string }>;
  syllabusPdf?: string | null;
  sources: string[];
}): JobUrlField[] {
  const urls: JobUrlField[] = [];

  job.links.forEach((link, idx) => {
    urls.push({ field: `links[${idx}].url`, url: link.url });
  });

  if (job.syllabusPdf) {
    urls.push({ field: 'syllabusPdf', url: job.syllabusPdf });
  }

  job.sources.forEach((url, idx) => {
    urls.push({ field: `sources[${idx}]`, url });
  });

  return urls;
}
