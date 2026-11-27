export interface TranslationDict {
  siteName: string;
  tagline: string;
  disclaimerLabel: string;
  disclaimerText: string;
  nav: {
    home: string;
    closingSoon: string;
    search: string;
    about: string;
    styleguide: string;
    skipToContent: string;
    primaryLabel: string;
  };
  language: {
    label: string;
    en: string;
    hi: string;
    comingSoonNote: string;
  };
  statuses: {
    open: string;
    'closing-soon': string;
    upcoming: string;
    closed: string;
    'result-out': string;
  };
  labels: {
    cycle: string;
    vacancies: string;
    notAnnounced: string;
    lastReviewed: string;
    lastDate: string;
    organization: string;
    officialLinksOnly: string;
    sampleBannerTitle: string;
    sampleBannerBody: string;
    builtInIst: string;
  };
  jobPage: {
    onThisPage: string;
    jumpToSection: string;
    department: string;
    state: string;
    qualification: string;
    ageLimit: string;
    applicationFee: string;
    vacancyBreakdown: string;
    postName: string;
    postsCount: string;
    yearBannerPrefix: string;
    yearBannerSuffix: string;
    quickActionsTitle: string;
    quickActionsSub: string;
    verifiedToday: string;
    verifiedOneDayAgo: string;
    verifiedDaysAgo: string;
    staleWarning: string;
    keyFactsTitle: string;
    datesTitle: string;
    todayMarker: string;
    addToCalendar: string;
    eventPast: string;
    eventCurrent: string;
    eventUpcoming: string;
    eventTba: string;
    officialLinksTitle: string;
    copyLink: string;
    copied: string;
    openOfficial: string;
    linkStages: {
      notification: string;
      apply: string;
      login: string;
      correction: string;
      'admit-card': string;
      'answer-key': string;
      result: string;
      syllabus: string;
      other: string;
    };
    eligibilityTitle: string;
    ageAsOn: string;
    dobRange: string;
    dobEarliest: string;
    dobLatest: string;
    educationLabel: string;
    nationalityLabel: string;
    ageRelaxationTitle: string;
    categoryLabel: string;
    relaxationLabel: string;
    yearsSuffix: string;
    physicalStandardsTitle: string;
    otherRequirementsTitle: string;
    postOverridesTitle: string;
    checkerTitle: string;
    checkerGuideNote: string;
    checkerPostLabel: string;
    checkerDefaultPost: string;
    checkerDobLabel: string;
    checkerCategoryLabel: string;
    checkerGeneralCategory: string;
    checkerQualLabel: string;
    checkerQualOther: string;
    checkerSubmit: string;
    checkerNoJs: string;
    feesTitle: string;
    feeAmount: string;
    feeExempt: string;
    paymentModes: string;
    selectionTitle: string;
    examPatternTitle: string;
    patternMode: string;
    patternDuration: string;
    patternTotalQuestions: string;
    patternTotalMarks: string;
    patternNegativeMarking: string;
    patternSection: string;
    patternQuestions: string;
    patternMarks: string;
    syllabusTitle: string;
    syllabusPdfLabel: string;
    checklistTitle: string;
    checklistDocsTitle: string;
    checklistReset: string;
    checklistProgress: string;
    uploadSpecsTitle: string;
    uploadItem: string;
    uploadFormat: string;
    uploadSize: string;
    uploadDimensions: string;
    commonMistakesTitle: string;
    faqsTitle: string;
    helplineTitle: string;
    helplinePhone: string;
    helplineEmail: string;
    helplineHours: string;
    updatesTitle: string;
    sourcesTitle: string;
    reportBrokenLink: string;
    shareWhatsApp: string;
    shareNative: string;
    copyPageLink: string;
    printSummary: string;
  };
  browsing: {
    searchPlaceholder: string;
    searchButton: string;
    searchTitle: string;
    searchLead: string;
    searchNoResultsDev: string;
    searchNoJs: string;
    closingSoonTitle: string;
    closingSoonSub: string;
    viewAllClosingSoon: string;
    closesToday: string;
    oneDayLeft: string;
    daysLeft: string;
    openNowTitle: string;
    upcomingTitle: string;
    otherCyclesTitle: string;
    browseDepartmentsTitle: string;
    postingsCountSingle: string;
    postingsCountPlural: string;
    filterHeading: string;
    filterStatus: string;
    filterDepartment: string;
    filterQualification: string;
    sortQualification: string;
    sortDefault: string;
    sortQualificationAsc: string;
    sortQualificationDesc: string;
    filterState: string;
    filterAll: string;
    filterApply: string;
    filterReset: string;
    showingCount: string;
    noMatchingJobs: string;
    emptyProductionNotice: string;
    departmentEmpty: string;
    closingSoonEmpty: string;
    allDepartmentsLink: string;
    viewDetails: string;
    departmentLabels: Record<string, string>;
  };
  pages: {
    about: {
      title: string;
      description: string;
      heading: string;
      intro: string;
      whatWeDoTitle: string;
      whatWeDoItems: string[];
      verificationTitle: string;
      verificationBody: string;
      domainsTitle: string;
      domainsBody: string;
    };
    notFound: {
      title: string;
      heading: string;
      body: string;
      backHome: string;
      goSearch: string;
    };
  };
  footer: {
    note: string;
    verifyReminder: string;
    aboutLink: string;
  };
}

