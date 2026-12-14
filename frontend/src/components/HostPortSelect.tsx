import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { api } from "../lib/api";
import type { Host, Page, Port } from "../lib/types";
import { Select } from "./ui/Field";

/** The project's hosts (up to 200) for selectors. */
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
  const hosts = useProjectHosts(projectId);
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
        <Select
          id={`${idPrefix}-host`}
          value={hostId}
          onChange={(e) => onChange({ hostId: e.target.value, portId: "" })}
        >
          <option value="">{t("labels.none")}</option>
          {(hosts.data?.items ?? []).map((h) => (
            <option key={h.id} value={h.id}>
              {h.name}
              {h.ip_address ? ` (${h.ip_address})` : ""}
            </option>
          ))}
        </Select>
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
