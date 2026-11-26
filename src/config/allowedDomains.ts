/**
 * Official domain allowlist for Sarkari Saaf.
 *
 * Every link in `links[].url`, `syllabusPdf`, and `sources[]` must match
 * either an explicit domain or an allowed official suffix below.
 *
 * `example.gov.in` is reserved exclusively for `sample: true` entries
 * when sample mode (`PUBLIC_INCLUDE_SAMPLES=true`) is active.
 */

export const ALLOWED_DOMAIN_SUFFIXES: readonly string[] = [
  '.gov.in',
  '.nic.in',
];

export const ALLOWED_EXPLICIT_DOMAINS: readonly string[] = [
  'joinindianarmy.nic.in',
  'ssc.gov.in',
  'upsc.gov.in',
  'rrbcdg.gov.in',
  'ibps.in',
];

export const SAMPLE_ONLY_DOMAINS: readonly string[] = [
  'example.gov.in',
];
