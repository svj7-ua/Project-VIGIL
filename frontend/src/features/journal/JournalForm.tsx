import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { HostPortSelect } from "../../components/HostPortSelect";
import { HelpButton } from "../../components/help/HelpButton";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Checkbox, Field, Input, Select, Textarea } from "../../components/ui/Field";
import { Modal } from "../../components/ui/Modal";
import { findTool, TOOLS } from "../../knowledge";
import { api, send, upload } from "../../lib/api";
import { fromLocalInput, parseTags, toLocalInput } from "../../lib/datetime";
import { useErrorText } from "../../lib/errors";
import { invalidateProjectData } from "../../lib/hooks";
import { JOURNAL_CATEGORIES } from "../../lib/types";
import type { Credential, Finding, JournalCategories, JournalEntry, Page, Vulnerability } from "../../lib/types";

const schema = z.object({
  title: z.string().trim().min(1, "required").max(200, "invalid"),
  description: z.string().max(50000, "invalid"),
  occurred_at: z.string().min(1, "required").refine((v) => !Number.isNaN(new Date(v).getTime()), "invalid"),
  category: z.string().trim().min(1, "required").max(64, "invalid"),
  custom_category: z.string().trim().max(64, "invalid"),
  tool: z.string().trim().max(128, "invalid"),
  host_id: z.string(),
  port_id: z.string(),
  vulnerability_id: z.string(),
  finding_id: z.string(),
  credential_id: z.string(),
  command: z.string().max(20000, "invalid"),
  output: z.string().max(200000, "invalid"),
  findings: z.string().max(50000, "invalid"),
  tags: z.string().max(1000, "invalid").refine((v) => v.split(",").every((x) => x.trim().length <= 40), "invalid"),
  in_report: z.boolean(),
});

/** Extensions the server accepts (see backend core/uploads.py). */
export const ATTACHMENT_ACCEPT = ".png,.jpg,.jpeg,.gif,.webp,.pdf,.zip,.pcap,.pcapng,.txt,.log,.md,.csv,.json";
const IMAGE_EXT: Record<string, string> = { "image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp" };

/**
 * Clipboard images arrive as "image.png" (or with no name at all): give each a readable,
 * unique name so several pasted screenshots can be told apart.
 */
export function nameScreenshot(file: File, index = 0, now = new Date()): File {
  const ext = IMAGE_EXT[file.type];
  if (!ext || (file.name && !/^image\.(png|jpe?g|gif|webp)$/i.test(file.name))) return file;
  const pad = (n: number) => String(n).padStart(2, "0");
  const stamp = `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}-${pad(now.getHours())}${pad(now.getMinutes())}${pad(now.getSeconds())}`;
  return new File([file], `screenshot-${stamp}${index ? `-${index + 1}` : ""}.${ext}`, { type: file.type });
}

function PendingThumb({ file }: { file: File }) {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!(file.type in IMAGE_EXT) || typeof URL.createObjectURL !== "function") return;
    const u = URL.createObjectURL(file);
    setUrl(u);
    return () => URL.revokeObjectURL(u);
  }, [file]);
  return url ? <img src={url} alt={file.name} className="h-12 w-16 shrink-0 rounded border border-border object-cover" /> : null;
}
type Values = z.infer<typeof schema>;

export interface JournalDefaults {
  host_id?: string;
  port_id?: string;
  vulnerability_id?: string;
  finding_id?: string;
  credential_id?: string;
  category?: string;
  tool?: string;
}

interface Props {
  projectId: string;
  entry?: JournalEntry;
  defaults?: JournalDefaults;
  onClose: () => void;
}

function useOptions<T>(projectId: string, kind: string, path: string) {
  return useQuery({
    queryKey: [kind, projectId, "options"],
    queryFn: () => api<Page<T>>(`/projects/${projectId}/${path}?limit=200`),
  });
}

