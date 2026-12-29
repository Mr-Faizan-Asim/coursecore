import { BookOpen, Clock, UserRound, Users } from "lucide-react";
import { Link } from "react-router-dom";

import { formatMinutes, LEVEL_LABEL, pluralize } from "../../lib/format";
import type { CourseListItem } from "../../lib/types";
import { Badge, ProgressStroke } from "../ui/Feedback";

const STATUS_TONE = { draft: "warn", published: "good", archived: "neutral" } as const;

export function CourseFacts({ course }: { course: CourseListItem }) {
  return (
    <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-muted">
      <li className="flex items-center gap-1.5">
        <UserRound className="size-3.5" aria-hidden />
        {course.owner.full_name}
      </li>
      <li className="flex items-center gap-1.5">
        <BookOpen className="size-3.5" aria-hidden />
        {pluralize(course.lesson_count, "lesson")}
      </li>
      <li className="flex items-center gap-1.5">
        <Clock className="size-3.5" aria-hidden />
        {formatMinutes(course.total_minutes)}
      </li>
      {course.student_count > 0 && (
        <li className="flex items-center gap-1.5">
          <Users className="size-3.5" aria-hidden />
          {pluralize(course.student_count, "learner")}
        </li>
      )}
    </ul>
  );
}

/** A course as a row in the catalogue, with its colour as a book spine. */
export function CourseRow({ course }: { course: CourseListItem }) {
  const enrolled = course.enrollment_status === "active" || course.enrollment_status === "completed";
  return (
    <article className="relative flex gap-5 bg-paper py-5 pr-5 pl-7">
      <span className="absolute inset-y-0 left-0 w-2" style={{ background: course.cover_color }} aria-hidden />
      <div className="min-w-0 flex-1">
        <div className="mb-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
          {course.category && <span>{course.category.name}</span>}
          <span>{LEVEL_LABEL[course.level]}</span>
          {course.can_manage && course.status !== "published" && (
            <Badge tone={STATUS_TONE[course.status]}>{course.status === "draft" ? "Draft" : "Archived"}</Badge>
          )}
          {course.enrollment_status === "completed" && <Badge tone="good">Completed</Badge>}
        </div>
        <h3 className="text-[1.3rem] leading-snug font-semibold">
          <Link to={`/courses/${course.slug}`} className="after:absolute after:inset-0 hover:underline hover:underline-offset-4">
            {course.title}
          </Link>
        </h3>
        <p className="mt-1 mb-3 max-w-2xl text-muted">{course.summary}</p>
        <CourseFacts course={course} />
      </div>
      {enrolled && course.progress !== null && (
        <div className="hidden w-44 shrink-0 self-center sm:block">
          <ProgressStroke value={course.progress} label={`Progress in ${course.title}`} />
        </div>
      )}
    </article>
  );
}
