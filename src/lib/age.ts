import { isValidIsoDateString, shiftYearsIso } from './dates.ts';
import type { JobPosting } from './jobSchema.ts';

export type EligibilityData = NonNullable<JobPosting['eligibility']>;
export type PostOverride = NonNullable<EligibilityData['postOverrides']>[number];

export interface ExactAge {
  years: number;
  months: number;
  days: number;
}

export interface EffectiveEligibility {
  postLabel: string | null;
  ageMin: number | null;
  ageMax: number | null;
  ageAsOn: string | null;
  dobMin: string | null;
  dobMax: string | null;
  education: string | null;
  vacancies: number | null | undefined;
}

export interface AgeCheckInput {
  dob: string;
  eligibility: EligibilityData;
  relaxationCategory?: string;
  postIndex?: number | null;
}

export interface AgeCheckResult {
  status: 'eligible' | 'ineligible' | 'unknown' | 'invalid-input';
  postLabel: string | null;
  ageAsOn: string | null;
  ageOnCutoff: ExactAge | null;
  relaxationYears: number;
  effectiveAgeMin: number | null;
  effectiveAgeMax: number | null;
  effectiveDobMin: string | null;
  effectiveDobMax: string | null;
  educationRequirement: string | null;
  reasonCode:
    | 'ok'
    | 'invalid-dob'
    | 'dob-after-cutoff'
    | 'no-criteria'
    | 'below-dob-min'
    | 'above-dob-max'
    | 'below-age-min'
    | 'above-age-max';
}

function daysInMonth(year: number, month1To12: number): number {
  return new Date(Date.UTC(year, month1To12, 0)).getUTCDate();
}

export function decimalYearsToYMD(decimalYears: number): ExactAge {
  const wholeYears = Math.floor(decimalYears);
  let months = Math.round((decimalYears - wholeYears) * 12);
  let years = wholeYears;
  if (months >= 12) {
    years += 1;
    months -= 12;
  }
  return { years, months, days: 0 };
}

export function compareExactAge(a: ExactAge, b: ExactAge): number {
  if (a.years !== b.years) return a.years - b.years;
  if (a.months !== b.months) return a.months - b.months;
  return a.days - b.days;
}

/**
 * Calculates exact calendar age (years, months, days) as on `asOnIso`.
 * Returns `null` if either date is invalid or `dobIso > asOnIso`.
 */
export function calculateExactAge(dobIso: string, asOnIso: string): ExactAge | null {
  if (!isValidIsoDateString(dobIso) || !isValidIsoDateString(asOnIso)) {
    return null;
  }
  if (dobIso > asOnIso) {
    return null;
  }

  const [dobY, dobM, dobD] = dobIso.split('-').map(Number);
  const [asY, asM, asD] = asOnIso.split('-').map(Number);

  let years = asY - dobY;
  let months = asM - dobM;
  let days = asD - dobD;

  if (days < 0) {
    months -= 1;
    const prevMonth = asM === 1 ? 12 : asM - 1;
    const prevYear = asM === 1 ? asY - 1 : asY;
    days += daysInMonth(prevYear, prevMonth);
  }

  if (months < 0) {
    years -= 1;
    months += 12;
  }

  return { years, months, days };
}

/**
 * Resolves effective eligibility criteria, applying an optional per-post override
 * without leaking conflicting base DOB/age bounds when the override switches mode.
 */
export function getEffectiveEligibility(
  eligibility: EligibilityData,
  postIndex?: number | null,
): EffectiveEligibility {
  const overrides = eligibility.postOverrides ?? [];
  const override =
    postIndex != null && postIndex >= 0 && postIndex < overrides.length
      ? overrides[postIndex]
      : null;

  if (!override) {
    return {
      postLabel: null,
      ageMin: eligibility.ageMin ?? null,
      ageMax: eligibility.ageMax ?? null,
      ageAsOn: eligibility.ageAsOn ?? null,
      dobMin: eligibility.dobMin ?? null,
      dobMax: eligibility.dobMax ?? null,
      education: eligibility.education ?? null,
      vacancies: undefined,
    };
  }

  const hasOverrideAge = override.ageMin !== undefined || override.ageMax !== undefined;
  const hasOverrideDob = override.dobMin !== undefined || override.dobMax !== undefined;

  const ageMin =
    override.ageMin !== undefined
      ? override.ageMin
      : hasOverrideDob && !hasOverrideAge
        ? null
        : (eligibility.ageMin ?? null);

  const ageMax =
    override.ageMax !== undefined
      ? override.ageMax
      : hasOverrideDob && !hasOverrideAge
        ? null
        : (eligibility.ageMax ?? null);

  const dobMin =
    override.dobMin !== undefined
      ? override.dobMin
      : hasOverrideAge && !hasOverrideDob
        ? null
        : (eligibility.dobMin ?? null);

  const dobMax =
    override.dobMax !== undefined
      ? override.dobMax
      : hasOverrideAge && !hasOverrideDob
        ? null
        : (eligibility.dobMax ?? null);

  return {
    postLabel: override.post,
    ageMin,
    ageMax,
    ageAsOn: eligibility.ageAsOn ?? null,
    dobMin,
    dobMax,
    education: override.education ?? eligibility.education ?? null,
    vacancies: override.vacancies,
  };
}

/**
 * Evaluates age/DOB eligibility including category relaxation and optional per-post overrides.
 */
