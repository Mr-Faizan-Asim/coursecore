import clsx from "clsx";
import { Check } from "lucide-react";

import type { TraceStep } from "../../lib/types";

/**
 * The sequence of LangGraph nodes an agent ran through. This is a genuine
 * sequence, so steps are numbered.
 */
export function RunTrace({ steps, running, compact }: { steps: TraceStep[]; running?: boolean; compact?: boolean }) {
  return (
    <ol className={clsx("flex flex-col", compact ? "gap-1.5" : "gap-3")}>
      {steps.map((step, i) => (
        <li key={`${step.node}-${i}`} className="flex gap-3">
          <span
            className={clsx(
              "grid shrink-0 place-items-center rounded-full border border-highlighter-deep bg-highlighter font-bold text-ink",
              compact ? "size-5 text-[0.7rem]" : "size-6 text-xs",
            )}
          >
            {i + 1}
          </span>
          <span className="min-w-0">
            <span className={clsx("font-bold text-ink", compact && "text-sm")}>{step.label}</span>
            {step.detail && <span className={clsx("block text-muted", compact ? "text-xs" : "text-sm")}>{step.detail}</span>}
          </span>
          {!compact && <span className="ml-auto text-xs text-muted tabular-nums">{step.ms} ms</span>}
        </li>
      ))}
      {running && (
        <li className="flex items-center gap-3 text-muted">
          <span className="grid size-6 place-items-center rounded-full border border-dashed border-rule-strong">
            <span className="typing-dot size-1.5 rounded-full bg-ink" />
          </span>
          Working…
        </li>
      )}
      {!running && steps.length > 0 && !compact && (
        <li className="flex items-center gap-3 text-sm text-tick">
          <Check className="size-4" /> Done
        </li>
      )}
    </ol>
  );
}