export const en: TranslationDict = {
  siteName: 'Sarkari Saaf',
  tagline: 'Clear, cycle-by-cycle guide to official Indian government job links.',
  disclaimerLabel: 'Unofficial guide',
  disclaimerText:
    'Unofficial guide. Not affiliated with any government body. Always confirm on the official website.',
  nav: {
    home: 'Home',
    closingSoon: 'Closing soon',
    search: 'Search',
    about: 'About',
    styleguide: 'Styleguide',
    skipToContent: 'Skip to main content',
    primaryLabel: 'Primary navigation',
  },
  language: {
    label: 'Language',
    en: 'EN',
    hi: 'हिं',
    comingSoonNote: 'Hindi UI routes will be enabled in a later phase.',
  },
  statuses: {
    open: 'Open now',
    'closing-soon': 'Closing soon',
    upcoming: 'Upcoming',
    closed: 'Closed',
    'result-out': 'Result out',
  },
  labels: {
    cycle: 'Cycle',
    vacancies: 'Vacancies',
    notAnnounced: 'Not announced yet',
    lastReviewed: 'Last reviewed',
    lastDate: 'Last date',
    organization: 'Organization',
    officialLinksOnly: 'Official government links only',
    sampleBannerTitle: 'SAMPLE DATA MODE',
    sampleBannerBody:
      'Placeholder sample postings (example.gov.in) are currently visible for development. Do not treat dates, fees, or vacancies as real.',
    builtInIst: 'Dates in IST (Asia/Kolkata)',
  },
  jobPage: {
    onThisPage: 'On this page',
    jumpToSection: 'Jump to section',
    department: 'Department',
    state: 'State / Scope',
    qualification: 'Qualification',
    ageLimit: 'Age limit',
    applicationFee: 'Application fee',
    vacancyBreakdown: 'Post-wise vacancies',
    postName: 'Post',
    postsCount: 'Vacancies',
    yearBannerPrefix: "You're viewing the",
    yearBannerSuffix: 'Looking for another cycle?',
    quickActionsTitle: 'Quick official actions',
    quickActionsSub: 'Most relevant official links for the current stage of this cycle.',
    verifiedToday: 'Verified today',
    verifiedOneDayAgo: 'Verified 1 day ago',
    verifiedDaysAgo: 'Verified {days} days ago',
    staleWarning: 'Check before opening: verified over 14 days ago',
    keyFactsTitle: 'Key facts',
    datesTitle: 'Important dates',
    todayMarker: 'Today (IST)',
    addToCalendar: 'Add to calendar (.ics)',
    eventPast: 'Completed',
    eventCurrent: 'Active now',
    eventUpcoming: 'Upcoming',
    eventTba: 'TBA',
    officialLinksTitle: 'All official links by stage',
    copyLink: 'Copy link',
    copied: 'Copied',
    openOfficial: 'Open official link',
    linkStages: {
      notification: 'Notification',
      apply: 'Apply online',
      login: 'Login / Edit form',
      correction: 'Correction window',
      'admit-card': 'Admit card',
      'answer-key': 'Answer key',
      result: 'Result',
      syllabus: 'Syllabus',
      other: 'Other official links',
    },
    eligibilityTitle: 'Eligibility',
    ageAsOn: 'Age calculated as on',
    dobRange: 'Born between (inclusive)',
    dobEarliest: 'Not born before',
    dobLatest: 'Not born after',
    educationLabel: 'Education',
    nationalityLabel: 'Nationality',
    ageRelaxationTitle: 'Upper age relaxation',
    categoryLabel: 'Category',
    relaxationLabel: 'Relaxation',
    yearsSuffix: 'years',
    physicalStandardsTitle: 'Physical standards',
    otherRequirementsTitle: 'Other requirements',
    postOverridesTitle: 'Post-wise eligibility overrides',
    checkerTitle: 'Check your eligibility',
    checkerGuideNote: 'Guide only. Always confirm against the official notification.',
    checkerPostLabel: 'Post / Cadre',
    checkerDefaultPost: 'General / Default criteria',
    checkerDobLabel: 'Date of birth',
    checkerCategoryLabel: 'Reservation category',
    checkerGeneralCategory: 'General / Unreserved (0 years)',
    checkerQualLabel: 'Your qualification',
    checkerQualOther: 'Other / Below listed qualification',
    checkerSubmit: 'Check eligibility',
    checkerNoJs:
      'Enable JavaScript to use the interactive age calculator. Full age limits, DOB cutoffs, and category relaxations are shown above.',
    feesTitle: 'Application fee',
    feeAmount: 'Fee',
    feeExempt: 'Exempt (₹0)',
    paymentModes: 'Accepted payment modes',
    selectionTitle: 'Selection process',
    examPatternTitle: 'Exam pattern',
    patternMode: 'Exam mode',
    patternDuration: 'Duration',
    patternTotalQuestions: 'Total questions',
    patternTotalMarks: 'Total marks',
    patternNegativeMarking: 'Negative marking',
    patternSection: 'Section',
    patternQuestions: 'Questions',
    patternMarks: 'Marks',
    syllabusTitle: 'Syllabus',
    syllabusPdfLabel: 'Download official syllabus PDF',
    checklistTitle: 'Before you apply checklist',
    checklistDocsTitle: 'Documents to keep ready',
    checklistReset: 'Reset',
    checklistProgress: '{done} of {total} ready',
    uploadSpecsTitle: 'Photo & signature upload specs',
    uploadItem: 'Item',
    uploadFormat: 'Format',
    uploadSize: 'File size',
    uploadDimensions: 'Dimensions',
    commonMistakesTitle: 'Common mistakes to avoid',
    faqsTitle: 'Frequently asked questions',
    helplineTitle: 'Official helpline',
    helplinePhone: 'Phone',
    helplineEmail: 'Email',
    helplineHours: 'Hours',
    updatesTitle: 'Updates & changelog',
    sourcesTitle: 'Official sources & verification',
    reportBrokenLink: 'Report a wrong or broken link',
    shareWhatsApp: 'Share on WhatsApp',
    shareNative: 'Share',
    copyPageLink: 'Copy page link',
    printSummary: 'Print summary',
  },
  browsing: {
    searchPlaceholder: 'Search jobs (e.g. Agniveer, SSC, Railway)',
    searchButton: 'Search',
    searchTitle: 'Search recruitment postings',
    searchLead: 'Instant offline-capable search across verified job titles, departments, dates, and syllabus.',
    searchNoResultsDev:
      'Search index is generated during `npm run build`. Run `npm run build` and preview via `npm run preview` to test live search.',
    searchNoJs: 'Enable JavaScript to run client-side search, or browse by department on the home page.',
    closingSoonTitle: 'Closing soon',
    closingSoonSub: 'Applications ending within 7 days, sorted by earliest deadline.',
    viewAllClosingSoon: 'View all closing soon',
    closesToday: 'Closes today',
    oneDayLeft: '1 day left',
    daysLeft: '{days} days left',
    openNowTitle: 'Open now',
    upcomingTitle: 'Upcoming',
    otherCyclesTitle: 'Results & closed cycles',
    browseDepartmentsTitle: 'Browse by department',
    postingsCountSingle: '1 posting',
    postingsCountPlural: '{count} postings',
    filterHeading: 'Filter postings',
    filterStatus: 'Status',
    filterDepartment: 'Department / Category',
    filterQualification: 'Qualification',
    sortQualification: 'Sort by qualification',
    sortDefault: 'Default order',
    sortQualificationAsc: 'Lowest qualification first',
    sortQualificationDesc: 'Highest qualification first',
    filterState: 'State / Scope',
    filterAll: 'All',
    filterApply: 'Apply filters',
    filterReset: 'Clear filters',
    showingCount: 'Showing {visible} of {total} postings',
    noMatchingJobs: 'No job postings match the selected filters.',
    emptyProductionNotice:
      'No verified production postings are published yet. Enable sample mode (`PUBLIC_INCLUDE_SAMPLES=true`) to preview placeholder entries.',
    departmentEmpty: 'No active postings are listed in this department right now.',
    closingSoonEmpty: 'No active postings are closing within the next 7 days.',
    allDepartmentsLink: 'Back to all postings',
    viewDetails: 'View links & dates',
    departmentLabels: {
      defence: 'Defence',
      railway: 'Railway',
      ssc: 'SSC',
      banking: 'Banking',
      police: 'Police',
      teaching: 'Teaching',
      psc: 'PSC',
      psu: 'PSU',
      state: 'State jobs',
    },
  },
  pages: {
    about: {
      title: 'About & Link Verification',
      description: 'How Sarkari Saaf organizes recruitment cycles and verifies official government links.',
      heading: 'About Sarkari Saaf',
      intro:
        'Sarkari Saaf is an unofficial, read-only directory designed to help applicants reach the exact official recruitment links and dates without digging through multi-year portal clutter.',
      whatWeDoTitle: 'How this guide works',
      whatWeDoItems: [
        'Every recruitment year or cycle gets its own dedicated page so 2026 and 2027 links never get mixed up.',
        'We never host forms, accept applications, collect fees, or ask for personal details.',
        'All dates and status badges are computed in Asia/Kolkata (IST) timezone.',
      ],
      verificationTitle: 'How links are verified',
      verificationBody:
        'Each official link records a last-verified date. Links older than 14 days display a visual warning badge so applicants double-check before proceeding.',
      domainsTitle: 'Official-domain allowlist',
      domainsBody:
        'Builds fail automatically if any posting URL points outside the verified government domain allowlist (.gov.in, .nic.in, and explicitly approved recruitment portals).',
    },
    notFound: {
      title: 'Page not found',
      heading: '404 — Page not found',
      body: 'This recruitment cycle or page could not be found. Check the URL or search active postings below.',
      backHome: 'Go to Home',
      goSearch: 'Search postings',
    },
  },
  footer: {
    note: 'Read-only directory linking strictly to verified official government recruitment domains.',
    verifyReminder: 'We never accept applications, fees, or personal details.',
    aboutLink: 'About & verification policy',
  },
};
