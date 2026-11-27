import domains from '../../shared/allowed-domains.json' with { type: 'json' };

/**
 * Official domain allowlist for Sarkari Saaf.
 *
 * Every link in `links[].url`, `syllabusPdf`, and `sources[]` must match
 * either an explicit domain or an allowed official suffix below.
 *
 * `example.gov.in` is reserved exclusively for `sample: true` entries
 * when sample mode (`PUBLIC_INCLUDE_SAMPLES=true`) is active.
 */

export const ALLOWED_DOMAIN_SUFFIXES: readonly string[] = domains.suffixes;

export const ALLOWED_EXPLICIT_DOMAINS: readonly string[] = domains.explicit;

export const SAMPLE_ONLY_DOMAINS: readonly string[] = domains.sampleOnly;
