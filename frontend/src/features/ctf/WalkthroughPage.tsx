import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import { Markdown } from "../../components/Markdown";
import { RequireProject } from "../../components/RequireProject";
import { Button } from "../../components/ui/Button";
import { Checkbox } from "../../components/ui/Field";
import { Loading, PageHeader, QueryError } from "../../components/ui/States";
import { api } from "../../lib/api";
import { formatDate, formatDateTime } from "../../lib/format";
import { JOURNAL_CATEGORIES } from "../../lib/types";
import type { JournalEntry, Project, Walkthrough } from "../../lib/types";

export interface WalkthroughOptions {
  showFlags: boolean;
  credentials: boolean;
  timestamps: boolean;
  overview: boolean;
}

const lines = (text: string) =>
  text
    .split("\n")
    .map((l) => l.replace(/^\s*[-*•]\s*/, "").trim())
    .filter(Boolean);

const REDACTED = "[flag redacted]";

/** Hides every recorded flag value inside free text (commands, output, notes) unless the reader chose to show them. */
export function flagRedactor(flags: { value: string }[], show: boolean): (text: string) => string {
  const values = show ? [] : flags.map((f) => f.value.trim()).filter(Boolean).sort((a, b) => b.length - a.length);
  if (!values.length) return (text) => text;
  return (text) => values.reduce((out, v) => out.split(v).join(REDACTED), text);
}

/** A terminal window like the ones in published write-ups: the command, then what it printed. */
export function Terminal({ command, output }: { command?: string | null; output?: string | null }) {
  return (
    <div className="wt-terminal">
      <div className="wt-dots" aria-hidden="true">
        <span />
        <span />
        <span />
      </div>
      <pre>
        {command && (
          <>
            <span className="wt-prompt">$ </span>
            {command}
            {output ? "\n\n" : ""}
          </>
        )}
        {output}
      </pre>
    </div>
  );
}

function Entry({
  projectId,
  entry: e,
  options,
  redact,
}: {
  projectId: string;
  entry: JournalEntry;
  options: WalkthroughOptions;
  redact: (text: string) => string;
}) {
  const { t } = useTranslation("ctf");
  const base = `/api/projects/${projectId}/journal/${e.id}/attachments`;
  const images = e.attachments.filter((a) => a.previewable);
  const files = e.attachments.filter((a) => !a.previewable);
  return (
    <article className="wt-entry">
      <h3>{redact(e.title)}</h3>
      {(options.timestamps || e.tool || e.target_label) && (
        <p className="wt-meta">
          {options.timestamps && <time dateTime={e.occurred_at}>{formatDateTime(e.occurred_at)}</time>}
          {e.tool && <span>{e.tool}</span>}
          {e.target_label && (
            <span className="font-mono">
              {e.target_label}
              {e.port_label ? `:${e.port_label}` : ""}
            </span>
          )}
        </p>
      )}
      {e.description && <Markdown>{redact(e.description)}</Markdown>}
      {(e.command || e.output) && (
        <Terminal command={e.command && redact(e.command)} output={e.output && redact(e.output)} />
      )}
      {images.map((a) => (
        <figure key={a.id} className="wt-figure">
          <img src={`${base}/${a.id}/file?inline=true`} alt={a.original_filename} />
          <figcaption>{a.original_filename}</figcaption>
        </figure>
      ))}
      {e.findings && (
        <div className="wt-callout">
          <strong>{t("walkthrough.keyFinding")}</strong>
          <Markdown>{redact(e.findings)}</Markdown>
        </div>
      )}
      {files.length > 0 && (
        <p className="wt-meta">
          {t("walkthrough.attachedFiles")}: {files.map((a) => a.original_filename).join(", ")}
        </p>
      )}
    </article>
  );
}

