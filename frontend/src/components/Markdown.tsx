import ReactMarkdown from "react-markdown";
import type { Components } from "react-markdown";

/**
 * Renders user-written Markdown. Raw HTML is never interpreted (react-markdown shows it as
 * text; there is deliberately no `rehype-raw`) and unsafe URL schemes such as `javascript:`
 * are dropped by its default URL transform. External links get `noopener noreferrer`.
 */
const COMPONENTS: Components = {
  a: ({ href, children }) => (
    <a href={href} target="_blank" rel="noopener noreferrer nofollow" className="text-accent underline">
      {children}
    </a>
  ),
  p: ({ children }) => <p className="mb-2 last:mb-0">{children}</p>,
  ul: ({ children }) => <ul className="mb-2 list-disc pl-5">{children}</ul>,
  ol: ({ children }) => <ol className="mb-2 list-decimal pl-5">{children}</ol>,
  h1: ({ children }) => <h3 className="mb-1 text-base font-semibold">{children}</h3>,
  h2: ({ children }) => <h4 className="mb-1 text-sm font-semibold">{children}</h4>,
  h3: ({ children }) => <h5 className="mb-1 text-sm font-semibold">{children}</h5>,
  code: ({ children }) => (
    <code className="rounded bg-surface-2 px-1 py-0.5 font-mono text-xs">{children}</code>
  ),
  pre: ({ children }) => (
    <pre className="mb-2 overflow-x-auto rounded border border-border bg-surface-2 p-2 font-mono text-xs">
      {children}
    </pre>
  ),
  blockquote: ({ children }) => (
    <blockquote className="mb-2 border-l-2 border-border pl-3 text-muted">{children}</blockquote>
  ),
};

export function Markdown({ children }: { children: string }) {
  return (
    <div className="break-words text-sm">
      <ReactMarkdown components={COMPONENTS}>{children}</ReactMarkdown>
    </div>
  );
}
