import clsx from "clsx";
import { Plus } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";

import { useAssignments, useSaveAssignment, useSubmitAssignment } from "../../api/assessments";
import { Button } from "../../components/ui/Button";
import { SelectField, TextArea, TextField } from "../../components/ui/Field";
import { Badge, EmptyState, ErrorState } from "../../components/ui/Feedback";
import { Dialog, Markdown } from "../../components/ui/Layout";
import { PageSpinner } from "../../components/ui/Spinner";
import { errorMessage, fieldErrors } from "../../lib/api";
import { dueLabel, formatDateTime } from "../../lib/format";
import type { Assignment, CourseDetail } from "../../lib/types";

function SubmitForm({ assignment, onDone }: { assignment: Assignment; onDone: () => void }) {
  const submit = useSubmitAssignment(assignment.id);
  const [content, setContent] = useState("");
  const [link, setLink] = useState("");
  const [error, setError] = useState<Record<string, string>>({});

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    submit.mutate(
      { content, link },
      {
        onSuccess: () => {
          toast.success("Work submitted");
          onDone();
        },
        onError: (err) => {
          setError(fieldErrors(err));
          toast.error(errorMessage(err));
        },
      },
    );
  }

  return (
    <form onSubmit={onSubmit} className="mt-4 flex flex-col gap-4 border-t border-rule pt-4">
      <TextArea
        label="Your answer"
        rows={8}
        value={content}
        onChange={(e) => setContent(e.target.value)}
        error={error.content}
        hint="Explain your approach as well as the result."
        required
      />
      <TextField
        label="Link (optional)"
        type="url"
        placeholder="https://github.com/you/project"
        value={link}
        onChange={(e) => setLink(e.target.value)}
        error={error.link}
      />
      <div className="flex gap-2">
        <Button type="submit" loading={submit.isPending} disabled={!content.trim()}>
          {assignment.my_submission ? "Resubmit work" : "Submit work"}
        </Button>
        <Button variant="ghost" onClick={onDone}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

function AssignmentItem({ assignment, course }: { assignment: Assignment; course: CourseDetail }) {
  const [submitting, setSubmitting] = useState(false);
  const due = dueLabel(assignment.due_at);
  const mine = assignment.my_submission;
  const enrolled = course.enrollment_status === "active" || course.enrollment_status === "completed";

  return (
    <li className="px-6 py-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="text-lg font-semibold">
            {assignment.title}
            {assignment.status === "draft" && (
              <span className="ml-2 align-middle">
                <Badge tone="warn">Draft</Badge>
              </span>
            )}
          </h3>
          <p className={clsx("text-sm", due.tone === "overdue" ? "text-redpen" : due.tone === "soon" ? "font-bold text-ink" : "text-muted")}>
            {due.text}
            <span className="text-muted">, worth {assignment.max_points} points</span>
          </p>
        </div>
        {course.can_manage ? (
          <Link
            to={`/grading?assignment=${assignment.id}`}
            className="text-sm font-bold text-ink underline-offset-4 hover:underline"
          >
            {assignment.graded_count} of {assignment.submission_count} graded
          </Link>
        ) : mine ? (
          mine.status === "graded" ? (
            <span className="text-right">
              <span className="block font-serif text-xl font-semibold text-ink">
                {Number(mine.score)}
                <span className="text-sm text-muted">/{assignment.max_points}</span>
              </span>
              <Badge tone="good">Graded</Badge>
            </span>
          ) : (
            <Badge tone="ink">Submitted {formatDateTime(mine.submitted_at)}</Badge>
          )
        ) : null}
      </div>

      <div className="mt-3">
        <Markdown className="prose-chat">{assignment.description}</Markdown>
      </div>
      {assignment.rubric && (
        <details className="mt-3">
          <summary className="cursor-pointer text-sm font-bold text-ink">How this is graded</summary>
          <ul className="mt-2 list-disc pl-5 text-sm text-muted">
            {assignment.rubric
              .split("\n")
              .filter(Boolean)
              .map((line) => (
                <li key={line}>{line.replace(/^[-*]\s*/, "")}</li>
              ))}
          </ul>
        </details>
      )}
      {mine?.status === "graded" && mine.feedback && (
        <div className="mt-4 border-l-4 border-highlighter-deep bg-highlighter/20 px-4 py-3">
          <p className="mb-1 text-sm font-bold text-ink">Feedback from your instructor</p>
          <p className="whitespace-pre-line">{mine.feedback}</p>
        </div>
      )}
      {enrolled && !course.can_manage && mine?.status !== "graded" && (
        submitting ? (
          <SubmitForm assignment={assignment} onDone={() => setSubmitting(false)} />
        ) : (
          <Button variant="secondary" size="sm" className="mt-4" onClick={() => setSubmitting(true)}>
            {mine ? "Update submission" : "Hand in work"}
          </Button>
        )
      )}
    </li>
  );
}

function NewAssignmentDialog({ slug, open, onClose }: { slug: string; open: boolean; onClose: () => void }) {
  const save = useSaveAssignment(slug);
  const [form, setForm] = useState({ title: "", description: "", rubric: "", due_at: "", max_points: "100", status: "published" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [key]: e.target.value }));

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    save.mutate(
      {
        ...form,
        max_points: Number(form.max_points),
        due_at: form.due_at ? new Date(form.due_at).toISOString() : null,
        status: form.status as Assignment["status"],
      },
      {
        onSuccess: () => {
          toast.success("Assignment created");
          onClose();
        },
        onError: (err) => setErrors({ ...fieldErrors(err), _: errorMessage(err) }),
      },
    );
  }

  return (
    <Dialog open={open} onClose={onClose} title="New assignment" wide>
      <form onSubmit={onSubmit} className="flex flex-col gap-4">
        <TextField label="Title" value={form.title} onChange={set("title")} error={errors.title} required />
        <TextArea label="Brief" value={form.description} onChange={set("description")} error={errors.description} rows={5} required hint="What should learners do? Markdown supported." />
        <TextArea label="Grading criteria" value={form.rubric} onChange={set("rubric")} rows={4} hint="One criterion per line. The AI grading assistant scores against these." />
        <div className="grid gap-4 sm:grid-cols-3">
          <TextField label="Due" type="datetime-local" value={form.due_at} onChange={set("due_at")} error={errors.due_at} />
          <TextField label="Points" type="number" min={1} value={form.max_points} onChange={set("max_points")} error={errors.max_points} />
          <SelectField label="Visibility" value={form.status} onChange={set("status")}>
            <option value="published">Visible to learners</option>
            <option value="draft">Draft</option>
          </SelectField>
        </div>
        {errors._ && <p className="text-sm text-redpen">{errors._}</p>}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={save.isPending}>Create assignment</Button>
        </div>
      </form>
    </Dialog>
  );
}

export function AssignmentsTab({ course }: { course: CourseDetail }) {
  const { data, isLoading, error } = useAssignments(course.slug);
  const [creating, setCreating] = useState(false);
  return (
    <div className="flex flex-col gap-4">
      {course.can_manage && (
        <Button variant="secondary" className="self-start" icon={<Plus className="size-4" />} onClick={() => setCreating(true)}>
          New assignment
        </Button>
      )}
      {isLoading && <PageSpinner />}
      {error && <ErrorState error={error} />}
      {data && data.results.length === 0 && (
        <EmptyState title="No assignments">
          {course.can_manage ? "Create an assignment to collect and grade work." : "There's nothing to hand in for this course yet."}
        </EmptyState>
      )}
      {data && data.results.length > 0 && (
        <ul className="sheet ruled">
          {data.results.map((a) => (
            <AssignmentItem key={a.id} assignment={a} course={course} />
          ))}
        </ul>
      )}
      <NewAssignmentDialog slug={course.slug} open={creating} onClose={() => setCreating(false)} />
    </div>
  );
}
