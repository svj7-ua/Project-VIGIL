import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "../../components/ui/Button";
import { Loading, QueryError } from "../../components/ui/States";
import { api, qs } from "../../lib/api";
import type { Credential, Page } from "../../lib/types";
import { CredentialForm } from "./CredentialForm";
import type { CredentialDefaults } from "./CredentialForm";
import { CredentialsTable } from "./CredentialsTable";

interface Props {
  projectId: string;
  filter: { host_id?: string; port_id?: string };
  canWrite: boolean;
  defaults?: CredentialDefaults;
}

/** Credentials of one host or port, embedded in its detail page. */
export function CredentialsPanel({ projectId, filter, canWrite, defaults }: Props) {
  const { t } = useTranslation("credentials");
  const [creating, setCreating] = useState(false);
  const query = useQuery({
    queryKey: ["credentials", projectId, "panel", JSON.stringify(filter)],
    queryFn: () => api<Page<Credential>>(`/projects/${projectId}/credentials${qs({ ...filter, limit: 50 })}`),
  });
  return (
    <section aria-label={t("panel.title")} className="space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-semibold">{t("panel.title")}</h2>
        {canWrite && (
          <Button small variant="primary" onClick={() => setCreating(true)}>
            {t("panel.add")}
          </Button>
        )}
      </div>
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <QueryError error={query.error} onRetry={() => void query.refetch()} />
      ) : (
        <CredentialsTable projectId={projectId} rows={query.data.items} canEdit={canWrite} empty={t("panel.empty")} hideTarget />
      )}
      {creating && <CredentialForm projectId={projectId} defaults={defaults ?? filter} onClose={() => setCreating(false)} />}
    </section>
  );
}
