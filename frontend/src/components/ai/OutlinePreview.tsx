import { formatMinutes } from "../../lib/format";
import type { AIJob, CourseOutline } from "../../lib/types";

export function OutlinePreview({ outline, review, stats }: {
  outline: CourseOutline;
  review?: NonNullable<AIJob["result"]>["review"];
  stats?: NonNullable<AIJob["result"]>["stats"];
}) {
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h3 className="text-2xl font-semibold">{outline.title}</h3>
        <p className="mt-2 text-muted">{outline.description}</p>
        {stats && (
          <p className="mt-3 text-sm text-muted">
            {stats.modules} modules, {stats.lessons} lessons, about {formatMinutes(stats.total_minutes)} of study
            {stats.revisions > 0 && `, revised ${stats.revisions} time${stats.revisions > 1 ? "s" : ""} before review passed`}
          </p>
        )}
      </div>

      {review && review.issues.length > 0 && (
        <div className="border-l-4 border-highlighter-deep bg-highlighter/15 px-4 py-3 text-sm">
          <p className="mb-1 font-bold text-ink">Reviewer notes (score {review.score}/10)</p>
          <ul className="list-disc pl-5 text-muted">
            {review.issues.map((issue) => (
              <li key={issue}>{issue}</li>
            ))}
          </ul>
        </div>
      )}

      <div>
        <h4 className="mb-2 font-serif text-lg font-semibold text-ink">Learners will be able to</h4>
        <ul className="list-disc pl-5">
          {outline.learning_objectives.map((o) => (
            <li key={o}>{o}</li>
          ))}
        </ul>
      </div>

      <ol className="flex flex-col gap-4">
        {outline.modules.map((m, i) => (
          <li key={`${m.title}-${i}`} className="border-t border-rule pt-4">
            <p className="text-sm text-muted">Module {i + 1}</p>
            <p className="font-serif text-lg font-semibold text-ink">{m.title}</p>
            <p className="mb-2 text-sm text-muted">{m.summary}</p>
            <ul className="flex flex-col gap-1">
              {m.lessons.map((l) => (
                <li key={l.title} className="flex items-baseline justify-between gap-4 text-sm">
                  <span>
                    <span className="font-bold text-ink">{l.title}</span>
                    <span className="block text-muted">{l.summary}</span>
                  </span>
                  <span className="shrink-0 text-muted tabular-nums">{formatMinutes(l.duration_minutes)}</span>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ol>
    </div>
  );
}
