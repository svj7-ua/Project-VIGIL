import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Checkbox, Input } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { upload } from "../../lib/api";
import { useErrorText } from "../../lib/errors";
import { invalidateProjectData } from "../../lib/hooks";
import type { components } from "../../lib/api-types";

type Preview = components["schemas"]["PreviewOut"];
type Applied = components["schemas"]["ApplyOut"];

/**
 * Import the result of an Nmap scan (XML, `nmap -oX`). VIGIL never runs Nmap: it only reads the
 * file you upload. Step 1 analyses it (nothing is written); step 2 imports the chosen hosts.
 */
export function NmapImportDialog({ projectId, onClose }: { projectId: string; onClose: () => void }) {
  const { t } = useTranslation(["hosts", "common"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  const base = `/projects/${projectId}/imports/nmap`;
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [chosen, setChosen] = useState<Set<string>>(new Set());
  const [createHosts, setCreateHosts] = useState(true);
  const [result, setResult] = useState<Applied | null>(null);

  const analyse = useMutation({
    mutationFn: () => {
      const form = new FormData();
      form.set("file", file as File);
      return upload<Preview>(`${base}/preview`, form);
    },
    onSuccess: (data) => {
      setPreview(data);
      setChosen(new Set(data.hosts.map((h) => h.address)));
    },
  });

  const run = useMutation({
    mutationFn: () => {
      const form = new FormData();
      form.set("file", file as File);
      for (const address of chosen) form.append("addresses", address);
      form.set("create_hosts", String(createHosts));
      return upload<Applied>(`${base}/apply`, form);
    },
    onSuccess: async (data) => {
      setResult(data);
      await invalidateProjectData(qc, projectId);
    },
  });

  const toggle = (address: string) =>
    setChosen((prev) => {
      const next = new Set(prev);
      if (next.has(address)) next.delete(address);
      else next.add(address);
      return next;
    });

  const error = analyse.error ?? run.error;

  return (
    <Modal title={t("hosts:nmap.title")} onClose={onClose} wide>
      <div className="space-y-3">
        {error && <Alert>{errorText(error)}</Alert>}

        {result ? (
          <>
            <Alert tone="success">{t("hosts:nmap.done")}</Alert>
            <ul className="space-y-1 text-sm">
              <li>{t("hosts:nmap.result.hostsCreated", { count: result.hosts_created })}</li>
              <li>{t("hosts:nmap.result.hostsUpdated", { count: result.hosts_updated })}</li>
              {result.hosts_skipped > 0 && <li>{t("hosts:nmap.result.hostsSkipped", { count: result.hosts_skipped })}</li>}
              <li>{t("hosts:nmap.result.portsCreated", { count: result.ports_created })}</li>
              <li>{t("hosts:nmap.result.portsUpdated", { count: result.ports_updated })}</li>
              <li>{t("hosts:nmap.result.portsUnchanged", { count: result.ports_unchanged })}</li>
            </ul>
            <div className="flex justify-end">
              <Button variant="primary" onClick={onClose}>
                {t("common:actions.close")}
              </Button>
            </div>
          </>
        ) : !preview ? (
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              if (file) analyse.mutate();
            }}
          >
            <p className="text-sm text-muted">{t("hosts:nmap.intro")}</p>
            <p className="rounded border border-border bg-surface-2 px-2 py-1 font-mono text-xs">
              nmap -sV -O -oX {t("hosts:nmap.exampleFile")} &lt;{t("hosts:nmap.exampleTarget")}&gt;
            </p>
            <div>
              <label htmlFor="nmap-file" className="mb-1 block text-xs font-medium text-muted">
                {t("hosts:nmap.file")}
              </label>
              <Input
                id="nmap-file"
                type="file"
                accept=".xml,text/xml,application/xml"
                onChange={(e) => {
                  analyse.reset();
                  setFile(e.target.files?.[0] ?? null);
                }}
              />
              <p className="mt-1 text-xs text-muted">{t("hosts:nmap.neverRuns")}</p>
            </div>
            <div className="flex justify-end gap-2">
              <Button onClick={onClose}>{t("common:actions.cancel")}</Button>
              <Button type="submit" variant="primary" disabled={!file || analyse.isPending}>
                {analyse.isPending ? t("hosts:nmap.analysing") : t("hosts:nmap.analyse")}
              </Button>
            </div>
          </form>
        ) : (
          <>
            <p className="text-sm text-muted">{t("hosts:nmap.pick")}</p>
            <div className="max-h-80 overflow-auto rounded border border-border">
              <table className="w-full text-sm">
                <caption className="sr-only">{t("hosts:nmap.title")}</caption>
                <thead className="sticky top-0 bg-surface-2 text-left text-xs text-muted">
                  <tr>
                    <th className="px-2 py-1.5" scope="col">
                      <span className="sr-only">{t("hosts:nmap.import")}</span>
                    </th>
                    <th className="px-2 py-1.5" scope="col">{t("hosts:nmap.columns.host")}</th>
                    <th className="px-2 py-1.5" scope="col">{t("hosts:nmap.columns.os")}</th>
                    <th className="px-2 py-1.5" scope="col">{t("hosts:nmap.columns.ports")}</th>
                  </tr>
                </thead>
                <tbody>
                  {preview.hosts.map((h) => (
                    <tr key={h.address} className="border-t border-border align-top">
                      <td className="px-2 py-1.5">
                        <input
                          type="checkbox"
                          className="h-4 w-4 accent-[#2dd4a7]"
                          aria-label={t("hosts:nmap.selectHost", { address: h.address })}
                          checked={chosen.has(h.address)}
                          onChange={() => toggle(h.address)}
                        />
                      </td>
                      <td className="px-2 py-1.5">
                        <div className="font-mono">{h.address}</div>
                        <div className="text-xs text-muted">{h.hostname ?? "—"}</div>
                        <div className="mt-0.5 flex flex-wrap gap-1 text-xs">
                          <span>{h.exists ? t("hosts:nmap.exists") : t("hosts:nmap.isNew")}</span>
                          {h.in_scope === false && (
                            <span className="font-medium text-sev-high">⚠ {t("hosts:nmap.outOfScope")}</span>
                          )}
                        </div>
                      </td>
                      <td className="px-2 py-1.5 text-muted">{h.os_name ?? "—"}</td>
                      <td className="px-2 py-1.5 text-xs">
                        {t("hosts:nmap.portCounts", {
                          total: h.ports_total,
                          created: h.ports_new,
                          changed: h.ports_changed,
                        })}
                        {h.ports_skipped > 0 && (
                          <div className="text-muted">{t("hosts:nmap.skippedPorts", { count: h.ports_skipped })}</div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {preview.skipped_hosts > 0 && (
              <p className="text-xs text-muted">{t("hosts:nmap.skippedHosts", { count: preview.skipped_hosts })}</p>
            )}
            <Checkbox
              id="nmap-create"
              label={t("hosts:nmap.createHosts")}
              checked={createHosts}
              onChange={(e) => setCreateHosts(e.target.checked)}
            />
            <div className="flex justify-end gap-2">
              <Button
                onClick={() => {
                  setPreview(null);
                  analyse.reset();
                  run.reset();
                }}
              >
                {t("common:actions.back")}
              </Button>
              <Button onClick={onClose}>{t("common:actions.cancel")}</Button>
              <Button
                variant="primary"
                disabled={chosen.size === 0 || run.isPending}
                onClick={() => run.mutate()}
              >
                {run.isPending ? t("hosts:nmap.importing") : t("hosts:nmap.importN", { count: chosen.size })}
              </Button>
            </div>
          </>
        )}
      </div>
    </Modal>
  );
}
