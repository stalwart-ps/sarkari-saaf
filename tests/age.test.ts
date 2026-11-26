import { describe, expect, it } from 'vitest';
import { calculateExactAge, evaluateAgeEligibility } from '../src/lib/age.ts';

describe('calculateExactAge & evaluateAgeEligibility', () => {
  it('calculates exact years, months, and days across month boundaries', () => {
    expect(calculateExactAge('2006-10-01', '2027-10-01')).toEqual({
      years: 21,
      months: 0,
      days: 0,
    });

    expect(calculateExactAge('2006-09-30', '2027-10-01')).toEqual({
      years: 21,
      months: 0,
      days: 1,
    });
  });

  it('supports fractional ageMin (17.5) and ageRelaxation', () => {
    const eligibility = {
      ageMin: 17.5,
      ageMax: 27,
      ageAsOn: '2027-08-01',
      ageRelaxation: [
        { category: 'OBC', years: 3 },
        { category: 'SC / ST', years: 5 },
      ],
    };

    expect(
      evaluateAgeEligibility({ dob: '2010-02-01', eligibility }).status,
    ).toBe('eligible'); // exactly 17y 6m

    expect(
      evaluateAgeEligibility({ dob: '2010-02-02', eligibility }).reasonCode,
    ).toBe('below-age-min');

    // General fails at 28 years, OBC (+3y -> max 30) is eligible
    expect(
      evaluateAgeEligibility({ dob: '1999-05-01', eligibility }).reasonCode,
    ).toBe('above-age-max');

    const obcRes = evaluateAgeEligibility({
      dob: '1999-05-01',
      eligibility,
      relaxationCategory: 'OBC',
    });
    expect(obcRes.status).toBe('eligible');
    expect(obcRes.relaxationYears).toBe(3);
  });

  it('enforces exact dobMin/dobMax cutoffs and shifts dobMin earlier with relaxation', () => {
    const eligibility = {
      ageMin: 18,
      ageMax: 25,
      ageAsOn: '2027-01-01',
      dobMin: '2000-02-29',
      dobMax: '2009-01-01',
      ageRelaxation: [{ category: 'OBC', years: 3 }],
    };

    expect(
      evaluateAgeEligibility({ dob: '2000-02-29', eligibility }).status,
    ).toBe('eligible');

    expect(
      evaluateAgeEligibility({ dob: '2000-02-28', eligibility }).reasonCode,
    ).toBe('below-dob-min');

    // 2000-02-29 shifted back 3 years clamps cleanly to 1997-02-28
    const obcLeap = evaluateAgeEligibility({
      dob: '1997-02-28',
      eligibility,
      relaxationCategory: 'OBC',
    });
    expect(obcLeap.effectiveDobMin).toBe('1997-02-28');
    expect(obcLeap.status).toBe('eligible');
  });

  it('applies per-post overrides cleanly for multi-post exams', () => {
    const eligibility = {
      ageMin: 18,
      ageMax: 33,
      ageAsOn: '2027-01-01',
      ageRelaxation: [{ category: 'OBC', years: 3 }],
      postOverrides: [
        { post: 'Grade I', ageMin: 18, ageMax: 36 },
        { post: 'Grade III', dobMin: '1994-01-02', dobMax: '2009-01-01' },
      ],
    };

    expect(
      evaluateAgeEligibility({ dob: '1991-05-01', eligibility, postIndex: null }).status,
    ).toBe('ineligible');

    expect(
      evaluateAgeEligibility({ dob: '1991-05-01', eligibility, postIndex: 0 }).status,
    ).toBe('eligible');

    expect(
      evaluateAgeEligibility({
        dob: '1991-05-01',
        eligibility,
        postIndex: 1,
        relaxationCategory: 'OBC',
      }).status,
    ).toBe('eligible');
  });
});
