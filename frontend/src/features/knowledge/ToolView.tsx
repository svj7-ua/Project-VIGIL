import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";

import { CopyButton } from "../../components/CopyButton";
import { Alert } from "../../components/ui/Alert";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { resolveRelated } from "../../knowledge";
import type { ToolCommand, ToolEntry, TopicEntry, Ref } from "../../knowledge/types";
import { send } from "../../lib/api";
import { useErrorText } from "../../lib/errors";
import { invalidateProjectData } from "../../lib/hooks";
import { canEditProject } from "../../lib/permissions";
import { extractPlaceholders } from "../../lib/placeholders";
import { useLocalized } from "../../lib/useLocalized";
import type { SavedCommand } from "../../lib/types";
import { useActiveProject } from "../projects/ActiveProject";

function H({ children }: { children: React.ReactNode }) {
  return <h4 className="mt-3 text-xs font-semibold uppercase tracking-wide text-muted">{children}</h4>;
}

export function References({ refs }: { refs: Ref[] }) {
  return (
    <ul className="list-disc space-y-0.5 pl-5 text-sm">
      {refs.map((r) => (
        <li key={r.url}>
          <a className="text-accent underline" href={r.url} target="_blank" rel="noopener noreferrer">
            {r.label}
          </a>
        </li>
      ))}
    </ul>
  );
}

function SaveToLibrary({ tool, command }: { tool: ToolEntry; command: ToolCommand }) {
  const { t } = useTranslation(["knowledge", "common"]);
  const tx = useLocalized();
  const errorText = useErrorText();
  const qc = useQueryClient();
  const { project } = useActiveProject();
  const save = useMutation({
    mutationFn: () =>
      send<SavedCommand>("POST", `/projects/${project?.id}/commands`, {
        name: `${tool.name}: ${tx(command.title)}`.slice(0, 200),
        description: tx(command.purpose).slice(0, 20000),
        tool: tool.name,
        syntax: command.syntax,
        parameters: extractPlaceholders(command.syntax).map((name) => ({ name, description: "", default: "" })),
        expected_output: tx(command.expectedOutput).slice(0, 20000),
        category: tool.phases[0] ?? null,
        tags: [tool.id],
      }),
    onSuccess: () => project && invalidateProjectData(qc, project.id),
  });
  if (!project) return <span className="text-xs text-muted">{t("knowledge:needProject")}</span>;
  if (!canEditProject(project)) return null;
  return (
    <>
      <Button small disabled={save.isPending || save.isSuccess} onClick={() => save.mutate()}>
        {save.isSuccess ? t("knowledge:saved") : t("knowledge:saveToLibrary")}
      </Button>
      {save.error && <Alert>{errorText(save.error)}</Alert>}
    </>
  );
}

/** One command with the seven-part structure: purpose, syntax, parameters, output, interpretation, next steps, references. */
export function CommandHelp({ tool, command, defaultOpen }: { tool: ToolEntry; command: ToolCommand; defaultOpen?: boolean }) {
  const { t } = useTranslation("knowledge");
  const tx = useLocalized();
  return (
    <details open={defaultOpen} className="rounded border border-border bg-surface-2/40 p-3">
      <summary className="cursor-pointer text-sm font-medium">{tx(command.title)}</summary>
      <div className="mt-2 space-y-1 text-sm">
        <H>{t("command.purpose")}</H>
        <p>{tx(command.purpose)}</p>
        <H>{t("command.syntax")}</H>
        <div className="flex items-start gap-2">
          <pre className="min-w-0 flex-1 overflow-x-auto rounded border border-border bg-bg p-2 font-mono text-xs">{command.syntax}</pre>
          <div className="flex shrink-0 flex-col items-end gap-1">
            <CopyButton text={command.syntax} />
            <SaveToLibrary tool={tool} command={command} />
          </div>
        </div>
        <H>{t("command.parameters")}</H>
        <dl className="space-y-1">
          {command.params.map((p) => (
            <div key={p.flag}>
              <dt className="inline font-mono text-xs text-accent">{p.flag}</dt>
              <dd className="ml-2 inline">{tx(p.text)}</dd>
            </div>
          ))}
        </dl>
        <H>{t("command.expected")}</H>
        <p>{tx(command.expectedOutput)}</p>
        <H>{t("command.interpretation")}</H>
        <p>{tx(command.interpretation)}</p>
        <H>{t("command.nextSteps")}</H>
        <ul className="list-disc space-y-0.5 pl-5">
          {command.nextSteps.map((s) => (
            <li key={s.en}>{tx(s)}</li>
          ))}
        </ul>
        <H>{t("command.references")}</H>
        <References refs={command.references?.length ? command.references : tool.references} />
      </div>
    </details>
  );
}

