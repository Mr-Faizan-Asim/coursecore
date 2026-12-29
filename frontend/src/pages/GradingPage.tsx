import clsx from "clsx";
import { ExternalLink, Sparkles } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { useAIJob, useCreateAIJob } from "../api/ai";
import { useAssignments, useGradeSubmission, useSubmissions } from "../api/assessments";
import { useCourses } from "../api/courses";
import { RunTrace } from "../components/ai/RunTrace";
import { Button } from "../components/ui/Button";
import { TextArea, TextField } from "../components/ui/Field";
import { Badge, EmptyState, ErrorState, ProgressStroke } from "../components/ui/Feedback";
import { Avatar, PageHeader, Tabs } from "../components/ui/Layout";
import { PageSpinner } from "../components/ui/Spinner";
import { errorMessage } from "../lib/api";
import { formatDateTime, timeAgo } from "../lib/format";
import type { GradingSuggestion, Submission } from "../lib/types";

type Filter = "submitted" | "graded" | "all";

function AISuggestion({ submission, onUse }: { submission: Submission; onUse: (s: GradingSuggestion) => void }) {
  const create = useCreateAIJob();
  const [jobId, setJobId] = useState<string | null>(null);
  const { data: job } = useAIJob(jobId);
  const suggestion = job?.result?.suggestion;
  const running = Boolean(jobId) && (!job || job.status === "pending" || job.status === "running");

  return (
    <div className="border border-dashed border-rule-strong p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="font-serif text-lg font-semibold text-ink">Grading assistant</h3>
          <p className="text-sm text-muted">Scores the work against the grading criteria. You decide the final grade.</p>
        </div>
        <Button
          variant="secondary"
          size="sm"
          icon={<Sparkles className="size-4" />}
          loading={create.isPending || running}
          onClick={() =>
            create.mutate(
              { kind: "grading", input: { submission: submission.id } },
              { onSuccess: (j) => setJobId(j.id), onError: (e) => toast.error(errorMessage(e)) },
            )
          }
        >
          {suggestion ? "Run again" : "Suggest a grade"}
        </Button>
      </div>
      {job && (job.trace.length > 0 || running) && !suggestion && (
        <div className="mt-4">
          <RunTrace steps={job.trace} running={running} compact />
        </div>
      )}
      {job?.status === "failed" && <p className="mt-3 text-sm text-redpen">The assistant failed: {job.error}</p>}
      {suggestion && (
        <div className="mt-5 flex flex-col gap-4">
          <p className="font-serif text-2xl font-semibold text-ink">
            {suggestion.suggested_score}
            <span className="text-base text-muted"> / {suggestion.max_points} suggested</span>
          </p>
          <ul className="flex flex-col gap-3">
            {suggestion.criteria.map((c) => (
              <li key={c.criterion}>
                <p className="text-sm font-bold text-ink">{c.criterion}</p>
                <ProgressStroke value={c.score * 100} label={c.criterion} className="max-w-sm" />
                <p className="text-sm text-muted">{c.comment}</p>
              </li>
            ))}
          </ul>
          <p className="text-sm whitespace-pre-line">{suggestion.feedback}</p>
          <Button size="sm" className="self-start" onClick={() => onUse(suggestion)}>
            Use this suggestion
          </Button>
        </div>
      )}
    </div>
  );
}

function GradePanel({ submission }: { submission: Submission }) {
  const grade = useGradeSubmission();
  const [score, setScore] = useState(submission.score ? String(Number(submission.score)) : "");
  const [feedback, setFeedback] = useState(submission.feedback);
  const [error, setError] = useState<string | null>(null);

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    grade.mutate(
      { id: submission.id, score: Number(score), feedback },
      {
        onSuccess: () => toast.success(`Grade saved. ${submission.student.full_name} has been notified.`),
        onError: (err) => setError(errorMessage(err)),
      },
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <div>
        <div className="mb-4 flex flex-wrap items-center gap-3">
          <Avatar name={submission.student.full_name || submission.student.email} size={40} />
          <div className="min-w-0 flex-1">
            <p className="font-bold text-ink">{submission.student.full_name}</p>
            <p className="text-sm text-muted">
              {submission.assignment_title}, {submission.course_title}
            </p>
          </div>
          <div className="flex gap-2">
            {submission.is_late && <Badge tone="bad">Late</Badge>}
            <Badge tone={submission.status === "graded" ? "good" : "ink"}>
              {submission.status === "graded" ? "Graded" : "Waiting"}
            </Badge>
          </div>
        </div>
        <p className="mb-2 text-sm text-muted">Submitted {formatDateTime(submission.submitted_at)}</p>
        <div className="max-h-96 overflow-y-auto border border-rule bg-desk/40 px-5 py-4 font-serif leading-relaxed whitespace-pre-line">
          {submission.content}
        </div>
        {submission.link && (
          <a href={submission.link} target="_blank" rel="noreferrer" className="mt-2 inline-flex items-center gap-1.5 text-sm text-ink underline underline-offset-4">
            <ExternalLink className="size-3.5" /> {submission.link}
          </a>
        )}
      </div>

      <AISuggestion
        submission={submission}
        onUse={(s) => {
          setScore(String(s.suggested_score));
          setFeedback(s.feedback);
          toast.message("Suggestion copied into the grade form. Edit before saving.");
        }}
      />

      <form onSubmit={onSubmit} className="flex flex-col gap-4 border-t border-rule pt-5">
        <TextField
          label={`Score out of ${submission.max_points}`}
          type="number"
          step="0.5"
          min={0}
          max={submission.max_points}
          value={score}
          onChange={(e) => setScore(e.target.value)}
          required
          wrapperClassName="max-w-48"
        />
        <TextArea label="Feedback for the learner" rows={6} value={feedback} onChange={(e) => setFeedback(e.target.value)} />
        {error && <p className="text-sm text-redpen">{error}</p>}
        <Button type="submit" loading={grade.isPending} disabled={score === ""} className="self-start">
          {submission.status === "graded" ? "Update grade" : "Save grade"}
        </Button>
      </form>
    </div>
  );
}

