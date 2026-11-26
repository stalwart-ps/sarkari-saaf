import { describe, expect, it } from 'vitest';
import { isAllowedUrl } from '../src/lib/domains.ts';

describe('isAllowedUrl', () => {
  it('allows .gov.in, .nic.in, subdomains, and explicit domains', () => {
    expect(isAllowedUrl('https://ssc.gov.in/portal').allowed).toBe(true);
    expect(isAllowedUrl('https://joinindianarmy.nic.in/').allowed).toBe(true);
    expect(isAllowedUrl('https://upsconline.nic.in/form').allowed).toBe(true);
    expect(isAllowedUrl('https://www.ibps.in/crp-po/').allowed).toBe(true);
    expect(isAllowedUrl('https://sub.rrbcdg.gov.in/cen.pdf').allowed).toBe(true);
  });

  it('rejects non-official domains and unsupported protocols', () => {
    expect(isAllowedUrl('https://sarkariresult.com/fake').allowed).toBe(false);
    expect(isAllowedUrl('https://gov.in.evil.com/phish').allowed).toBe(false);
    expect(isAllowedUrl('javascript:alert(1)').allowed).toBe(false);
    expect(isAllowedUrl('ftp://ssc.gov.in/file').allowed).toBe(false);
  });

  it('allows example.gov.in only when allowSampleDomains is true', () => {
    expect(isAllowedUrl('https://example.gov.in/sample').allowed).toBe(false);
    expect(
      isAllowedUrl('https://example.gov.in/sample', { allowSampleDomains: true }).allowed,
    ).toBe(true);
  });
});
