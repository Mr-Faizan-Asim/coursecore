import { Pencil, Plus, Sparkles, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";

import {
  useCategories,
  useCourse,
  useDeleteCourse,
  useDeleteLesson,
  useDeleteModule,
  useLesson,
  useSaveCourse,
  useSaveLesson,
  useSaveModule,
  type CoursePayload,
} from "../api/courses";
import { Button, ButtonLink } from "../components/ui/Button";
import { Checkbox, SelectField, TextArea, TextField } from "../components/ui/Field";
import { EmptyState, ErrorState } from "../components/ui/Feedback";
import { Dialog, Markdown, PageHeader, Section, Tabs } from "../components/ui/Layout";
import { PageSpinner, Spinner } from "../components/ui/Spinner";
import { errorMessage, fieldErrors } from "../lib/api";
import { formatMinutes } from "../lib/format";
import type { CourseDetail, LessonSummary, Module } from "../lib/types";

const SPINE_COLOURS = ["#1b2550", "#0f766e", "#2563eb", "#7c3aed", "#db2777", "#ea580c", "#2f7d4f", "#a16207"];

function emptyPayload(course?: CourseDetail): CoursePayload {
  return {
    title: course?.title ?? "",
    summary: course?.summary ?? "",
    description: course?.description ?? "",
    category: course?.category?.slug ?? null,
    level: course?.level ?? "beginner",
    capacity: course?.capacity ?? null,
    start_date: course?.start_date ?? null,
    end_date: course?.end_date ?? null,
    cover_color: course?.cover_color ?? SPINE_COLOURS[0],
    tags: course?.tags ?? [],
  };
}

function DetailsForm({ course }: { course?: CourseDetail }) {
  const navigate = useNavigate();
  const save = useSaveCourse(course?.slug);
  const { data: categories = [] } = useCategories();
  const [form, setForm] = useState<CoursePayload>(() => emptyPayload(course));
  const [tags, setTags] = useState((course?.tags ?? []).join(", "));
  const [errors, setErrors] = useState<Record<string, string>>({});

  function set<K extends keyof CoursePayload>(key: K, value: CoursePayload[K]) {
    setForm((f) => ({ ...f, [key]: value }));
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    setErrors({});
    const payload = {
      ...form,
      tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
    };
    save.mutate(payload, {
      onSuccess: (saved) => {
        toast.success(course ? "Changes saved" : "Course created. Add modules and lessons next.");
        if (!course) navigate(`/courses/${saved.slug}/edit`, { replace: true });
      },
      onError: (err) => {
        setErrors(fieldErrors(err));
        toast.error(errorMessage(err));
      },
    });
  }

  return (
    <form onSubmit={onSubmit} className="sheet flex flex-col gap-5 p-6">
      <TextField label="Title" value={form.title} onChange={(e) => set("title", e.target.value)} error={errors.title} required maxLength={160} />
      <TextField
        label="Summary"
        value={form.summary}
        onChange={(e) => set("summary", e.target.value)}
        error={errors.summary}
        maxLength={300}
        hint="One sentence shown in the catalogue."
      />
      <TextArea
        label="Description"
        value={form.description}
        onChange={(e) => set("description", e.target.value)}
        rows={5}
        hint="What learners will get out of the course. Markdown supported."
      />
      <div className="grid gap-4 sm:grid-cols-3">
        <SelectField label="Category" value={form.category ?? ""} onChange={(e) => set("category", e.target.value || null)} error={errors.category}>
          <option value="">No category</option>
          {categories.map((c) => (
            <option key={c.slug} value={c.slug}>
              {c.name}
            </option>
          ))}
        </SelectField>
        <SelectField label="Level" value={form.level} onChange={(e) => set("level", e.target.value)}>
          <option value="beginner">Beginner</option>
          <option value="intermediate">Intermediate</option>
          <option value="advanced">Advanced</option>
        </SelectField>
        <TextField
          label="Capacity"
          type="number"
          min={1}
          value={form.capacity ?? ""}
          onChange={(e) => set("capacity", e.target.value ? Number(e.target.value) : null)}
          hint="Leave empty for unlimited."
          error={errors.capacity}
        />
        <TextField label="Starts" type="date" value={form.start_date ?? ""} onChange={(e) => set("start_date", e.target.value || null)} error={errors.start_date} />
        <TextField label="Ends" type="date" value={form.end_date ?? ""} onChange={(e) => set("end_date", e.target.value || null)} error={errors.end_date} />
        <TextField label="Tags" value={tags} onChange={(e) => setTags(e.target.value)} hint="Comma separated." error={errors.tags} />
      </div>
      <fieldset>
        <legend className="mb-2 text-sm font-bold text-ink">Spine colour</legend>
        <div className="flex flex-wrap gap-2">
          {SPINE_COLOURS.map((colour) => (
            <label key={colour} className="cursor-pointer">
              <input
                type="radio"
                name="cover_color"
                value={colour}
                checked={form.cover_color === colour}
                onChange={() => set("cover_color", colour)}
                className="peer sr-only"
              />
              <span
                className="block h-9 w-5 rounded-[2px] ring-offset-2 peer-checked:ring-2 peer-checked:ring-ink peer-focus-visible:ring-2 peer-focus-visible:ring-ink"
                style={{ background: colour }}
              />
              <span className="sr-only">{colour}</span>
            </label>
          ))}
        </div>
        {errors.cover_color && <p className="mt-1 text-sm text-redpen">{errors.cover_color}</p>}
      </fieldset>
      <Button type="submit" loading={save.isPending} className="self-start">
        {course ? "Save changes" : "Create course"}
      </Button>
    </form>
  );
}

interface LessonDraft {
  id?: number;
  module: number;
  title: string;
  kind: string;
  duration_minutes: number;
  is_preview: boolean;
  content: string;
  video_url: string;
}

function LessonDialog({ slug, draft, onClose }: { slug: string; draft: LessonDraft | null; onClose: () => void }) {
  const { data: existing } = useLesson(draft?.id);
  if (!draft) return null;
  const ready = !draft.id || existing?.id === draft.id;
  return (
    <Dialog open onClose={onClose} title={draft.id ? "Edit lesson" : "New lesson"} wide>
      {ready ? (
        <LessonForm
          slug={slug}
          initial={existing && draft.id ? { ...draft, content: existing.content, video_url: existing.video_url } : draft}
          onClose={onClose}
        />
      ) : (
        <Spinner label="Loading lesson" />
      )}
    </Dialog>
  );
}

function LessonForm({ slug, initial, onClose }: { slug: string; initial: LessonDraft; onClose: () => void }) {
  const save = useSaveLesson(slug);
  const [form, setForm] = useState<LessonDraft>(initial);
  const [mode, setMode] = useState<"write" | "preview">("write");
  const [errors, setErrors] = useState<Record<string, string>>({});

  const set = <K extends keyof LessonDraft>(key: K, value: LessonDraft[K]) => setForm((f) => ({ ...f, [key]: value }));

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    save.mutate(form, {
      onSuccess: () => {
        toast.success(form.id ? "Lesson saved" : "Lesson added");
        onClose();
      },
      onError: (err) => setErrors({ ...fieldErrors(err), _: errorMessage(err) }),
    });
  }

  return (
      <form onSubmit={onSubmit} className="flex flex-col gap-4">
        <TextField label="Title" value={form.title} onChange={(e) => set("title", e.target.value)} error={errors.title} required />
        <div className="grid gap-4 sm:grid-cols-3">
          <SelectField label="Type" value={form.kind} onChange={(e) => set("kind", e.target.value)}>
            <option value="article">Reading</option>
            <option value="video">Video</option>
            <option value="exercise">Exercise</option>
          </SelectField>
          <TextField
            label="Minutes"
            type="number"
            min={1}
            value={form.duration_minutes}
            onChange={(e) => set("duration_minutes", Number(e.target.value))}
          />
          <TextField label="Video link" type="url" value={form.video_url} onChange={(e) => set("video_url", e.target.value)} error={errors.video_url} />
        </div>
        <div>
          <Tabs
            label="Lesson content"
            value={mode}
            onChange={setMode}
            tabs={[
              { value: "write", label: "Write" },
              { value: "preview", label: "Preview" },
            ]}
          />
          <div className="mt-3">
            {mode === "write" ? (
              <TextArea
                label="Content"
                value={form.content}
                onChange={(e) => set("content", e.target.value)}
                rows={14}
                hint="Markdown. Use ## for section headings. The AI tutor and quiz generator read this text."
                className="font-mono text-sm"
              />
            ) : (
              <div className="min-h-64 border border-rule p-4">
                <Markdown>{form.content || "_Nothing to preview yet._"}</Markdown>
              </div>
            )}
          </div>
        </div>
        <Checkbox
          label="Free preview"
          hint="Anyone signed in can read this lesson without enrolling."
          checked={form.is_preview}
          onChange={(e) => set("is_preview", e.target.checked)}
        />
        {errors._ && <p className="text-sm text-redpen">{errors._}</p>}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={save.isPending}>
            {form.id ? "Save lesson" : "Add lesson"}
          </Button>
        </div>
      </form>
  );
}

