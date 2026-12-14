import { forwardRef } from "react";
import type { InputHTMLAttributes, ReactNode, SelectHTMLAttributes, TextareaHTMLAttributes } from "react";
import { useTranslation } from "react-i18next";

const CONTROL =
  "w-full rounded border border-border bg-surface-2 px-2.5 py-1.5 text-sm text-text placeholder:text-muted/70 focus:border-accent disabled:opacity-60";

interface FieldProps {
  label: string;
  htmlFor: string;
  /** i18n key (validation namespace) or already translated text. */
  error?: string;
  hint?: string;
  children: ReactNode;
}

export function Field({ label, htmlFor, error, hint, children }: FieldProps) {
  const { t } = useTranslation("validation");
  return (
    <div className="space-y-1">
      <label htmlFor={htmlFor} className="block text-xs font-medium text-muted">
        {label}
      </label>
      {children}
      {hint && !error && <p className="text-xs text-muted">{hint}</p>}
      {error && (
        <p role="alert" className="text-xs text-sev-critical">
          {t(error, { defaultValue: error, keySeparator: false })}
        </p>
      )}
    </div>
  );
}

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  function Input({ className = "", ...rest }, ref) {
    return <input ref={ref} className={`${CONTROL} ${className}`} {...rest} />;
  },
);

export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(
  function Select({ className = "", ...rest }, ref) {
    return <select ref={ref} className={`${CONTROL} ${className}`} {...rest} />;
  },
);

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(
  function Textarea({ className = "", rows = 3, ...rest }, ref) {
    return <textarea ref={ref} rows={rows} className={`${CONTROL} ${className}`} {...rest} />;
  },
);

export const Checkbox = forwardRef<
  HTMLInputElement,
  InputHTMLAttributes<HTMLInputElement> & { label: string }
>(function Checkbox({ label, id, ...rest }, ref) {
  return (
    <label htmlFor={id} className="flex items-center gap-2 text-sm">
      <input ref={ref} id={id} type="checkbox" className="h-4 w-4 accent-[#2dd4a7]" {...rest} />
      <span>{label}</span>
    </label>
  );
});
