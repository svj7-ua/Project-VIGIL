import { useTranslation } from "react-i18next";

import { ApiError, errorKey } from "./api";

/**
 * Translates an error into the active language.
 *
 * Error codes contain dots (`host.duplicate`), so lookups must not treat "." as a nested-key
 * separator — hence `keySeparator: false` on these calls.
 */
export function useErrorText(): (error: unknown) => string {
  const { t } = useTranslation("errors");
  return (error) => {
    const fallback = t("error.http", { keySeparator: false });
    return t(errorKey(error), { keySeparator: false, defaultValue: fallback });
  };
}

/** Field name -> error, from a backend `error.validation` response (`loc` ends with the field). */
export function serverFieldErrors(error: unknown): Record<string, string> {
  const out: Record<string, string> = {};
  if (error instanceof ApiError) {
    for (const { loc } of error.fields) {
      const field = loc[loc.length - 1];
      if (field) out[field] = "validation.invalid";
    }
  }
  return out;
}
