import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { getHealth } from "../lib/api";

export function ApiStatus() {
  const { t } = useTranslation();
  const { data, isPending, isError } = useQuery({
    queryKey: ["health"],
    queryFn: getHealth,
    refetchInterval: 30_000,
  });

  const label = isPending ? t("status.checking") : isError ? t("status.apiDown") : t("status.apiOk");
  const dot = isPending ? "bg-muted" : isError ? "bg-sev-critical" : "bg-accent";

  return (
    <div className="flex items-center gap-2 text-xs text-muted" role="status">
      <span className={`inline-block h-2 w-2 rounded-full ${dot}`} aria-hidden="true" />
      <span>{label}</span>
      {data && <span className="font-mono">v{data.version}</span>}
    </div>
  );
}
