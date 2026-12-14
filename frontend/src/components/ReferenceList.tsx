import { safeHttpUrl } from "../lib/format";

export function ReferenceList({ items }: { items: string[] }) {
  return (
    <ul className="list-disc pl-5 text-sm">
      {items.map((r) => {
        const href = safeHttpUrl(r);
        return (
          <li key={r} className="break-all">
            {href ? (
              <a href={href} target="_blank" rel="noopener noreferrer nofollow" className="text-accent underline">
                {r}
              </a>
            ) : (
              r
            )}
          </li>
        );
      })}
    </ul>
  );
}