function ModuleBlock({
  module,
  index,
  slug,
  onEditLesson,
}: {
  module: Module;
  index: number;
  slug: string;
  onEditLesson: (draft: LessonDraft) => void;
}) {
  const saveModule = useSaveModule(slug);
  const deleteModule = useDeleteModule(slug);
  const deleteLesson = useDeleteLesson(slug);
  const [title, setTitle] = useState(module.title);
  const [confirm, setConfirm] = useState<null | { kind: "module" } | { kind: "lesson"; lesson: LessonSummary }>(null);

  return (
    <section className="sheet">
      <div className="flex items-end gap-3 border-b border-rule px-5 py-4">
        <div className="flex-1">
          <p className="mb-1 text-sm text-muted">Module {index + 1}</p>
          <input
            aria-label={`Module ${index + 1} title`}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            onBlur={() => {
              if (title.trim() && title !== module.title) {
                saveModule.mutate({ id: module.id, title }, { onSuccess: () => toast.success("Module renamed") });
              }
            }}
            className="w-full border-b border-transparent bg-transparent font-serif text-xl font-semibold text-ink hover:border-rule focus:border-ink focus:outline-none"
          />
        </div>
        <Button variant="ghost" size="sm" aria-label={`Delete module ${module.title}`} onClick={() => setConfirm({ kind: "module" })}>
          <Trash2 className="size-4" />
        </Button>
      </div>
      <ul className="ruled">
        {module.lessons.map((lesson) => (
          <li key={lesson.id} className="flex items-center gap-3 px-5 py-2.5">
            <span className="flex-1 font-bold text-ink">{lesson.title}</span>
            <span className="text-sm text-muted">{formatMinutes(lesson.duration_minutes)}</span>
            <Button
              variant="ghost"
              size="sm"
              aria-label={`Edit ${lesson.title}`}
              onClick={() =>
                onEditLesson({
                  id: lesson.id,
                  module: module.id,
                  title: lesson.title,
                  kind: lesson.kind,
                  duration_minutes: lesson.duration_minutes,
                  is_preview: lesson.is_preview,
                  content: "",
                  video_url: "",
                })
              }
            >
              <Pencil className="size-4" />
            </Button>
            <Button variant="ghost" size="sm" aria-label={`Delete ${lesson.title}`} onClick={() => setConfirm({ kind: "lesson", lesson })}>
              <Trash2 className="size-4" />
            </Button>
          </li>
        ))}
        <li className="px-5 py-2.5">
          <Button
            variant="ghost"
            size="sm"
            icon={<Plus className="size-4" />}
            onClick={() =>
              onEditLesson({
                module: module.id,
                title: "",
                kind: "article",
                duration_minutes: 15,
                is_preview: false,
                content: "",
                video_url: "",
              })
            }
          >
            Add lesson
          </Button>
        </li>
      </ul>
      <Dialog
        open={confirm !== null}
        onClose={() => setConfirm(null)}
        title={confirm?.kind === "module" ? "Delete this module?" : "Delete this lesson?"}
      >
        <p className="mb-5 text-muted">
          {confirm?.kind === "module"
            ? `“${module.title}” and its ${module.lessons.length} lessons will be removed, along with learners' progress on them.`
            : `“${confirm?.kind === "lesson" ? confirm.lesson.title : ""}” will be removed, along with learners' progress on it.`}{" "}
          This can't be undone.
        </p>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setConfirm(null)}>
            Keep it
          </Button>
          <Button
            variant="danger"
            loading={deleteModule.isPending || deleteLesson.isPending}
            onClick={() => {
              const done = { onSuccess: () => { setConfirm(null); toast.success("Deleted"); } };
              if (confirm?.kind === "module") deleteModule.mutate(module.id, done);
              else if (confirm?.kind === "lesson") deleteLesson.mutate(confirm.lesson.id, done);
            }}
          >
            Delete
          </Button>
        </div>
      </Dialog>
    </section>
  );
}

