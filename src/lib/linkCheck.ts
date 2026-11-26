import { isAllowedUrl } from './domains.ts';

export type LinkCheckStatus =
  | 'ok'
  | 'redirected'
  | 'not-found'
  | 'blocked/manual-verify'
  | 'server-error'
  | 'unreachable/timeout';

export interface LinkCheckResult {
  jobId: string;
  jobTitle: string;
  cycle: string;
  field: string;
  url: string;
  status: LinkCheckStatus;
  httpStatus?: number;
  finalUrl?: string;
  redirectOutsideAllowlist?: boolean;
  attempts: number;
  detail?: string;
}

export interface LinkCheckJobGroup {
  jobId: string;
  title: string;
  cycle: string;
  results: LinkCheckResult[];
}

export interface LinkCheckReport {
  generatedAtUtc: string;
  generatedDateIst: string;
  includeSamples: boolean;
  totals: Record<LinkCheckStatus, number> & {
    totalUrls: number;
    fatalCount: number;
  };
  hasFatalErrors: boolean;
  jobs: Record<string, LinkCheckJobGroup>;
}

const TLS_ERROR_CODES = new Set([
  'UNABLE_TO_VERIFY_LEAF_SIGNATURE',
  'SELF_SIGNED_CERT_IN_CHAIN',
  'DEPTH_ZERO_SELF_SIGNED_CERT',
  'CERT_HAS_EXPIRED',
  'CERT_NOT_YET_VALID',
  'ERR_TLS_CERT_ALTNAME_INVALID',
  'UNABLE_TO_GET_ISSUER_CERT',
  'UNABLE_TO_GET_ISSUER_CERT_LOCALLY',
  'CERT_UNTRUSTED',
  'CERT_REVOKED',
]);

export function extractErrorCode(err: unknown): string | undefined {
  if (!err || typeof err !== 'object') return undefined;
  const obj = err as { code?: unknown; cause?: unknown };
  if (typeof obj.code === 'string') return obj.code;
  if (obj.cause && typeof obj.cause === 'object') {
    const causeCode = (obj.cause as { code?: unknown }).code;
    if (typeof causeCode === 'string') return causeCode;
  }
  return undefined;
}

export function extractErrorMessage(err: unknown): string {
  if (!err) return 'Unknown error';
  if (err instanceof Error) {
    const cause = (err as { cause?: unknown }).cause;
    const causeMsg =
      cause instanceof Error ? cause.message : typeof cause === 'string' ? cause : '';
    return causeMsg ? `${err.message} (${causeMsg})` : err.message;
  }
  return String(err);
}

/**
 * Returns true if an error represents an Indian gov / misconfigured TLS certificate chain error
 * that should be flagged for manual browser verification rather than treated as a dead link.
 */
export function isTlsChainError(err: unknown): boolean {
  const code = extractErrorCode(err);
  if (code && TLS_ERROR_CODES.has(code)) {
    return true;
  }
  const msg = extractErrorMessage(err).toLowerCase();
  return (
    msg.includes('unable to verify the first certificate') ||
    msg.includes('self-signed certificate') ||
    msg.includes('self signed certificate') ||
    msg.includes('certificate has expired') ||
    msg.includes('unable to get local issuer certificate') ||
    msg.includes('hostname/ip does not match certificate') ||
    msg.includes('tlsv1 alert')
  );
}

export function classifyHttpResponse(params: {
  originalUrl: string;
  finalUrl: string;
  redirected: boolean;
  httpStatus: number;
  allowSampleDomains: boolean;
}): {
  status: LinkCheckStatus;
  finalUrl?: string;
  redirectOutsideAllowlist?: boolean;
  detail?: string;
} {
  const { originalUrl, finalUrl, redirected, httpStatus, allowSampleDomains } = params;

  if (httpStatus === 404 || httpStatus === 410) {
    return {
      status: 'not-found',
      finalUrl: redirected ? finalUrl : undefined,
      detail: `HTTP ${httpStatus}`,
    };
  }

  if (httpStatus === 403) {
    return {
      status: 'blocked/manual-verify',
      finalUrl: redirected ? finalUrl : undefined,
      detail: 'HTTP 403 (likely WAF/bot protection; verify manually in browser)',
    };
  }

  if (httpStatus >= 500 || httpStatus >= 400) {
    return {
      status: 'server-error',
      finalUrl: redirected ? finalUrl : undefined,
      detail: `HTTP ${httpStatus}`,
    };
  }

  if (redirected && finalUrl && finalUrl !== originalUrl) {
    const domainCheck = isAllowedUrl(finalUrl, { allowSampleDomains });
    return {
      status: 'redirected',
      finalUrl,
      redirectOutsideAllowlist: !domainCheck.allowed,
      detail: domainCheck.allowed
        ? `HTTP ${httpStatus} -> ${finalUrl}`
        : `Off-allowlist redirect to ${finalUrl} (${domainCheck.reason})`,
    };
  }

  return {
    status: 'ok',
    detail: `HTTP ${httpStatus}`,
  };
}

