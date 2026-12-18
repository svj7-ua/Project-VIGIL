import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { ToolView, TopicView } from "../../features/knowledge/ToolView";
import { getTool, getTopic } from "../../knowledge";
import { suggest } from "../../knowledge/context";
import { useLocalized } from "../../lib/useLocalized";
import { Button } from "../ui/Button";
import { useHelp } from "./HelpContext";
import type { HelpTarget } from "./HelpContext";

const targetFor = (ref: string): HelpTarget =>
  ref.startsWith("topic:") ? { kind: "topic", topicId: ref.slice(6) } : { kind: "tool", toolId: ref };

/**
 * Contextual help panel. Closed by default and never opened by the app: only a help button opens
 * it. It sits beside the page (not over it) and does not block the work underneath.
 */
export function HelpDrawer() {
  const { t } = useTranslation(["help", "knowledge"]);
  const tx = useLocalized();
  const navigate = useNavigate();
  const { current, canGoBack, back, close, push } = useHelp();
  const panel = useRef<HTMLElement>(null);
  const isOpen = current !== null;

  // Moving to another topic while open: bring focus to the panel again.
  useEffect(() => {
    if (current) panel.current?.focus();
  }, [current]);

  useEffect(() => {
    if (!isOpen) return;
    const previous = document.activeElement as HTMLElement | null;
    panel.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape" && panel.current?.contains(document.activeElement)) close();
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      previous?.focus?.();
    };
  }, [isOpen, close]);

  if (!current) return null;

  let title = "";
  let body: React.ReactNode = null;
  let kbPath: string | null = null;

  if (current.kind === "tool") {
    const tool = getTool(current.toolId);
    title = tool?.name ?? "";
    kbPath = tool ? `/tools/${tool.id}` : null;
    body = tool ? (
      <ToolView tool={tool} focusCommandId={current.commandId} onOpenRelated={(ref) => push(targetFor(ref))} />
    ) : (
      <p className="text-sm text-muted">{t("knowledge:notFound")}</p>
    );
  } else if (current.kind === "topic") {
    const topic = getTopic(current.topicId);
    title = topic ? tx(topic.title) : "";
    kbPath = topic ? `/tools/topic/${topic.id}` : null;
    body = topic ? (
      <TopicView topic={topic} onOpenRelated={(ref) => push(targetFor(ref))} />
    ) : (
      <p className="text-sm text-muted">{t("knowledge:notFound")}</p>
    );
  } else {
    const s = suggest(current.info);
    title = t("help:suggestionsFor", { subject: current.subject });
    body = (
      <div className="space-y-4 text-sm">
        {s.tools.length === 0 && s.topics.length === 0 && <p className="text-muted">{t("help:none")}</p>}
        {s.tools.length > 0 && (
          <section aria-label={t("help:tools")}>
            <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted">{t("help:tools")}</h3>
            <ul className="space-y-1">
              {s.tools.map((id) => {
                const tool = getTool(id);
                return tool ? (
                  <li key={id}>
                    <button
                      type="button"
                      onClick={() => push({ kind: "tool", toolId: id })}
                      className="w-full rounded border border-border p-2 text-left hover:border-accent"
                    >
                      <span className="font-medium text-accent">{tool.name}</span>
                      <span className="block text-xs text-muted">{tx(tool.summary)}</span>
                    </button>
                  </li>
                ) : null;
              })}
            </ul>
          </section>
        )}
        {s.topics.length > 0 && (
          <section aria-label={t("help:topics")}>
            <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted">{t("help:topics")}</h3>
            <ul className="space-y-1">
              {s.topics.map((id) => {
                const topic = getTopic(id);
                return topic ? (
                  <li key={id}>
                    <button
                      type="button"
                      onClick={() => push({ kind: "topic", topicId: id })}
                      className="w-full rounded border border-border p-2 text-left hover:border-accent"
                    >
                      <span className="font-medium text-accent">{tx(topic.title)}</span>
                      <span className="block text-xs text-muted">{tx(topic.summary)}</span>
                    </button>
                  </li>
                ) : null;
              })}
            </ul>
          </section>
        )}
        <p className="text-xs text-muted">{t("help:hint")}</p>
      </div>
    );
  }

  return (
    <aside
      ref={panel}
      tabIndex={-1}
      aria-label={t("help:panel")}
      className="fixed inset-y-0 right-0 z-[60] flex w-[calc(100%-2.5rem)] max-w-[28rem] flex-col border-l border-border bg-surface shadow-2xl sm:w-[28rem]"
    >
      <div className="flex items-center gap-2 border-b border-border px-3 py-2">
        {canGoBack && (
          <Button small variant="ghost" onClick={back}>
            ← {t("help:back")}
          </Button>
        )}
        <h2 className="min-w-0 flex-1 truncate text-sm font-semibold">{title}</h2>
        <Button small variant="ghost" aria-label={t("help:close")} onClick={close}>
          ✕
        </Button>
      </div>
      <div className="flex-1 overflow-y-auto p-3">{body}</div>
      {kbPath && (
        <div className="border-t border-border px-3 py-2">
          <Button
            small
            onClick={() => {
              close();
              navigate(kbPath);
            }}
          >
            {t("help:openInKb")}
          </Button>
        </div>
      )}
    </aside>
  );
}
