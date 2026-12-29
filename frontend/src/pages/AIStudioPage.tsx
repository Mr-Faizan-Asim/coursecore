import { useQueryClient } from "@tanstack/react-query";
import clsx from "clsx";
import { Check } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { useAIJob, useAIJobs, useAIStatus, useCreateAIJob } from "../api/ai";
import { useApplyOutline, useCourse, useCourses, useSaveCourse } from "../api/courses";
import { OutlinePreview } from "../components/ai/OutlinePreview";
import { RunTrace } from "../components/ai/RunTrace";
import { Button, ButtonLink } from "../components/ui/Button";
import { SelectField, TextArea, TextField } from "../components/ui/Field";
import { Badge, EmptyState } from "../components/ui/Feedback";
import { PageHeader, Section, Tabs } from "../components/ui/Layout";
import { api, errorMessage, fieldErrors } from "../lib/api";
import { timeAgo } from "../lib/format";
import type { AIJob, CourseListItem } from "../lib/types";

type Tool = "outline" | "quiz";

const KIND_LABEL: Record<AIJob["kind"], string> = {
  course_outline: "Course outline",
  quiz: "Quiz",
  grading: "Grading suggestion",
};

function useTeachingCourses() {
  const { data } = useCourses({ scope: "teaching", page: 1 });
  return data?.results ?? [];
}

function OutlineForm({ courses, onJob }: { courses: CourseListItem[]; onJob: (id: string) => void }) {
  const [params] = useSearchParams();
  const create = useCreateAIJob();
  const [form, setForm] = useState({
    topic: "",
    level: "beginner",
    weeks: "4",
    audience: "",
    goals: "",
    course: params.get("course") ?? "",
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [key]: e.target.value }));

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    setErrors({});
    create.mutate(
      {
        kind: "course_outline",
        input: { ...form, weeks: Number(form.weeks), course: form.course || null },
      },
      {
        onSuccess: (job) => onJob(job.id),
        onError: (err) => {
          const fields = fieldErrors(err);
          setErrors(fields);
          if (!Object.keys(fields).length) toast.error(errorMessage(err));
        },
      },
    );
  }

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4">
      <TextField
        label="What should the course teach?"
        value={form.topic}
        onChange={set("topic")}
        error={errors.topic ?? errors.input}
        placeholder="e.g. SQL for product analysts"
        required
        minLength={3}
      />
      <div className="grid grid-cols-2 gap-3">
        <SelectField label="Level" value={form.level} onChange={set("level")}>
          <option value="beginner">Beginner</option>
          <option value="intermediate">Intermediate</option>
          <option value="advanced">Advanced</option>
        </SelectField>
        <TextField label="Length in weeks" type="number" min={1} max={12} value={form.weeks} onChange={set("weeks")} error={errors.weeks} />
      </div>
      <TextField label="Who is it for? (optional)" value={form.audience} onChange={set("audience")} placeholder="e.g. marketers new to data" />
      <TextArea label="Goals (optional)" rows={3} value={form.goals} onChange={set("goals")} placeholder="What should learners be able to do at the end?" />
      <SelectField
        label="Add the result to"
        value={form.course}
        onChange={set("course")}
        hint="You review the outline before anything is added."
      >
        <option value="">Decide after it's drafted</option>
        {courses.map((c) => (
          <option key={c.slug} value={c.slug}>
            {c.title}
          </option>
        ))}
      </SelectField>
      <Button type="submit" loading={create.isPending} className="self-start">
        Draft outline
      </Button>
    </form>
  );
}

