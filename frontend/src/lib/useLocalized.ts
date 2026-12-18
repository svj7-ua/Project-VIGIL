import { useTranslation } from "react-i18next";

import type { L } from "../knowledge/types";

/** Picks the active language from a text that exists in every language (knowledge base content). */
export function useLocalized(): (text: L) => string {
  const { i18n } = useTranslation();
  const locale = i18n.language === "en" ? "en" : "es-ES";
  return (text) => text[locale];
}
