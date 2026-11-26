import { en, type TranslationDict } from './en';
import { hi } from './hi';

export type Locale = 'en' | 'hi';

const dictionaries: Record<Locale, TranslationDict> = {
  en,
  hi,
};

export function getTranslations(locale: Locale = 'en'): TranslationDict {
  return dictionaries[locale] ?? en;
}

/**
 * Builds a localized path (`/` or `/hi/...`) from a canonical English route path.
 */
export function localePath(path: string, locale: Locale = 'en'): string {
  const withLeadingSlash = path.startsWith('/') ? path : `/${path}`;
  const normalized =
    withLeadingSlash.length > 1 && withLeadingSlash.endsWith('/')
      ? withLeadingSlash.slice(0, -1)
      : withLeadingSlash;
  const withoutLocale =
    normalized === '/hi'
      ? '/'
      : normalized.startsWith('/hi/')
        ? normalized.slice(3)
        : normalized;

  if (locale === 'en') {
    return withoutLocale;
  }

  if (withoutLocale === '/') {
    return '/hi';
  }

  return `/hi${withoutLocale}`;
}

export function stripLocalePrefix(pathname: string): string {
  return localePath(pathname, 'en');
}

export { en, hi };
export type { TranslationDict };