export function JournalForm({ projectId, entry: initial, defaults = {}, onClose }: Props) {
  const { t } = useTranslation(["journal", "common", "validation"]);
  const errorText = useErrorText();
  const qc = useQueryClient();
  // After a create whose attachments failed, the form keeps working on the saved entry.
  const [entry, setEntry] = useState(initial);
  const [pending, setPending] = useState<File[]>([]);
  const [removed, setRemoved] = useState<Set<string>>(new Set());
  const [partial, setPartial] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  const categories = useQuery({
    queryKey: ["journal-categories", projectId],
    queryFn: () => api<JournalCategories>(`/projects/${projectId}/journal/categories`),
  });
  const vulnerabilities = useOptions<Vulnerability>(projectId, "vulnerabilities", "vulnerabilities");
  const findings = useOptions<Finding>(projectId, "findings", "findings");
  const credentials = useOptions<Credential>(projectId, "credentials", "credentials");

  const {
    register,
    control,
    handleSubmit,
    watch,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      title: entry?.title ?? "",
      description: entry?.description ?? "",
      occurred_at: toLocalInput(entry?.occurred_at ?? new Date()),
      category: entry?.category ?? defaults.category ?? "other",
      custom_category: "",
      tool: entry?.tool ?? defaults.tool ?? "",
      host_id: entry?.host_id ?? defaults.host_id ?? "",
      port_id: entry?.port_id ?? defaults.port_id ?? "",
      vulnerability_id: entry?.vulnerability_id ?? defaults.vulnerability_id ?? "",
      finding_id: entry?.finding_id ?? defaults.finding_id ?? "",
      credential_id: entry?.credential_id ?? defaults.credential_id ?? "",
      command: entry?.command ?? "",
      output: entry?.output ?? "",
      findings: entry?.findings ?? "",
      tags: entry?.tags.join(", ") ?? "",
      in_report: entry?.in_report ?? true,
    },
  });

  const tool = watch("tool");
  const category = watch("category");
  const customCategory = watch("custom_category");
  const known = findTool(tool);

  const save = useMutation({
    mutationFn: async (f: Values) => {
      const body = {
        title: f.title,
        description: f.description,
        occurred_at: fromLocalInput(f.occurred_at),
        category: f.custom_category || f.category,
        tool: f.tool || null,
        command: f.command || null,
        output: f.output || null,
        findings: f.findings,
        tags: parseTags(f.tags),
        in_report: f.in_report,
        host_id: f.host_id || null,
        port_id: f.port_id || null,
        vulnerability_id: f.vulnerability_id || null,
        finding_id: f.finding_id || null,
        credential_id: f.credential_id || null,
      };
      const saved = entry
        ? await send<JournalEntry>("PATCH", `/projects/${projectId}/journal/${entry.id}`, body)
        : await send<JournalEntry>("POST", `/projects/${projectId}/journal`, body);
      setEntry(saved);
      const base = `/projects/${projectId}/journal/${saved.id}/attachments`;
      let failed = false;
      const stillThere = new Set<string>(); // deletions that did not go through
      for (const id of removed) {
        try {
          await send("DELETE", `${base}/${id}`);
        } catch {
          failed = true;
          stillThere.add(id);
        }
      }
      const left: File[] = [];
      for (const file of pending) {
        const form = new FormData();
        form.append("file", file);
        try {
          await upload(base, form);
        } catch {
          failed = true;
          left.push(file);
        }
      }
      if (failed) {
        // Show what the server really holds now, not the pre-upload/pre-delete response.
        try {
          setEntry(await api<JournalEntry>(`/projects/${projectId}/journal/${saved.id}`));
        } catch {
          /* keep the saved copy; the next save re-syncs */
        }
      }
      return { failed, left, stillThere };
    },
    onSuccess: async ({ failed, left, stillThere }) => {
      await invalidateProjectData(qc, projectId);
      if (failed) {
        setPending(left);
        setRemoved(stillThere);
        setPartial(true);
        return;
      }
      onClose();
    },
  });

  const [dragging, setDragging] = useState(false);
  const addFiles = (files: File[]) => {
    if (files.length) setPending((p) => [...p, ...files.map((f, i) => nameScreenshot(f, p.length + i))]);
  };
  // Ctrl+V of a screenshot anywhere in the form. Text pastes are left alone.
  const onPaste = (event: React.ClipboardEvent) => {
    // Text copied from a terminal or a page can carry a picture of itself: paste it as text.
    if (event.clipboardData?.getData("text/plain")) return;
    const files = Array.from(event.clipboardData?.files ?? []);
    if (!files.length) return;
    event.preventDefault();
    addFiles(files);
  };

  const categoryOptions = [...JOURNAL_CATEGORIES, ...(categories.data?.custom ?? [])];
  if (category && !categoryOptions.includes(category)) categoryOptions.push(category);
  const label = (c: string) => ((JOURNAL_CATEGORIES as readonly string[]).includes(c) ? t(`journal:category.${c}`) : c);
  const existing = (entry?.attachments ?? []).filter((a) => !removed.has(a.id));
  const toRemove = (entry?.attachments ?? []).filter((a) => removed.has(a.id));

  return (
    <Modal title={entry ? t("journal:edit") : t("journal:new")} onClose={onClose} wide>
      <form className="space-y-3" noValidate onPaste={onPaste} onSubmit={handleSubmit((f) => save.mutate(f))}>
        {save.error && <Alert>{errorText(save.error)}</Alert>}
        {partial && !save.error && <Alert>{t("journal:attachmentFailed")}</Alert>}

        <Field label={t("journal:fields.title")} htmlFor="j-title" error={errors.title?.message}>
          <Input id="j-title" {...register("title")} />
        </Field>

        <div className="grid gap-3 sm:grid-cols-3">
          <Field label={t("journal:fields.occurredAt")} htmlFor="j-when" error={errors.occurred_at?.message}>
            <Input id="j-when" type="datetime-local" {...register("occurred_at")} />
          </Field>
          <Field label={t("journal:fields.category")} htmlFor="j-cat" error={errors.category?.message}>
            <Select id="j-cat" {...register("category")}>
              {categoryOptions.map((c) => (
                <option key={c} value={c}>
                  {label(c)}
                </option>
              ))}
            </Select>
          </Field>
          <Field
            label={t("journal:fields.customCategory")}
            htmlFor="j-custom"
            hint={t("journal:fields.customCategoryHint")}
            error={errors.custom_category?.message}
          >
            <Input id="j-custom" {...register("custom_category")} />
          </Field>
        </div>

        <Field label={t("journal:fields.tool")} htmlFor="j-tool" error={errors.tool?.message}>
          <div className="flex items-center gap-2">
            <Input id="j-tool" list="j-tools" autoComplete="off" {...register("tool")} />
            <datalist id="j-tools">
              {TOOLS.map((x) => (
                <option key={x.id} value={x.name} />
              ))}
            </datalist>
            <HelpButton
              subject={known?.name ?? t("journal:fields.tool")}
              target={
                known
                  ? { kind: "tool", toolId: known.id }
                  : { kind: "context", subject: t("journal:fields.tool"), info: { category: customCategory || category, tool } }
              }
            />
          </div>
        </Field>

        <Controller
          control={control}
          name="host_id"
          render={({ field: host }) => (
            <Controller
              control={control}
              name="port_id"
              render={({ field: port }) => (
                <HostPortSelect
                  projectId={projectId}
                  idPrefix="j"
                  hostId={host.value}
                  portId={port.value}
                  hostLabel={t("journal:fields.host")}
                  portLabel={t("journal:fields.port")}
                  wholeHostLabel={t("journal:fields.wholeHost")}
                  onChange={({ hostId, portId }) => {
                    host.onChange(hostId);
                    port.onChange(portId);
                  }}
                />
              )}
            />
          )}
        />

        <div className="grid gap-3 sm:grid-cols-3">
          <Field label={t("journal:fields.vulnerability")} htmlFor="j-vuln">
            <Select id="j-vuln" {...register("vulnerability_id")}>
              <option value="">{t("journal:fields.none")}</option>
              {entry?.vulnerability_id && !vulnerabilities.data?.items.some((v) => v.id === entry.vulnerability_id) && (
                <option value={entry.vulnerability_id}>{t("journal:fields.linkedOther")}</option>
              )}
              {(vulnerabilities.data?.items ?? []).map((v) => (
                <option key={v.id} value={v.id}>
                  {v.title}
                </option>
              ))}
            </Select>
          </Field>
          <Field label={t("journal:fields.finding")} htmlFor="j-finding">
            <Select id="j-finding" {...register("finding_id")}>
              <option value="">{t("journal:fields.none")}</option>
              {entry?.finding_id && !findings.data?.items.some((f) => f.id === entry.finding_id) && (
                <option value={entry.finding_id}>{t("journal:fields.linkedOther")}</option>
              )}
              {(findings.data?.items ?? []).map((f) => (
                <option key={f.id} value={f.id}>
                  {f.title}
                </option>
              ))}
            </Select>
          </Field>
          <Field label={t("journal:fields.credential")} htmlFor="j-cred">
            <Select id="j-cred" {...register("credential_id")}>
              <option value="">{t("journal:fields.none")}</option>
              {entry?.credential_id && !credentials.data?.items.some((c) => c.id === entry.credential_id) && (
                <option value={entry.credential_id}>{t("journal:fields.linkedOther")}</option>
              )}
              {(credentials.data?.items ?? []).map((c) => (
                <option key={c.id} value={c.id}>
                  {c.username || c.kind}
                  {c.target_label ? ` @ ${c.target_label}` : ""}
                </option>
              ))}
            </Select>
          </Field>
        </div>

        <Field label={t("journal:fields.description")} htmlFor="j-desc" error={errors.description?.message}>
          <Textarea id="j-desc" rows={3} {...register("description")} />
        </Field>
        <Field label={t("journal:fields.command")} htmlFor="j-cmd" error={errors.command?.message}>
          <Textarea id="j-cmd" rows={2} className="font-mono text-xs" spellCheck={false} {...register("command")} />
        </Field>
        <Field label={t("journal:fields.output")} htmlFor="j-out" error={errors.output?.message}>
          <Textarea id="j-out" rows={5} className="font-mono text-xs" spellCheck={false} {...register("output")} />
        </Field>
        <Field label={t("journal:fields.findings")} htmlFor="j-find" error={errors.findings?.message}>
          <Textarea id="j-find" rows={3} {...register("findings")} />
        </Field>
        <Field label={t("journal:fields.tags")} htmlFor="j-tags" hint={t("journal:fields.tagsHint")} error={errors.tags?.message}>
          <Input id="j-tags" {...register("tags")} />
        </Field>

        <Checkbox id="j-in-report" label={t("journal:fields.inReport")} {...register("in_report")} />

        <div
          data-testid="journal-dropzone"
          className={`rounded border-2 border-dashed p-2 ${dragging ? "border-accent bg-accent-dim" : "border-border"}`}
          onDragOver={(event) => {
            if (!event.dataTransfer?.types.includes("Files")) return;
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={(event) => {
            // Moving over a child element also fires dragleave: only reset when leaving the zone.
            if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false);
          }}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            addFiles(Array.from(event.dataTransfer?.files ?? []));
          }}
        >
          <div className="mb-1 flex items-center justify-between">
            <span className="text-xs font-medium text-muted">{t("journal:fields.attachments")}</span>
            <Button small onClick={() => fileInput.current?.click()}>
              {t("journal:fields.addFiles")}
            </Button>
          </div>
          <input
            ref={fileInput}
            type="file"
            multiple
            hidden
            accept={ATTACHMENT_ACCEPT}
            aria-label={t("journal:fields.addFiles")}
            onChange={(e) => {
              addFiles(Array.from(e.target.files ?? []));
              e.target.value = "";
            }}
          />
          <p className="mb-1 text-xs text-muted">{t("journal:fields.attachmentsHint")}</p>
          <ul className="space-y-1 text-sm">
            {existing.map((a) => (
              <li key={a.id} className="flex items-center justify-between gap-2 rounded border border-border px-2 py-1">
                {a.previewable && entry && (
                  <img
                    src={`/api/projects/${projectId}/journal/${entry.id}/attachments/${a.id}/file?inline=true`}
                    alt=""
                    className="h-12 w-16 shrink-0 rounded border border-border object-cover"
                  />
                )}
                <span className="min-w-0 flex-1 truncate">{a.original_filename}</span>
                <Button small variant="ghost" onClick={() => setRemoved((r) => new Set(r).add(a.id))}>
                  {t("journal:fields.remove")}
                </Button>
              </li>
            ))}
            {toRemove.map((a) => (
              <li key={a.id} className="flex items-center justify-between rounded border border-dashed border-sev-critical/60 px-2 py-1 text-muted">
                <span className="truncate line-through">{a.original_filename}</span>
                <span className="text-xs">{t("journal:fields.willRemove")}</span>
              </li>
            ))}
            {pending.map((f, i) => (
              <li key={`${f.name}-${i}`} className="flex items-center justify-between gap-2 rounded border border-border px-2 py-1">
                <PendingThumb file={f} />
                <span className="min-w-0 flex-1 truncate">{f.name}</span>
                <span className="text-xs text-muted">{t("journal:fields.pending")}</span>
                <Button small variant="ghost" onClick={() => setPending((p) => p.filter((_, j) => j !== i))}>
                  {t("journal:fields.remove")}
                </Button>
              </li>
            ))}
          </ul>
        </div>

        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("common:actions.cancel")}</Button>
          <Button type="submit" variant="primary" disabled={save.isPending}>
            {save.isPending ? t("journal:saving") : t("common:actions.save")}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