function CurriculumEditor({ course }: { course: CourseDetail }) {
  const saveModule = useSaveModule(course.slug);
  const [newModule, setNewModule] = useState("");
  const [lessonDraft, setLessonDraft] = useState<LessonDraft | null>(null);

  return (
    <Section
      title="Modules and lessons"
      action={
        <ButtonLink to={`/ai-studio?course=${course.slug}`} variant="secondary" size="sm" icon={<Sparkles className="size-4" />}>
          Draft an outline with AI
        </ButtonLink>
      }
    >
      <div className="flex flex-col gap-4">
        {course.modules.length === 0 && (
          <EmptyState title="This course has no modules yet">
            Add a module below, or let AI Studio draft a full outline you can add in one step.
          </EmptyState>
        )}
        {course.modules.map((module, i) => (
          <ModuleBlock key={module.id} module={module} index={i} slug={course.slug} onEditLesson={setLessonDraft} />
        ))}
        <form
          className="flex items-end gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            saveModule.mutate(
              { title: newModule },
              { onSuccess: () => setNewModule(""), onError: (err) => toast.error(errorMessage(err)) },
            );
          }}
        >
          <TextField label="New module" value={newModule} onChange={(e) => setNewModule(e.target.value)} wrapperClassName="flex-1" placeholder="e.g. Working with APIs" />
          <Button type="submit" variant="secondary" disabled={!newModule.trim()} loading={saveModule.isPending}>
            Add module
          </Button>
        </form>
      </div>
      <LessonDialog
        key={lessonDraft ? `${lessonDraft.module}-${lessonDraft.id ?? "new"}` : "closed"}
        slug={course.slug}
        draft={lessonDraft}
        onClose={() => setLessonDraft(null)}
      />
    </Section>
  );
}

