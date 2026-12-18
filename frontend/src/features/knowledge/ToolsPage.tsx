import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate, useParams } from "react-router-dom";

import { Badge } from "../../components/ui/Badge";
import { Input, Select } from "../../components/ui/Field";
import { PageHeader } from "../../components/ui/States";
import { getTool, getTopic, TOOLS, TOPICS } from "../../knowledge";
import type { Phase } from "../../knowledge/types";
import { JOURNAL_CATEGORIES } from "../../lib/types";
import { useLocalized } from "../../lib/useLocalized";
import { ToolView, TopicView } from "./ToolView";

const PHASES = JOURNAL_CATEGORIES.filter((c): c is Phase => c !== "other");

function List() {
  const { t } = useTranslation(["knowledge", "journal"]);
  const tx = useLocalized();
  const [q, setQ] = useState("");
  const [phase, setPhase] = useState<Phase | "">("");
  const needle = q.trim().toLowerCase();

  const tools = TOOLS.filter(
    (tool) =>
      (!phase || tool.phases.includes(phase)) &&
      (!needle || [tool.name, tx(tool.summary), tx(tool.description), ...tool.commands.map((c) => c.syntax)].some((s) => s.toLowerCase().includes(needle))),
  );
  const topics = TOPICS.filter(
    (topic) => (!phase || topic.phases.includes(phase)) && (!needle || `${tx(topic.title)} ${tx(topic.summary)}`.toLowerCase().includes(needle)),
  );

  return (
    <>
      <p className="mb-3 text-sm text-muted">{t("knowledge:intro")}</p>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <Input aria-label={t("knowledge:search")} placeholder={t("knowledge:search")} value={q} onChange={(e) => setQ(e.target.value)} className="max-w-xs" />
        <Select aria-label={t("knowledge:sections.phases")} value={phase} onChange={(e) => setPhase(e.target.value as Phase | "")} className="max-w-[16rem]">
          <option value="">{t("knowledge:allPhases")}</option>
          {PHASES.map((p) => (
            <option key={p} value={p}>{t(`journal:category.${p}`)}</option>
          ))}
        </Select>
      </div>
      {tools.length === 0 && topics.length === 0 ? (
        <div className="rounded border border-dashed border-border p-6 text-center text-sm text-muted">{t("knowledge:empty")}</div>
      ) : (
        <>
          <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {tools.map((tool) => (
              <li key={tool.id}>
                <Link to={`/tools/${tool.id}`} className="block h-full rounded-lg border border-border bg-surface p-3 hover:border-accent">
                  <div className="font-medium text-accent">{tool.name}</div>
                  <p className="mt-1 text-sm text-muted">{tx(tool.summary)}</p>
                  <div className="mt-2 flex flex-wrap items-center gap-1">
                    {tool.phases.slice(0, 3).map((p) => (
                      <Badge key={p} tone="info">{t(`journal:category.${p}`)}</Badge>
                    ))}
                    <span className="ml-auto text-xs text-muted">{t("knowledge:commandsCount", { count: tool.commands.length })}</span>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
          {topics.length > 0 && (
            <>
              <h2 className="mb-2 mt-6 font-semibold">{t("knowledge:topic.title")}</h2>
              <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {topics.map((topic) => (
                  <li key={topic.id}>
                    <Link to={`/tools/topic/${topic.id}`} className="block h-full rounded-lg border border-border bg-surface p-3 hover:border-accent">
                      <div className="font-medium text-accent">{tx(topic.title)}</div>
                      <p className="mt-1 text-sm text-muted">{tx(topic.summary)}</p>
                    </Link>
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
    </>
  );
}

function Back() {
  const { t } = useTranslation("knowledge");
  return (
    <Link to="/tools" className="mb-2 inline-block text-xs text-accent underline">
      ← {t("back")}
    </Link>
  );
}

export function ToolsPage() {
  const { t } = useTranslation("knowledge");
  const tx = useLocalized();
  const navigate = useNavigate();
  const { toolId, topicId } = useParams();
  const open = (ref: string) => navigate(ref.startsWith("topic:") ? `/tools/topic/${ref.slice(6)}` : `/tools/${ref}`);

  if (toolId || topicId) {
    const tool = toolId ? getTool(toolId) : undefined;
    const topic = topicId ? getTopic(topicId) : undefined;
    return (
      <section>
        <Back />
        {tool ? (
          <>
            <PageHeader title={tool.name} />
            <ToolView tool={tool} onOpenRelated={open} />
          </>
        ) : topic ? (
          <>
            <PageHeader title={tx(topic.title)} />
            <TopicView topic={topic} onOpenRelated={open} />
          </>
        ) : (
          <>
            <PageHeader title={t("title")} />
            <p className="text-sm text-muted">{t("notFound")}</p>
          </>
        )}
      </section>
    );
  }
  return (
    <section>
      <PageHeader title={t("title")} />
      <List />
    </section>
  );
}
