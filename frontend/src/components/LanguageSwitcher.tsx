import { useTranslation } from "react-i18next";

import { SUPPORTED_LOCALES, isLocale, setLocale } from "../i18n";

export function LanguageSwitcher() {
  const { t, i18n } = useTranslation();
  const id = "language-select";

  return (
    <div className="flex items-center gap-2">
      <label htmlFor={id} className="text-xs text-muted">
        {t("language.label")}
      </label>
      <select
        id={id}
        value={i18n.language}
        onChange={(e) => {
          if (isLocale(e.target.value)) void setLocale(e.target.value);
        }}
        className="rounded border border-border bg-surface-2 px-2 py-1 text-sm text-text"
      >
        {SUPPORTED_LOCALES.map((locale) => (
          <option key={locale} value={locale}>
            {t(`language.${locale}`)}
          </option>
        ))}
      </select>
    </div>
  );
}
