import clsx from "clsx";
import {
  forwardRef,
  useId,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";

const control =
  "w-full rounded-sm border border-rule-strong bg-paper px-3 text-text placeholder:text-muted/70 " +
  "focus:border-ink focus:outline-none focus-visible:outline-2 focus-visible:outline-offset-0 " +
  "disabled:bg-desk aria-[invalid=true]:border-redpen";

interface WrapperProps {
  label: string;
  hint?: ReactNode;
  error?: string;
  id: string;
  children: ReactNode;
  className?: string;
}

function Wrapper({ label, hint, error, id, children, className }: WrapperProps) {
  return (
    <div className={clsx("flex flex-col gap-1.5", className)}>
      <label htmlFor={id} className="text-sm font-bold text-ink">
        {label}
      </label>
      {children}
      {error ? (
        <p id={`${id}-error`} className="text-sm text-redpen">
          {error}
        </p>
      ) : hint ? (
        <p id={`${id}-hint`} className="text-sm text-muted">
          {hint}
        </p>
      ) : null}
    </div>
  );
}

type Common = { label: string; hint?: ReactNode; error?: string; wrapperClassName?: string };

export const TextField = forwardRef<HTMLInputElement, Common & InputHTMLAttributes<HTMLInputElement>>(
  function TextField({ label, hint, error, wrapperClassName, className, id, ...rest }, ref) {
    const autoId = useId();
    const fieldId = id ?? autoId;
    return (
      <Wrapper label={label} hint={hint} error={error} id={fieldId} className={wrapperClassName}>
        <input
          ref={ref}
          id={fieldId}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${fieldId}-error` : hint ? `${fieldId}-hint` : undefined}
          className={clsx(control, "h-10", className)}
          {...rest}
        />
      </Wrapper>
    );
  },
);

export const TextArea = forwardRef<HTMLTextAreaElement, Common & TextareaHTMLAttributes<HTMLTextAreaElement>>(
  function TextArea({ label, hint, error, wrapperClassName, className, id, rows = 5, ...rest }, ref) {
    const autoId = useId();
    const fieldId = id ?? autoId;
    return (
      <Wrapper label={label} hint={hint} error={error} id={fieldId} className={wrapperClassName}>
        <textarea
          ref={ref}
          id={fieldId}
          rows={rows}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${fieldId}-error` : hint ? `${fieldId}-hint` : undefined}
          className={clsx(control, "py-2 leading-relaxed", className)}
          {...rest}
        />
      </Wrapper>
    );
  },
);

export const SelectField = forwardRef<HTMLSelectElement, Common & SelectHTMLAttributes<HTMLSelectElement>>(
  function SelectField({ label, hint, error, wrapperClassName, className, id, children, ...rest }, ref) {
    const autoId = useId();
    const fieldId = id ?? autoId;
    return (
      <Wrapper label={label} hint={hint} error={error} id={fieldId} className={wrapperClassName}>
        <select
          ref={ref}
          id={fieldId}
          aria-invalid={error ? true : undefined}
          className={clsx(control, "h-10 pr-8", className)}
          {...rest}
        >
          {children}
        </select>
      </Wrapper>
    );
  },
);

export function Checkbox({
  label,
  hint,
  ...rest
}: { label: string; hint?: string } & InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <div className="flex items-start gap-2.5">
      <input id={id} type="checkbox" className="mt-1 size-4 accent-ink" {...rest} />
      <label htmlFor={id} className="text-sm">
        <span className="font-bold text-ink">{label}</span>
        {hint && <span className="block text-muted">{hint}</span>}
      </label>
    </div>
  );
}
