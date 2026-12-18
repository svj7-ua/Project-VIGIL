import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { useProjectHosts } from "../../components/HostPortSelect";
import { RequireProject } from "../../components/RequireProject";
import { Button } from "../../components/ui/Button";
import { Pagination } from "../../components/ui/DataTable";
import { Checkbox, Input, Select } from "../../components/ui/Field";
import { Loading, PageHeader, QueryError } from "../../components/ui/States";
import { api, qs } from "../../lib/api";
import { useDebounced, useInitialParam } from "../../lib/hooks";
import { canEditProject } from "../../lib/permissions";
import { CREDENTIAL_KINDS } from "../../lib/types";
import type { Credential, Page } from "../../lib/types";
import { CredentialForm } from "./CredentialForm";
import { CredentialsTable } from "./CredentialsTable";

const LIMIT = 25;

function List({ projectId, canEdit }: { projectId: string; canEdit: boolean }) {
  const { t } = useTranslation("credentials");
  const [q, setQ] = useState(useInitialParam("q"));
  const [kind, setKind] = useState(useInitialParam("kind"));
  const [hostId, setHostId] = useState(useInitialParam("host_id"));
  const [validated, setValidated] = useState(false);
  const [offset, setOffset] = useState(0);
  const [creating, setCreating] = useState(false);
  const search = useDebounced(q);
  const hosts = useProjectHosts(projectId);
  const params = { q: search, kind, host_id: hostId, validated: validated || undefined, limit: LIMIT, offset };
  const query = useQuery({
    queryKey: ["credentials", projectId, params],
    queryFn: () => api<Page<Credential>>(`/projects/${projectId}/credentials${qs(params)}`),
  });
  const reset = () => setOffset(0);
  const filtering = !!(search || kind || hostId || validated);

  return (
    <>
      <p className="mb-3 text-sm text-muted">{t("plaintextNotice")}</p>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Input aria-label={t("search")} placeholder={t("search")} value={q} onChange={(e) => { setQ(e.target.value); reset(); }} className="max-w-sm" />
        <Select aria-label={t("fields.kind")} value={kind} onChange={(e) => { setKind(e.target.value); reset(); }} className="max-w-[11rem]">
          <option value="">{t("filters.allKinds")}</option>
          {CREDENTIAL_KINDS.map((k) => (
            <option key={k} value={k}>{t(`kind.${k}`)}</option>
          ))}
        </Select>
        <Select aria-label={t("fields.host")} value={hostId} onChange={(e) => { setHostId(e.target.value); reset(); }} className="max-w-[12rem]">
          <option value="">{t("filters.allHosts")}</option>
          {(hosts.data?.items ?? []).map((h) => (
            <option key={h.id} value={h.id}>{h.name}</option>
          ))}
        </Select>
        <Checkbox id="cr-f-validated" label={t("filters.validatedOnly")} checked={validated} onChange={(e) => { setValidated(e.target.checked); reset(); }} />
        {canEdit && (
          <Button variant="primary" className="ml-auto" onClick={() => setCreating(true)}>
            {t("new")}
          </Button>
        )}
      </div>
      {query.isPending ? (
        <Loading />
      ) : query.isError ? (
        <QueryError error={query.error} onRetry={() => void query.refetch()} />
      ) : (
        <>
          <CredentialsTable projectId={projectId} rows={query.data.items} canEdit={canEdit} empty={filtering ? t("emptyFiltered") : t("empty")} />
          <Pagination total={query.data.total} limit={LIMIT} offset={offset} onChange={setOffset} />
        </>
      )}
      {creating && <CredentialForm projectId={projectId} defaults={{ host_id: hostId }} onClose={() => setCreating(false)} />}
    </>
  );
}

export function CredentialsPage() {
  const { t } = useTranslation("credentials");
  return (
    <section>
      <PageHeader title={t("title")} />
      <RequireProject>{(p) => <List projectId={p.id} canEdit={canEditProject(p)} />}</RequireProject>
    </section>
  );
}
