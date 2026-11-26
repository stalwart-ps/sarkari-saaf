import { describe, expect, it } from 'vitest';
import {
  buildLinkCheckReport,
  classifyHttpResponse,
  formatMarkdownReport,
  isFatalLinkResult,
  isTlsChainError,
} from '../src/lib/linkCheck.ts';

describe('linkCheck classification & reporting', () => {
  it('classifies HTTP 403 and TLS chain errors as non-fatal blocked/manual-verify', () => {
    const res403 = classifyHttpResponse({
      originalUrl: 'https://ssc.gov.in/',
      finalUrl: 'https://ssc.gov.in/',
      redirected: false,
      httpStatus: 403,
      allowSampleDomains: false,
    });
    expect(res403.status).toBe('blocked/manual-verify');
    expect(
      isFatalLinkResult({
        jobId: 'ssc-2027',
        jobTitle: 'SSC 2027',
        cycle: '2027',
        field: 'links[0].url',
        url: 'https://ssc.gov.in/',
        status: res403.status,
        attempts: 1,
      }),
    ).toBe(false);

    const tlsErr = Object.assign(new Error('fetch failed'), {
      cause: Object.assign(new Error('unable to verify the first certificate'), {
        code: 'UNABLE_TO_VERIFY_LEAF_SIGNATURE',
      }),
    });
    expect(isTlsChainError(tlsErr)).toBe(true);
  });

  it('flags 404/410 and off-allowlist redirects as fatal', () => {
    const res404 = classifyHttpResponse({
      originalUrl: 'https://ssc.gov.in/old.pdf',
      finalUrl: 'https://ssc.gov.in/old.pdf',
      redirected: false,
      httpStatus: 404,
      allowSampleDomains: false,
    });
    expect(res404.status).toBe('not-found');
    expect(
      isFatalLinkResult({
        jobId: 'ssc-2027',
        jobTitle: 'SSC 2027',
        cycle: '2027',
        field: 'links[0].url',
        url: 'https://ssc.gov.in/old.pdf',
        status: 'not-found',
        attempts: 1,
      }),
    ).toBe(true);

    const offAllowlist = classifyHttpResponse({
      originalUrl: 'https://ssc.gov.in/go',
      finalUrl: 'https://example.com/spam',
      redirected: true,
      httpStatus: 200,
      allowSampleDomains: false,
    });
    expect(offAllowlist.status).toBe('redirected');
    expect(offAllowlist.redirectOutsideAllowlist).toBe(true);
    expect(
      isFatalLinkResult({
        jobId: 'ssc-2027',
        jobTitle: 'SSC 2027',
        cycle: '2027',
        field: 'links[0].url',
        url: 'https://ssc.gov.in/go',
        status: 'redirected',
        finalUrl: offAllowlist.finalUrl,
        redirectOutsideAllowlist: offAllowlist.redirectOutsideAllowlist,
        attempts: 1,
      }),
    ).toBe(true);
  });

  it('builds grouped JSON and Markdown report counts accurately', () => {
    const report = buildLinkCheckReport({
      generatedAtUtc: '2026-11-26T18:35:00.000Z',
      generatedDateIst: '2026-11-27',
      includeSamples: false,
      results: [
        {
          jobId: 'ssc-2027',
          jobTitle: 'SSC 2027',
          cycle: '2027',
          field: 'links[0].url',
          url: 'https://ssc.gov.in/',
          status: 'blocked/manual-verify',
          httpStatus: 403,
          attempts: 1,
          detail: 'HTTP 403',
        },
        {
          jobId: 'ssc-2027',
          jobTitle: 'SSC 2027',
          cycle: '2027',
          field: 'links[1].url',
          url: 'https://ssc.gov.in/apply',
          status: 'ok',
          httpStatus: 200,
          attempts: 1,
          detail: 'HTTP 200',
        },
      ],
    });

    expect(report.hasFatalErrors).toBe(false);
    expect(report.totals.totalUrls).toBe(2);
    expect(report.totals['blocked/manual-verify']).toBe(1);

    const md = formatMarkdownReport(report);
    expect(md).toContain('# Sarkari Saaf — Official Link Check Report');
    expect(md).toContain('blocked/manual-verify');
    expect(md).toContain('ssc-2027');
  });
});