function DangerZone({ course }: { course: CourseDetail }) {
  const navigate = useNavigate();
  const remove = useDeleteCourse();
  const [open, setOpen] = useState(false);
  return (
    <Section title="Delete course">
      <div className="flex flex-wrap items-center justify-between gap-4 border border-redpen/30 bg-paper px-5 py-4">
        <p className="max-w-xl text-muted">
          Courses with enrolled learners can't be deleted. Archive them instead so learners keep their records.
        </p>
        <Button variant="danger" onClick={() => setOpen(true)}>
          Delete course
        </Button>
      </div>
      <Dialog open={open} onClose={() => setOpen(false)} title={`Delete “${course.title}”?`}>
        <p className="mb-5 text-muted">All modules, lessons, assignments and quizzes in this course will be deleted. This can't be undone.</p>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setOpen(false)}>
            Keep course
          </Button>
          <Button
            variant="danger"
            loading={remove.isPending}
            onClick={() =>
              remove.mutate(course.slug, {
                onSuccess: () => {
                  toast.success("Course deleted");
                  navigate("/courses", { replace: true });
                },
                onError: (err) => {
                  setOpen(false);
                  toast.error(errorMessage(err));
                },
              })
            }
          >
            Delete course
          </Button>
        </div>
      </Dialog>
    </Section>
  );
}

export function CourseEditorPage() {
  const { slug } = useParams();
  const { data: course, isLoading, error } = useCourse(slug);

  if (!slug) {
    return (
      <>
        <PageHeader title="New course" back={{ to: "/courses", label: "Courses" }} description="Start with the basics. You can add lessons straight after." />
        <div className="max-w-3xl">
          <DetailsForm />
        </div>
      </>
    );
  }
  if (isLoading) return <PageSpinner />;
  if (error || !course) return <ErrorState error={error} />;
  if (!course.can_manage) return <ErrorState error={new Error("You can only edit courses you teach.")} />;

  return (
    <>
      <PageHeader
        title={`Edit ${course.title}`}
        back={{ to: `/courses/${course.slug}`, label: "Back to course" }}
        actions={<ButtonLink to={`/courses/${course.slug}`} variant="secondary">Open course page</ButtonLink>}
      />
      <div className="flex max-w-4xl flex-col gap-12">
        <Section title="Details">
          <DetailsForm key={course.slug} course={course} />
        </Section>
        <CurriculumEditor course={course} />
        <DangerZone course={course} />
      </div>
    </>
  );
}