/** The report itself: also used on its own (printed) and by the tests. */
export function WalkthroughDocument({ data, options }: { data: Walkthrough; options: WalkthroughOptions }) {
  const { t } = useTranslation(["ctf", "journal"]);
  const p = data.project;
  const required = lines(p.skills_required);
  const learned = lines(p.skills_learned);
  const sectionTitle = (key: string) => t(`ctf:walkthrough.sections.${key}`);
  const redact = flagRedactor(data.flags, options.showFlags);
  const fields: [string, string | null | undefined][] = [
    [t("ctf:walkthrough.date"), formatDate(data.generated_at)],
    [t("ctf:walkthrough.platform"), p.ctf_platform],
    [t("ctf:walkthrough.os"), p.ctf_os],
    [t("ctf:walkthrough.machineAuthor"), p.ctf_author],
    [t("ctf:walkthrough.client"), p.is_ctf ? null : p.client],
  ];

  return (
    <div className="wt-doc">
      <header className="wt-cover">
        <div className="wt-badge" aria-hidden="true">
          {p.name.slice(0, 1).toUpperCase()}
        </div>
        <div>
          <p className="wt-kicker">{p.is_ctf ? t("ctf:walkthrough.kickerCtf") : t("ctf:walkthrough.kicker")}</p>
          <h1>{p.name}</h1>
          <dl>
            {fields
              .filter(([, v]) => v)
              .map(([k, v]) => (
                <div key={k}>
                  <dt>{k}</dt>
                  <dd>{v}</dd>
                </div>
              ))}
            {p.ctf_difficulty && (
              <div>
                <dt>{t("ctf:walkthrough.difficulty")}</dt>
                <dd className={`wt-diff wt-diff-${p.ctf_difficulty}`}>{t(`projects:ctf.difficulties.${p.ctf_difficulty}`)}</dd>
              </div>
            )}
          </dl>
        </div>
      </header>

      {(p.synopsis || p.description) && (
        <section>
          <h2>{t("ctf:walkthrough.synopsis")}</h2>
          <Markdown>{p.synopsis || p.description}</Markdown>
        </section>
      )}
      {required.length > 0 && (
        <section>
          <h2 className="wt-h2-small">{t("ctf:walkthrough.skillsRequired")}</h2>
          <ul className="wt-list">
            {required.map((s, i) => (
              <li key={`${i}-${s}`}>{s}</li>
            ))}
          </ul>
        </section>
      )}
      {learned.length > 0 && (
        <section>
          <h2 className="wt-h2-small">{t("ctf:walkthrough.skillsLearned")}</h2>
          <ul className="wt-list">
            {learned.map((s, i) => (
              <li key={`${i}-${s}`}>{s}</li>
            ))}
          </ul>
        </section>
      )}

      {options.overview && data.hosts.some((h) => h.ports.length) && (
        <section>
          <h2>{t("ctf:walkthrough.overview")}</h2>
          {data.hosts
            .filter((h) => h.ports.length)
            .map((h) => (
              <div key={h.id} className="wt-host">
                <p className="wt-meta">
                  <strong>{h.name}</strong> {h.ip_address && <span className="font-mono">{h.ip_address}</span>} {h.os_name && <span>{h.os_name}</span>}
                </p>
                <table className="wt-table">
                  <thead>
                    <tr>
                      <th>{t("ctf:walkthrough.port")}</th>
                      <th>{t("ctf:walkthrough.state")}</th>
                      <th>{t("ctf:walkthrough.service")}</th>
                      <th>{t("ctf:walkthrough.version")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {h.ports.map((port) => (
                      <tr key={`${port.number}/${port.protocol}`}>
                        <td className="font-mono">
                          {port.number}/{port.protocol}
                        </td>
                        <td>{port.state}</td>
                        <td>{port.service ?? ""}</td>
                        <td>{[port.product, port.version].filter(Boolean).join(" ")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ))}
        </section>
      )}

      {data.sections.map((s) => (
        <section key={s.key}>
          <h2>{sectionTitle(s.key)}</h2>
          {s.entries.map((e) => (
            <Entry key={e.id} projectId={p.id} entry={e} options={options} redact={redact} />
          ))}
        </section>
      ))}

      {data.flags.length > 0 && (
        <section>
          <h2>{t("ctf:walkthrough.flags")}</h2>
          <table className="wt-table">
            <thead>
              <tr>
                <th>{t("ctf:flags.fields.kind")}</th>
                <th>{t("ctf:flags.fields.location")}</th>
                <th>{t("ctf:flags.fields.capturedAt")}</th>
                {options.showFlags && <th>{t("ctf:flags.fields.value")}</th>}
              </tr>
            </thead>
            <tbody>
              {data.flags.map((f) => (
                <tr key={f.id}>
                  <td>
                    {t(`ctf:flags.kind.${f.kind}`)}
                    {f.name ? ` (${f.name})` : ""}
                  </td>
                  <td className="font-mono">{redact(f.location)}</td>
                  <td>{formatDateTime(f.captured_at)}</td>
                  {options.showFlags && <td className="font-mono">{f.value}</td>}
                </tr>
              ))}
            </tbody>
          </table>
          {data.flags
            .filter((f) => f.method)
            .map((f) => (
              <div key={f.id} className="wt-entry">
                <h3>{t("ctf:walkthrough.howFlag", { name: f.name || t(`ctf:flags.kind.${f.kind}`) })}</h3>
                <Markdown>{redact(f.method)}</Markdown>
              </div>
            ))}
        </section>
      )}

      {options.credentials && data.credentials.length > 0 && (
        <section>
          <h2>{t("ctf:walkthrough.credentials")}</h2>
          <table className="wt-table">
            <thead>
              <tr>
                <th>{t("ctf:walkthrough.user")}</th>
                <th>{t("ctf:walkthrough.secret")}</th>
                <th>{t("ctf:walkthrough.where")}</th>
              </tr>
            </thead>
            <tbody>
              {data.credentials.map((c) => (
                <tr key={c.id}>
                  <td className="font-mono">{c.username}</td>
                  <td className="font-mono">{c.secret}</td>
                  <td>{[c.source, c.target_label].filter(Boolean).join(" · ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      {data.sections.length === 0 && <p className="wt-meta">{t("ctf:walkthrough.noEntries")}</p>}
    </div>
  );
}

function Report({ project }: { project: Project }) {
  const { t } = useTranslation(["ctf", "journal"]);
  const [options, setOptions] = useState<WalkthroughOptions>({
    showFlags: false,
    credentials: project.is_ctf,
    timestamps: false,
    overview: true,
  });
  const query = useQuery({
    queryKey: ["walkthrough", project.id],
    queryFn: () => api<Walkthrough>(`/projects/${project.id}/walkthrough`),
  });
  const toggle = (key: keyof WalkthroughOptions) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setOptions((o) => ({ ...o, [key]: e.target.checked }));

  if (query.isPending) return <Loading />;
  if (query.isError) return <QueryError error={query.error} onRetry={() => void query.refetch()} />;
  const data = query.data;
  const mapping = JOURNAL_CATEGORIES.filter((c) => c !== "other");

  return (
    <>
      <div className="no-print mb-4 space-y-3 rounded-lg border border-border bg-surface p-3">
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
          <Checkbox id="wt-overview" label={t("ctf:walkthrough.options.overview")} checked={options.overview} onChange={toggle("overview")} />
          <Checkbox id="wt-timestamps" label={t("ctf:walkthrough.options.timestamps")} checked={options.timestamps} onChange={toggle("timestamps")} />
          <Checkbox id="wt-flags" label={t("ctf:walkthrough.options.showFlags")} checked={options.showFlags} onChange={toggle("showFlags")} />
          <Checkbox id="wt-creds" label={t("ctf:walkthrough.options.credentials")} checked={options.credentials} onChange={toggle("credentials")} />
          <Button variant="primary" className="ml-auto" onClick={() => window.print()}>
            {t("ctf:walkthrough.print")}
          </Button>
        </div>
        <p className="text-xs text-muted">{t("ctf:walkthrough.printHint")}</p>
        {data.skipped_entries > 0 && <p className="text-xs text-muted">{t("ctf:walkthrough.skipped", { count: data.skipped_entries })}</p>}
        <details className="text-xs text-muted">
          <summary className="cursor-pointer text-accent">{t("ctf:walkthrough.howItWorks")}</summary>
          <p className="mt-1">{t("ctf:walkthrough.howItWorksBody")}</p>
          <ul className="mt-1 list-disc pl-5">
            {mapping.map((c) => (
              <li key={c}>
                {t(`journal:category.${c}`)} → {t(`ctf:walkthrough.sections.${sectionOf(c)}`)}
              </li>
            ))}
          </ul>
        </details>
      </div>
      <WalkthroughDocument data={data} options={options} />
    </>
  );
}

/** Mirrors backend report/walkthrough.py SECTIONS (shown to the user as a legend). */
export function sectionOf(category: string): string {
  switch (category) {
    case "reconnaissance":
    case "enumeration":
    case "scanning":
    case "vulnerability_assessment":
      return "enumeration";
    case "exploitation":
    case "credential_discovery":
      return "foothold";
    case "lateral_movement":
      return "lateral_movement";
    case "privilege_escalation":
      return "privilege_escalation";
    case "post_exploitation":
    case "persistence":
      return "post_exploitation";
    default:
      return "notes";
  }
}

export function WalkthroughPage() {
  const { t } = useTranslation("ctf");
  return (
    <section>
      <div className="no-print">
        <PageHeader title={t("walkthrough.title")} />
      </div>
      <RequireProject>{(p) => <Report key={p.id} project={p} />}</RequireProject>
    </section>
  );
}