function QuizForm({ courses, onJob }: { courses: CourseListItem[]; onJob: (id: string) => void }) {
  const [params] = useSearchParams();
  const [courseSlug, setCourseSlug] = useState(params.get("course") ?? courses[0]?.slug ?? "");
  const { data: course } = useCourse(courseSlug || undefined);
  const [lesson, setLesson] = useState("");
  const [count, setCount] = useState("5");
  const create = useCreateAIJob();
  const lessons = course?.modules.flatMap((m) => m.lessons.map((l) => ({ ...l, moduleTitle: m.title }))) ?? [];

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    create.mutate(
      { kind: "quiz", input: { lesson: Number(lesson), num_questions: Number(count), save_as_draft: true } },
      { onSuccess: (job) => onJob(job.id), onError: (err) => toast.error(errorMessage(err)) },
    );
  }

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4">
      <SelectField label="Course" value={courseSlug} onChange={(e) => { setCourseSlug(e.target.value); setLesson(""); }}>
        <option value="" disabled>
          Choose a course
        </option>
        {courses.map((c) => (
          <option key={c.slug} value={c.slug}>
            {c.title}
          </option>
        ))}
      </SelectField>
      <SelectField label="Lesson" value={lesson} onChange={(e) => setLesson(e.target.value)} required disabled={!lessons.length}>
        <option value="" disabled>
          {lessons.length ? "Choose a lesson" : "This course has no lessons yet"}
        </option>
        {lessons.map((l) => (
          <option key={l.id} value={l.id}>
            {l.moduleTitle}: {l.title}
          </option>
        ))}
      </SelectField>
      <TextField label="Number of questions" type="number" min={1} max={10} value={count} onChange={(e) => setCount(e.target.value)} />
      <p className="text-sm text-muted">The quiz is saved as a draft so you can check it before learners see it.</p>
      <Button type="submit" loading={create.isPending} disabled={!lesson} className="self-start">
        Generate quiz
      </Button>
    </form>
  );
}

function OutlineActions({ job, courses }: { job: AIJob; courses: CourseListItem[] }) {
  const navigate = useNavigate();
  const outline = job.result?.outline;
  const [target, setTarget] = useState(job.course ?? "");
  const apply = useApplyOutline(target);
  const createCourse = useSaveCourse();
  const [applied, setApplied] = useState(false);
  const queryClient = useQueryClient();
  if (!outline) return null;

  async function createNew() {
    if (!outline) return;
    try {
      const course = await createCourse.mutateAsync({
        title: outline.title,
        summary: outline.description.split(". ")[0].slice(0, 290),
        description: outline.description,
        level: String(job.input.level ?? "beginner"),
      });
      await api.post(`/courses/${course.slug}/apply-outline/`, { outline });
      await queryClient.invalidateQueries({ queryKey: ["courses"] });
      toast.success("Course created from the outline");
      navigate(`/courses/${course.slug}/edit`);
    } catch (err) {
      toast.error(errorMessage(err));
    }
  }

  return (
    <div className="flex flex-col gap-3 border-t border-rule pt-5">
      <h3 className="font-serif text-lg font-semibold text-ink">Use this outline</h3>
      {applied ? (
        <p className="flex items-center gap-2 text-tick">
          <Check className="size-4" /> Added to the course.{" "}
          <Link to={`/courses/${target}/edit`} className="font-bold text-ink underline underline-offset-4">
            Edit lessons
          </Link>
        </p>
      ) : (
        <div className="flex flex-wrap items-end gap-3">
          <SelectField label="Add modules to" value={target} onChange={(e) => setTarget(e.target.value)} wrapperClassName="min-w-56 flex-1">
            <option value="">Choose a course</option>
            {courses.map((c) => (
              <option key={c.slug} value={c.slug}>
                {c.title}
              </option>
            ))}
          </SelectField>
          <Button
            disabled={!target}
            loading={apply.isPending}
            onClick={() =>
              apply.mutate(
                { outline },
                {
                  onSuccess: (modules) => {
                    setApplied(true);
                    toast.success(`Added ${modules.length} modules`);
                  },
                  onError: (err) => toast.error(errorMessage(err)),
                },
              )
            }
          >
            Add to course
          </Button>
          <span className="pb-2 text-sm text-muted">or</span>
          <Button variant="secondary" loading={createCourse.isPending} onClick={() => void createNew()}>
            Create a new course from it
          </Button>
        </div>
      )}
    </div>
  );
}