function RelatedLinks({ related, onOpen }: { related: string[]; onOpen: (ref: string) => void }) {
  const tx = useLocalized();
  return (
    <ul className="flex flex-wrap gap-2">
      {related.map((ref) => {
        const found = resolveRelated(ref);
        if (!found) return null;
        const label = found.kind === "tool" ? found.entry.name : tx(found.entry.title);
        return (
          <li key={ref}>
            <button type="button" onClick={() => onOpen(ref)} className="rounded border border-border px-2 py-0.5 text-xs text-accent hover:border-accent">
              {label}
            </button>
          </li>
        );
      })}
    </ul>
  );
}

interface ToolViewProps {
  tool: ToolEntry;
  focusCommandId?: string;
  onOpenRelated: (ref: string) => void;
}

export function ToolView({ tool, focusCommandId, onOpenRelated }: ToolViewProps) {
  const { t } = useTranslation(["knowledge", "journal"]);
  const tx = useLocalized();
  return (
    <div className="space-y-2 text-sm">
      <p className="text-muted">{tx(tool.description)}</p>
      <H>{t("knowledge:sections.purpose")}</H>
      <p>{tx(tool.purpose)}</p>
      <H>{t("knowledge:sections.phases")}</H>
      <div className="flex flex-wrap gap-1">
        {tool.phases.map((p) => (
          <Badge key={p} tone="info">{t(`journal:category.${p}`)}</Badge>
        ))}
      </div>
      <H>{t("knowledge:sections.useCases")}</H>
      <ul className="list-disc space-y-0.5 pl-5">
        {tool.useCases.map((u) => (
          <li key={u.en}>{tx(u)}</li>
        ))}
      </ul>
      <H>{t("knowledge:sections.commands")}</H>
      <div className="space-y-2">
        {tool.commands.map((c) => (
          <CommandHelp key={c.id} tool={tool} command={c} defaultOpen={c.id === focusCommandId} />
        ))}
      </div>
      <H>{t("knowledge:sections.references")}</H>
      <References refs={tool.references} />
      {tool.related.length > 0 && (
        <>
          <H>{t("knowledge:sections.related")}</H>
          <RelatedLinks related={tool.related} onOpen={onOpenRelated} />
        </>
      )}
    </div>
  );
}

export function TopicView({ topic, onOpenRelated }: { topic: TopicEntry; onOpenRelated: (ref: string) => void }) {
  const { t } = useTranslation(["knowledge", "journal"]);
  const tx = useLocalized();
  return (
    <div className="space-y-2 text-sm">
      <p className="text-muted">{tx(topic.summary)}</p>
      <div className="flex flex-wrap gap-1">
        {topic.phases.map((p) => (
          <Badge key={p} tone="info">{t(`journal:category.${p}`)}</Badge>
        ))}
      </div>
      {topic.sections.map((s) => (
        <div key={s.heading.en}>
          <H>{tx(s.heading)}</H>
          <ul className="list-disc space-y-0.5 pl-5">
            {s.items.map((i) => (
              <li key={i.en}>{tx(i)}</li>
            ))}
          </ul>
        </div>
      ))}
      <H>{t("knowledge:sections.references")}</H>
      <References refs={topic.references} />
      {topic.related.length > 0 && (
        <>
          <H>{t("knowledge:sections.related")}</H>
          <RelatedLinks related={topic.related} onOpen={onOpenRelated} />
        </>
      )}
    </div>
  );
}