export function GradingPage() {
  const [params, setParams] = useSearchParams();
  const filter = (params.get("status") ?? "submitted") as Filter;
  const course = params.get("course") ?? "";
  const assignment = params.get("assignment") ? Number(params.get("assignment")) : undefined;
  const selectedId = params.get("submission") ? Number(params.get("submission")) : null;

  const { data, isLoading, error } = useSubmissions({ status: filter === "all" ? undefined : filter, course: course || undefined, assignment });
  const { data: courses } = useCourses({ scope: "teaching" });
  const { data: assignments } = useAssignments(course || undefined);

  function setParam(updates: Record<string, string | null>) {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(updates)) {
      if (v) next.set(k, v);
      else next.delete(k);
    }
    setParams(next, { replace: true });
  }

  const submissions = data?.results ?? [];
  const selected = submissions.find((s) => s.id === selectedId) ?? null;

  // When filters change and nothing is selected, open the oldest waiting submission.
  useEffect(() => {
    if (!selectedId && submissions.length) setParam({ submission: String(submissions[0].id) });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [submissions.length, selectedId]);

  return (
    <>
      <PageHeader title="Grading" description="Review submitted work, get a suggested grade, and send feedback." />
      <div className="mb-6 flex flex-col gap-4">
        <Tabs
          label="Submission status"
          value={filter}
          onChange={(value) => setParam({ status: value, submission: null })}
          tabs={[
            { value: "submitted", label: "Waiting" },
            { value: "graded", label: "Graded" },
            { value: "all", label: "All" },
          ]}
        />
        <div className="flex flex-wrap gap-3">
          <select
            aria-label="Course"
            value={course}
            onChange={(e) => setParam({ course: e.target.value || null, assignment: null, submission: null })}
            className="h-10 rounded-sm border border-rule-strong bg-paper px-3"
          >
            <option value="">All my courses</option>
            {courses?.results.map((c) => (
              <option key={c.slug} value={c.slug}>
                {c.title}
              </option>
            ))}
          </select>
          <select
            aria-label="Assignment"
            value={assignment ?? ""}
            onChange={(e) => setParam({ assignment: e.target.value || null, submission: null })}
            className="h-10 rounded-sm border border-rule-strong bg-paper px-3"
          >
            <option value="">All assignments</option>
            {assignments?.results.map((a) => (
              <option key={a.id} value={a.id}>
                {a.title}
              </option>
            ))}
          </select>
        </div>
      </div>

      {isLoading && <PageSpinner />}
      {error && <ErrorState error={error} />}
      {data && submissions.length === 0 && (
        <EmptyState title={filter === "submitted" ? "Nothing waiting for a grade" : "No submissions"}>
          {filter === "submitted" ? "New work from learners will appear here." : "Try a different course or assignment."}
        </EmptyState>
      )}
      {submissions.length > 0 && (
        <div className="grid gap-6 lg:grid-cols-[20rem_minmax(0,1fr)]">
          <ul className="sheet ruled self-start">
            {submissions.map((s) => (
              <li key={s.id}>
                <button
                  type="button"
                  onClick={() => setParam({ submission: String(s.id) })}
                  aria-current={s.id === selected?.id ? "true" : undefined}
                  className={clsx(
                    "w-full border-l-4 px-4 py-3 text-left",
                    s.id === selected?.id ? "border-highlighter-deep bg-highlighter/15" : "border-transparent hover:bg-desk/60",
                  )}
                >
                  <span className="block font-bold text-ink">{s.student.full_name}</span>
                  <span className="block truncate text-sm text-muted">{s.assignment_title}</span>
                  <span className="text-xs text-muted">
                    {s.status === "graded" ? `Graded ${Number(s.score)}/${s.max_points}` : `Submitted ${timeAgo(s.submitted_at)}`}
                  </span>
                </button>
              </li>
            ))}
          </ul>
          <div className="sheet p-6">
            {selected ? <GradePanel key={selected.id} submission={selected} /> : <p className="text-muted">Choose a submission.</p>}
          </div>
        </div>
      )}
    </>
  );
}