export function evaluateAgeEligibility(input: AgeCheckInput): AgeCheckResult {
  const effective = getEffectiveEligibility(input.eligibility, input.postIndex);

  const relaxationEntry = input.relaxationCategory
    ? input.eligibility.ageRelaxation?.find((r) => r.category === input.relaxationCategory)
    : undefined;
  const relaxationYears = relaxationEntry?.years ?? 0;

  const effectiveDobMin =
    effective.dobMin && relaxationYears > 0
      ? shiftYearsIso(effective.dobMin, -relaxationYears)
      : effective.dobMin;
  const effectiveDobMax = effective.dobMax;
  const effectiveAgeMin = effective.ageMin;
  const effectiveAgeMax =
    effective.ageMax != null ? effective.ageMax + relaxationYears : null;

  if (!isValidIsoDateString(input.dob)) {
    return {
      status: 'invalid-input',
      postLabel: effective.postLabel,
      ageAsOn: effective.ageAsOn,
      ageOnCutoff: null,
      relaxationYears,
      effectiveAgeMin,
      effectiveAgeMax,
      effectiveDobMin,
      effectiveDobMax,
      educationRequirement: effective.education,
      reasonCode: 'invalid-dob',
    };
  }

  const hasDobBounds = Boolean(effectiveDobMin || effectiveDobMax);
  const hasAgeBoundsWithCutoff = Boolean(
    effective.ageAsOn && (effectiveAgeMin != null || effectiveAgeMax != null),
  );

  if (!hasDobBounds && !hasAgeBoundsWithCutoff) {
    return {
      status: 'unknown',
      postLabel: effective.postLabel,
      ageAsOn: effective.ageAsOn,
      ageOnCutoff: null,
      relaxationYears,
      effectiveAgeMin,
      effectiveAgeMax,
      effectiveDobMin,
      effectiveDobMax,
      educationRequirement: effective.education,
      reasonCode: 'no-criteria',
    };
  }

  let ageOnCutoff: ExactAge | null = null;
  if (effective.ageAsOn) {
    if (input.dob > effective.ageAsOn) {
      return {
        status: 'invalid-input',
        postLabel: effective.postLabel,
        ageAsOn: effective.ageAsOn,
        ageOnCutoff: null,
        relaxationYears,
        effectiveAgeMin,
        effectiveAgeMax,
        effectiveDobMin,
        effectiveDobMax,
        educationRequirement: effective.education,
        reasonCode: 'dob-after-cutoff',
      };
    }
    ageOnCutoff = calculateExactAge(input.dob, effective.ageAsOn);
  }

  // Prefer exact DOB cutoffs when provided; fall back to ageMin/ageMax as on ageAsOn.
  if (effectiveDobMin && input.dob < effectiveDobMin) {
    return {
      status: 'ineligible',
      postLabel: effective.postLabel,
      ageAsOn: effective.ageAsOn,
      ageOnCutoff,
      relaxationYears,
      effectiveAgeMin,
      effectiveAgeMax,
      effectiveDobMin,
      effectiveDobMax,
      educationRequirement: effective.education,
      reasonCode: 'below-dob-min',
    };
  }

  if (effectiveDobMax && input.dob > effectiveDobMax) {
    return {
      status: 'ineligible',
      postLabel: effective.postLabel,
      ageAsOn: effective.ageAsOn,
      ageOnCutoff,
      relaxationYears,
      effectiveAgeMin,
      effectiveAgeMax,
      effectiveDobMin,
      effectiveDobMax,
      educationRequirement: effective.education,
      reasonCode: 'above-dob-max',
    };
  }

  if (!hasDobBounds && ageOnCutoff) {
    if (effectiveAgeMin != null) {
      const minYMD = decimalYearsToYMD(effectiveAgeMin);
      if (compareExactAge(ageOnCutoff, minYMD) < 0) {
        return {
          status: 'ineligible',
          postLabel: effective.postLabel,
          ageAsOn: effective.ageAsOn,
          ageOnCutoff,
          relaxationYears,
          effectiveAgeMin,
          effectiveAgeMax,
          effectiveDobMin,
          effectiveDobMax,
          educationRequirement: effective.education,
          reasonCode: 'below-age-min',
        };
      }
    }

    if (effectiveAgeMax != null) {
      const maxYMD = decimalYearsToYMD(effectiveAgeMax);
      if (compareExactAge(ageOnCutoff, maxYMD) > 0) {
        return {
          status: 'ineligible',
          postLabel: effective.postLabel,
          ageAsOn: effective.ageAsOn,
          ageOnCutoff,
          relaxationYears,
          effectiveAgeMin,
          effectiveAgeMax,
          effectiveDobMin,
          effectiveDobMax,
          educationRequirement: effective.education,
          reasonCode: 'above-age-max',
        };
      }
    }
  }

  return {
    status: 'eligible',
    postLabel: effective.postLabel,
    ageAsOn: effective.ageAsOn,
    ageOnCutoff,
    relaxationYears,
    effectiveAgeMin,
    effectiveAgeMax,
    effectiveDobMin,
    effectiveDobMax,
    educationRequirement: effective.education,
    reasonCode: 'ok',
  };
}

export function formatAgeLimitsLabel(
  ageMin: number | null | undefined,
  ageMax: number | null | undefined,
): string | null {
  if (ageMin != null && ageMax != null) return `${ageMin}–${ageMax} years`;
  if (ageMin != null) return `Min ${ageMin} years`;
  if (ageMax != null) return `Max ${ageMax} years`;
  return null;
}
