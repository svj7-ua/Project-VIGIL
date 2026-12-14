import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";

import { useErrorText } from "../../lib/errors";
import { Alert } from "./Alert";
import { Button } from "./Button";

export function Loading() {
  const { t } = useTranslation();
  return (
    <p role="status" className="py-6 text-center text-sm text-muted">
      {t("labels.loading")}
    </p>
  );
}

export function QueryError({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { t } = useTranslation();
  const text = useErrorText();
  return (
    <div className="space-y-2">
      <Alert>{text(error)}</Alert>
      {onRetry && <Button small onClick={onRetry}>{t("actions.retry")}</Button>}
    </div>
  );
}

export function PageHeader({ title, actions }: { title: string; actions?: ReactNode }) {
  return (
    <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
      <h1 className="text-xl font-semibold">{title}</h1>
      <div className="flex items-center gap-2">{actions}</div>
    </div>
  );
}
