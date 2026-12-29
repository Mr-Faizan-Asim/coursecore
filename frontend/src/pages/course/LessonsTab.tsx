import clsx from "clsx";
import { Check, FileText, Lock, PencilRuler, PlayCircle } from "lucide-react";
import { Link } from "react-router-dom";

import { EmptyState } from "../../components/ui/Feedback";
import { Markdown } from "../../components/ui/Layout";
import { ButtonLink } from "../../components/ui/Button";
import { formatMinutes } from "../../lib/format";
import type { CourseDetail, LessonSummary } from "../../lib/types";

const KIND_ICON = { article: FileText, video: PlayCircle, exercise: PencilRuler };
const KIND_LABEL = { article: "Reading", video: "Video", exercise: "Exercise" };

function LessonLine({ lesson, slug, unlocked }: { lesson: LessonSummary; slug: string; unlocked: boolean }) {
  const Icon = KIND_ICON[lesson.kind];
  const open = unlocked || lesson.is_preview;
  const body = (
    <>
      <span
        className={clsx(
          "grid size-6 shrink-0 place-items-center rounded-full border",
          lesson.completed ? "border-highlighter-deep bg-highlighter text-ink" : "border-rule-strong text-transparent",
        )}
        aria-hidden
      >
        <Check className="size-3.5" strokeWidth={3} />
      </span>
      <span className="min-w-0 flex-1">
        <span className={clsx("font-bold", open ? "text-ink" : "text-muted")}>{lesson.title}</span>
        {lesson.completed && <span className="sr-only"> (completed)</span>}
        {lesson.is_preview && !unlocked && <span className="ml-2 text-sm text-tick">Free preview</span>}
      </span>
      <span className="hidden items-center gap-1.5 text-sm text-muted sm:flex">
        <Icon className="size-4" aria-hidden />
        {KIND_LABEL[lesson.kind]}
      </span>
      <span className="w-14 text-right text-sm text-muted tabular-nums">{formatMinutes(lesson.duration_minutes)}</span>
      {!open && <Lock className="size-4 text-muted" aria-label="Enroll to open" />}
    </>
  );
  return (
    <li>
      {open ? (
        <Link to={`/courses/${slug}/lessons/${lesson.id}`} className="flex items-center gap-4 px-5 py-3 hover:bg-desk/60">
          {body}
        </Link>
      ) : (
        <div className="flex items-center gap-4 px-5 py-3">{body}</div>
      )}
    </li>
  );
}

export function LessonsTab({ course }: { course: CourseDetail }) {
  const unlocked = course.can_manage || course.enrollment_status === "active" || course.enrollment_status === "completed";
  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)]">
      <div className="flex flex-col gap-6">
        {course.modules.length === 0 ? (
          <EmptyState
            title="No lessons yet"
            action={
              course.can_manage ? <ButtonLink to={`/courses/${course.slug}/edit`}>Add modules and lessons</ButtonLink> : undefined
            }
          >
            {course.can_manage
              ? "Write lessons yourself, or generate an outline in AI Studio and add it to this course."
              : "The instructor hasn't added lessons yet."}
          </EmptyState>
        ) : (
          course.modules.map((module, index) => {
            const done = module.lessons.filter((l) => l.completed).length;
            return (
              <section key={module.id} className="sheet" aria-labelledby={`module-${module.id}`}>
                <div className="flex items-baseline justify-between gap-4 border-b border-rule px-5 py-4">
                  <div>
                    <p className="text-sm text-muted">Module {index + 1}</p>
                    <h2 id={`module-${module.id}`} className="text-xl font-semibold">
                      {module.title}
                    </h2>
                    {module.summary && <p className="mt-1 text-muted">{module.summary}</p>}
                  </div>
                  {unlocked && module.lessons.length > 0 && !course.can_manage && (
                    <span className="shrink-0 text-sm text-muted">
                      {done} of {module.lessons.length} done
                    </span>
                  )}
                </div>
                <ul className="ruled">
                  {module.lessons.map((lesson) => (
                    <LessonLine key={lesson.id} lesson={lesson} slug={course.slug} unlocked={unlocked} />
                  ))}
                </ul>
              </section>
            );
          })
        )}
      </div>
      <aside className="flex flex-col gap-6">
        <section>
          <h2 className="mb-2 text-xl font-semibold">About this course</h2>
          {course.description ? (
            <Markdown className="prose-chat">{course.description}</Markdown>
          ) : (
            <p className="text-muted">No description yet.</p>
          )}
        </section>
        {course.instructors.length + 1 > 0 && (
          <section>
            <h2 className="mb-2 text-xl font-semibold">Taught by</h2>
            <ul className="flex flex-col gap-2">
              {[course.owner, ...course.instructors].map((person) => (
                <li key={person.id}>
                  <span className="font-bold text-ink">{person.full_name}</span>
                  {person.headline && <span className="block text-sm text-muted">{person.headline}</span>}
                </li>
              ))}
            </ul>
          </section>
        )}
      </aside>
    </div>
  );
}