export function isFatalLinkResult(result: LinkCheckResult): boolean {
  if (result.status === 'not-found') return true;
  if (result.status === 'redirected' && result.redirectOutsideAllowlist) return true;
  return false;
}

export function buildLinkCheckReport(params: {
  results: LinkCheckResult[];
  generatedAtUtc: string;
  generatedDateIst: string;
  includeSamples: boolean;
}): LinkCheckReport {
  const { results, generatedAtUtc, generatedDateIst, includeSamples } = params;

  const totals: LinkCheckReport['totals'] = {
    totalUrls: results.length,
    ok: 0,
    redirected: 0,
    'not-found': 0,
    'blocked/manual-verify': 0,
    'server-error': 0,
    'unreachable/timeout': 0,
    fatalCount: 0,
  };

  const jobs: Record<string, LinkCheckJobGroup> = {};

  for (const r of results) {
    totals[r.status] += 1;
    if (isFatalLinkResult(r)) {
      totals.fatalCount += 1;
    }

    if (!jobs[r.jobId]) {
      jobs[r.jobId] = {
        jobId: r.jobId,
        title: r.jobTitle,
        cycle: r.cycle,
        results: [],
      };
    }
    jobs[r.jobId].results.push(r);
  }

  return {
    generatedAtUtc,
    generatedDateIst,
    includeSamples,
    totals,
    hasFatalErrors: totals.fatalCount > 0,
    jobs,
  };
}

export function formatMarkdownReport(report: LinkCheckReport): string {
  const { totals } = report;
  const lines: string[] = [
    '# Sarkari Saaf — Official Link Check Report',
    '',
    `- **Generated (IST date):** ${report.generatedDateIst}`,
    `- **Generated (UTC):** ${report.generatedAtUtc}`,
    `- **Sample mode:** ${report.includeSamples ? 'ON (`sample: true` included)' : 'OFF (production entries only)'}`,
    `- **Total URLs checked:** ${totals.totalUrls}`,
    `- **Fatal errors (\`not-found\` or off-allowlist redirect):** ${totals.fatalCount}`,
    '',
    '## Summary',
    '',
    '| Status | Count | Fatal? |',
    '| --- | ---: | --- |',
    `| \`ok\` | ${totals.ok} | No |`,
    `| \`redirected\` | ${totals.redirected} | Only if outside allowlist |`,
    `| \`blocked/manual-verify\` | ${totals['blocked/manual-verify']} | No (HTTP 403 / TLS chain) |`,
    `| \`server-error\` | ${totals['server-error']} | No |`,
    `| \`unreachable/timeout\` | ${totals['unreachable/timeout']} | No |`,
    `| \`not-found\` | ${totals['not-found']} | **Yes** |`,
    '',
  ];

  const allResults = Object.values(report.jobs).flatMap((g) => g.results);
  const fatalResults = allResults.filter(isFatalLinkResult);
  const attentionResults = allResults.filter(
    (r) =>
      !isFatalLinkResult(r) &&
      (r.status === 'blocked/manual-verify' ||
        r.status === 'server-error' ||
        r.status === 'unreachable/timeout'),
  );

  if (fatalResults.length > 0) {
    lines.push('## Broken / Off-Allowlist Links (Action Required)', '');
    for (const item of fatalResults) {
      lines.push(
        `- **[${item.jobId}]** \`${item.field}\` — ${item.url} -> **${item.status}** (${item.detail ?? ''})`,
      );
    }
    lines.push('');
  } else {
    lines.push('## Broken / Off-Allowlist Links', '', 'None detected.', '');
  }

  if (attentionResults.length > 0) {
    lines.push('## Non-Fatal Warnings (Manual Check Recommended)', '');
    for (const item of attentionResults) {
      lines.push(
        `- **[${item.jobId}]** \`${item.field}\` — ${item.url} -> \`${item.status}\` (${item.detail ?? ''})`,
      );
    }
    lines.push('');
  }

  const jobGroups = Object.values(report.jobs);
  if (jobGroups.length === 0) {
    lines.push('## Details by Job', '', '_No postings matched the active check scope._', '');
  } else {
    lines.push('## Details by Job', '');
    for (const group of jobGroups) {
      lines.push(`### ${group.title} (\`${group.jobId}\`, Cycle ${group.cycle})`, '');
      lines.push('| Field | URL | Status | Detail |');
      lines.push('| --- | --- | --- | --- |');
      for (const item of group.results) {
        const safeDetail = (item.detail ?? '—').replaceAll('|', '\\|');
        lines.push(`| \`${item.field}\` | ${item.url} | \`${item.status}\` | ${safeDetail} |`);
      }
      lines.push('');
    }
  }

  return lines.join('\n');
}