function JobResult({ jobId, courses }: { jobId: string; courses: CourseListItem[] }) {
  const { data: job } = useAIJob(jobId);
  if (!job) return null;
  const running = job.status === "pending" || job.status === "running";

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-semibold">{KIND_LABEL[job.kind]}</h2>
        <span className="text-sm text-muted">
          {job.duration_ms !== null && `${(job.duration_ms / 1000).toFixed(1)} s with ${job.provider}`}
        </span>
      </div>
      <RunTrace steps={job.trace} running={running} />
      {job.status === "failed" && (
        <p role="alert" className="border-l-4 border-redpen bg-paper px-4 py-3 text-redpen">
          The run failed: {job.error || "unknown error"}. Try again, or check the worker logs.
        </p>
      )}
      {job.status === "succeeded" && job.kind === "course_outline" && job.result?.outline && (
        <>
          <OutlinePreview outline={job.result.outline} review={job.result.review} stats={job.result.stats} />
          <OutlineActions job={job} courses={courses} />
        </>
      )}
      {job.status === "succeeded" && job.kind === "quiz" && job.result?.quiz && (
        <div className="flex flex-col gap-4">
          <ol className="flex flex-col gap-4">
            {job.result.quiz.questions.map((q, i) => (
              <li key={i} className="border-t border-rule pt-3">
                <p className="mb-2 font-serif text-ink">
                  {i + 1}. {q.prompt}
                </p>
                <ul className="flex flex-col gap-1 text-sm">
                  {q.choices.map((c, ci) => (
                    <li key={ci} className={clsx(ci === q.correct_index ? "font-bold text-tick" : "text-muted")}>
                      {ci === q.correct_index && <Check className="mr-1 inline size-3.5" aria-label="Correct" />}
                      {c}
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ol>
          {job.result.quiz_id && job.course && (
            <ButtonLink to={`/courses/${job.course}/quizzes/${job.result.quiz_id}`} className="self-start">
              Review the draft quiz
            </ButtonLink>
          )}
        </div>
      )}
    </div>
  );
}

export function AIStudioPage() {
  const [params, setParams] = useSearchParams();
  const tool = (params.get("tool") as Tool) || "outline";
  const jobId = params.get("job");
  const courses = useTeachingCourses();
  const { data: status } = useAIStatus();
  const { data: recent } = useAIJobs();

  function setParam(key: string, value: string | null) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
  }

  return (
    <>
      <PageHeader
        title="AI Studio"
        description={
          <>
            Each tool is a LangGraph agent: it drafts, checks its own work and revises before showing you the result.{" "}
            {status && (
              <span className="mt-2 block">
                <Badge tone={status.offline ? "warn" : "good"}>
                  {status.offline ? "Offline engine: set AI_PROVIDER for a language model" : `Using ${status.model}`}
                </Badge>
              </span>
            )}
          </>
        }
      />

      <div className="grid gap-10 lg:grid-cols-[minmax(0,24rem)_minmax(0,1fr)]">
        <div className="flex flex-col gap-6">
          <Tabs
            label="AI tools"
            value={tool}
            onChange={(value) => {
              const next = new URLSearchParams(params);
              next.set("tool", value);
              next.delete("job");
              setParams(next, { replace: true });
            }}
            tabs={[
              { value: "outline", label: "Course outline" },
              { value: "quiz", label: "Quiz from a lesson" },
            ]}
          />
          {tool === "outline" ? (
            <OutlineForm courses={courses} onJob={(id) => setParam("job", id)} />
          ) : (
            <QuizForm key={courses.length} courses={courses} onJob={(id) => setParam("job", id)} />
          )}
        </div>

        <div className="sheet min-h-80 p-6">
          {jobId ? (
            <JobResult key={jobId} jobId={jobId} courses={courses} />
          ) : (
            <EmptyState title="Nothing generated yet" className="border-none px-0 py-0">
              Fill in the form and the agent's steps appear here as it works. Results are saved, so you can come back to
              them from the list below.
            </EmptyState>
          )}
        </div>
      </div>

      <Section title="Recent runs" className="mt-12">
        {recent?.results.length ? (
          <ul className="sheet ruled">
            {recent.results.map((job) => (
              <li key={job.id}>
                <button
                  type="button"
                  onClick={() => setParam("job", job.id)}
                  className={clsx("flex w-full items-center gap-4 px-5 py-3 text-left hover:bg-desk/60", job.id === jobId && "bg-desk/60")}
                >
                  <span className="w-40 shrink-0 font-bold text-ink">{KIND_LABEL[job.kind]}</span>
                  <span className="min-w-0 flex-1 truncate text-muted">
                    {String(job.input.topic ?? (job.course ? `Course: ${job.course}` : ""))}
                  </span>
                  <Badge tone={job.status === "succeeded" ? "good" : job.status === "failed" ? "bad" : "neutral"}>
                    {job.status === "succeeded" ? "Ready" : job.status === "failed" ? "Failed" : "Running"}
                  </Badge>
                  <span className="w-28 text-right text-sm text-muted">{timeAgo(job.created_at)}</span>
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-muted">Your AI runs will be listed here.</p>
        )}
      </Section>
    </>
  );
}
