import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import enActivity from "./locales/en/activity.json";
import enCtf from "./locales/en/ctf.json";
import enEvidence from "./locales/en/evidence.json";
import enCommands from "./locales/en/commands.json";
import enCredentials from "./locales/en/credentials.json";
import enHelp from "./locales/en/help.json";
import enJournal from "./locales/en/journal.json";
import enKnowledge from "./locales/en/knowledge.json";
import enFindings from "./locales/en/findings.json";
import enNotes from "./locales/en/notes.json";
import enVulnerabilities from "./locales/en/vulnerabilities.json";
import enDashboard from "./locales/en/dashboard.json";
import enSearch from "./locales/en/search.json";
import enAuth from "./locales/en/auth.json";
import enCommon from "./locales/en/common.json";
import enEnums from "./locales/en/enums.json";
import enErrors from "./locales/en/errors.json";
import enHosts from "./locales/en/hosts.json";
import enNav from "./locales/en/nav.json";
import enPorts from "./locales/en/ports.json";
import enProjects from "./locales/en/projects.json";
import enSettings from "./locales/en/settings.json";
import enValidation from "./locales/en/validation.json";
import esActivity from "./locales/es-ES/activity.json";
import esCtf from "./locales/es-ES/ctf.json";
import esEvidence from "./locales/es-ES/evidence.json";
import esCommands from "./locales/es-ES/commands.json";
import esCredentials from "./locales/es-ES/credentials.json";
import esHelp from "./locales/es-ES/help.json";
import esJournal from "./locales/es-ES/journal.json";
import esKnowledge from "./locales/es-ES/knowledge.json";
import esFindings from "./locales/es-ES/findings.json";
import esNotes from "./locales/es-ES/notes.json";
import esVulnerabilities from "./locales/es-ES/vulnerabilities.json";
import esDashboard from "./locales/es-ES/dashboard.json";
import esSearch from "./locales/es-ES/search.json";
import esAuth from "./locales/es-ES/auth.json";
import esCommon from "./locales/es-ES/common.json";
import esEnums from "./locales/es-ES/enums.json";
import esErrors from "./locales/es-ES/errors.json";
import esHosts from "./locales/es-ES/hosts.json";
import esNav from "./locales/es-ES/nav.json";
import esPorts from "./locales/es-ES/ports.json";
import esProjects from "./locales/es-ES/projects.json";
import esSettings from "./locales/es-ES/settings.json";
import esValidation from "./locales/es-ES/validation.json";

export const SUPPORTED_LOCALES = ["es-ES", "en"] as const;
export type Locale = (typeof SUPPORTED_LOCALES)[number];
export const DEFAULT_LOCALE: Locale = "es-ES";
const STORAGE_KEY = "vigil.locale";

export const resources = {
  "es-ES": {
    common: esCommon,
    nav: esNav,
    errors: esErrors,
    auth: esAuth,
    validation: esValidation,
    enums: esEnums,
    projects: esProjects,
    hosts: esHosts,
    ports: esPorts,
    settings: esSettings,
    dashboard: esDashboard,
    search: esSearch,
    activity: esActivity,
    evidence: esEvidence,
    findings: esFindings,
    notes: esNotes,
    vulnerabilities: esVulnerabilities,
    commands: esCommands,
    credentials: esCredentials,
    help: esHelp,
    journal: esJournal,
    knowledge: esKnowledge,
    ctf: esCtf,
  },
  en: {
    common: enCommon,
    nav: enNav,
    errors: enErrors,
    auth: enAuth,
    validation: enValidation,
    enums: enEnums,
    projects: enProjects,
    hosts: enHosts,
    ports: enPorts,
    settings: enSettings,
    dashboard: enDashboard,
    search: enSearch,
    activity: enActivity,
    evidence: enEvidence,
    findings: enFindings,
    notes: enNotes,
    vulnerabilities: enVulnerabilities,
    commands: enCommands,
    credentials: enCredentials,
    help: enHelp,
    journal: enJournal,
    knowledge: enKnowledge,
    ctf: enCtf,
  },
} as const;

export const NAMESPACES = Object.keys(resources["es-ES"]);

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
  ns: NAMESPACES,
  interpolation: { escapeValue: false }, // React already escapes
});
document.documentElement.lang = i18n.language;

export default i18n;
