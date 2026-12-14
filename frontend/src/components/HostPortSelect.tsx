import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { api, qs } from "../lib/api";
import type { Host, Page, Port } from "../lib/types";
import { AsyncSelect } from "./ui/AsyncSelect";
import type { SelectOption } from "./ui/AsyncSelect";
import { Select } from "./ui/Field";

export const hostOption = (h: Host): SelectOption => ({
  id: h.id,
  label: h.ip_address ? `${h.name} (${h.ip_address})` : h.name,
});

/** The project's first hosts (up to 200), for the simple filter dropdowns of the lists. */
export function useProjectHosts(projectId: string) {
  return useQuery({
    queryKey: ["hosts", projectId, "options"],
    queryFn: () => api<Page<Host>>(`/projects/${projectId}/hosts?limit=200`),
  });
}

interface Props {
  projectId: string;
  hostId: string;
  portId: string;
  onChange: (value: { hostId: string; portId: string }) => void;
  idPrefix: string;
  /** Label of the empty port option ("whole host"). */
  wholeHostLabel: string;
  hostLabel: string;
  portLabel: string;
}

/** Host select followed by a port select that lists only that host's ports. */
export function HostPortSelect({
  projectId,
  hostId,
  portId,
  onChange,
  idPrefix,
  wholeHostLabel,
  hostLabel,
  portLabel,
}: Props) {
  const { t } = useTranslation("common");
  const selectedHost = useQuery({
    queryKey: ["hosts", projectId, "one", hostId],
    queryFn: async () => hostOption(await api<Host>(`/projects/${projectId}/hosts/${hostId}`)),
    enabled: !!hostId,
  });
  const ports = useQuery({
    queryKey: ["host-ports", projectId, hostId],
    queryFn: () => api<Port[]>(`/projects/${projectId}/hosts/${hostId}/ports`),
    enabled: !!hostId,
  });

  return (
    <div className="grid gap-2 sm:grid-cols-2">
      <div>
        <label htmlFor={`${idPrefix}-host`} className="mb-1 block text-xs font-medium text-muted">
          {hostLabel}
        </label>
        <AsyncSelect
          id={`${idPrefix}-host`}
          ariaLabel={hostLabel}
          value={hostId}
          onChange={(id) => onChange({ hostId: id, portId: "" })}
          emptyLabel={t("labels.none")}
          searchPlaceholder={t("labels.search")}
          queryKey={["hosts", projectId, "options"]}
          fetchOptions={async (q) =>
            (await api<Page<Host>>(`/projects/${projectId}/hosts${qs({ q, limit: 50 })}`)).items.map(hostOption)
          }
          selected={selectedHost.data ?? null}
        />
      </div>
      <div>
        <label htmlFor={`${idPrefix}-port`} className="mb-1 block text-xs font-medium text-muted">
          {portLabel}
        </label>
        <Select
          id={`${idPrefix}-port`}
          value={portId}
          disabled={!hostId}
          onChange={(e) => onChange({ hostId, portId: e.target.value })}
        >
          <option value="">{wholeHostLabel}</option>
          {(ports.data ?? []).map((p) => (
            <option key={p.id} value={p.id}>
              {p.number}/{p.protocol}
              {p.service?.name ? ` — ${p.service.name}` : ""}
            </option>
          ))}
        </Select>
      </div>
    </div>
  );
}
