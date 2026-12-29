import clsx from "clsx";
import { AlertTriangle } from "lucide-react";
import type { ReactNode } from "react";

import { errorMessage } from "../../lib/api";
import { Button } from "./Button";

export function EmptyState({
  title,
  children,
  action,
  className,
}: {
  title: string;
  children?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div className={clsx("flex flex-col items-start gap-3 border border-dashed border-rule-strong px-6 py-8", className)}>
      <h3 className="text-lg font-semibold">{title}</h3>
      {children && <div className="max-w-prose text-muted">{children}</div>}
      {action}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex items-start gap-3 border-l-4 border-redpen bg-paper px-5 py-4">
      <AlertTriangle className="mt-0.5 size-5 shrink-0 text-redpen" aria-hidden />
      <div className="flex flex-col gap-2">
        <p className="font-bold text-ink">This page couldn't load.</p>
        <p className="text-muted">{errorMessage(error)}</p>
        {onRetry && (
          <Button variant="secondary" size="sm" onClick={onRetry} className="self-start">
            Try again
          </Button>
        )}
      </div>
    </div>
  );
}

export function Badge({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: "neutral" | "ink" | "good" | "warn" | "bad";
}) {
  const tones = {
    neutral: "border-rule-strong text-muted",
    ink: "border-ink/30 bg-ink/5 text-ink",
    good: "border-tick/40 text-tick",
    warn: "border-highlighter-deep bg-highlighter/40 text-ink",
    bad: "border-redpen/40 text-redpen",
  } as const;
  return (
    <span className={clsx("inline-flex items-center rounded-sm border px-1.5 py-px text-xs font-bold", tones[tone])}>
      {children}
    </span>
  );
}

/** Highlighter-stroke progress bar (0-100). */
export function ProgressStroke({ value, label, className }: { value: number; label?: string; className?: string }) {
  const pct = Math.max(0, Math.min(100, Math.round(value)));
  return (
    <div className={clsx("flex items-center gap-3", className)}>
      <div
        className="stroke-track"
        role="progressbar"
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={label ?? "Progress"}
      >
        <div className="stroke-fill" style={{ width: `${pct}%` }} />
      </div>
      <span className="w-11 shrink-0 text-right text-sm font-bold tabular-nums text-ink">{pct}%</span>
    </div>
  );
}
