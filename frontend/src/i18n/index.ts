import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import enCommon from "./locales/en/common.json";
import enErrors from "./locales/en/errors.json";
import enNav from "./locales/en/nav.json";
import esCommon from "./locales/es-ES/common.json";
import esErrors from "./locales/es-ES/errors.json";
import esNav from "./locales/es-ES/nav.json";

export const SUPPORTED_LOCALES = ["es-ES", "en"] as const;
export type Locale = (typeof SUPPORTED_LOCALES)[number];
export const DEFAULT_LOCALE: Locale = "es-ES";
const STORAGE_KEY = "vigil.locale";

export const resources = {
  "es-ES": { common: esCommon, nav: esNav, errors: esErrors },
  en: { common: enCommon, nav: enNav, errors: enErrors },
} as const;

export function isLocale(value: string | null | undefined): value is Locale {
  return !!value && (SUPPORTED_LOCALES as readonly string[]).includes(value);
}

// Storage can be missing or blocked (privacy modes, tests): never let it break the UI.
function readStoredLocale(): string | null {
  try {
    return globalThis.localStorage?.getItem(STORAGE_KEY) ?? null;
  } catch {
    return null;
  }
}

function storeLocale(locale: Locale): void {
  try {
    globalThis.localStorage?.setItem(STORAGE_KEY, locale);
  } catch {
    /* ignore */
  }
}

function initialLocale(): Locale {
  const stored = readStoredLocale();
  if (isLocale(stored)) return stored;
  const browser = typeof navigator !== "undefined" ? navigator.language : "";
  return browser.toLowerCase().startsWith("en") ? "en" : DEFAULT_LOCALE;
}

export function setLocale(locale: Locale): Promise<unknown> {
  storeLocale(locale);
  document.documentElement.lang = locale;
  return i18n.changeLanguage(locale);
}

void i18n.use(initReactI18next).init({
  resources,
  lng: initialLocale(),
  fallbackLng: DEFAULT_LOCALE,
  defaultNS: "common",
  ns: ["common", "nav", "errors"],
  interpolation: { escapeValue: false }, // React already escapes
});
document.documentElement.lang = i18n.language;

export default i18n;
