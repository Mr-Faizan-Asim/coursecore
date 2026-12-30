import clsx from "clsx";
import { Check, ChevronLeft, ChevronRight, MessagesSquare, PlayCircle } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";

import { useCourse, useLesson, useToggleLesson } from "../api/courses";
import { useDiscussions } from "../api/discussions";
import { DiscussionComposer, DiscussionList } from "../components/discussions/Discussions";
import { Button, ButtonLink } from "../components/ui/Button";
import { ErrorState, ProgressStroke } from "../components/ui/Feedback";
import { Dialog, Markdown } from "../components/ui/Layout";
import { PageSpinner } from "../components/ui/Spinner";
import { errorMessage } from "../lib/api";
import { formatMinutes } from "../lib/format";

function LessonQuestions({ slug, lessonId }: { slug: string; lessonId: number }) {
  const [asking, setAsking] = useState(false);
  const { data } = useDiscussions({ course: slug, lesson: lessonId });
  return (
    <section className="mt-12 flex max-w-[66ch] flex-col gap-4" aria-labelledby="lesson-questions">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="lesson-questions" className="text-xl font-semibold">
          Questions about this lesson
        </h2>
        <Button variant="secondary" size="sm" onClick={() => setAsking(true)}>
          Ask a question
        </Button>
      </div>
      {data && data.results.length === 0 && <p className="text-muted">Nobody has asked anything here yet.</p>}
      {data && data.results.length > 0 && <DiscussionList discussions={data.results} showLesson={false} />}
      <Dialog open={asking} onClose={() => setAsking(false)} title="Ask a question">
        <DiscussionComposer course={slug} lesson={lessonId} heading="About this lesson" onPosted={() => setAsking(false)} />
      </Dialog>
    </section>
  );
}

export function LessonPage() {
  const { slug = "", lessonId } = useParams();
  const id = Number(lessonId);
  const { data: course } = useCourse(slug);
  const { data: lesson, isLoading, error, refetch } = useLesson(id);
  const toggle = useToggleLesson(slug, id);
  const [justCompleted, setJustCompleted] = useState(false);

  if (isLoading) return <PageSpinner />;
  if (error || !lesson) return <ErrorState error={error} onRetry={() => void refetch()} />;

  const learner =
    course && !course.can_manage && (course.enrollment_status === "active" || course.enrollment_status === "completed");

  function onToggle() {
    if (!lesson) return;
    const complete = !lesson.completed;
    toggle.mutate(complete, {
      onSuccess: (result) => {
        setJustCompleted(complete);
        if (complete && result.status === "completed") toast.success(`You finished ${lesson.course_title}!`);
      },
      onError: (e) => toast.error(errorMessage(e)),
    });
  }

  return (
    <div className="grid gap-10 lg:grid-cols-[16rem_minmax(0,1fr)]">
      <nav aria-label="Course outline" className="hidden lg:block">
        <div className="sticky top-6 flex max-h-[calc(100dvh-3rem)] flex-col gap-4 overflow-y-auto pr-2">
          <Link to={`/courses/${slug}`} className="font-serif text-lg font-semibold text-ink hover:underline hover:underline-offset-4">
            {lesson.course_title}
          </Link>
          {course && learner && <ProgressStroke value={course.progress ?? 0} label="Course progress" />}
          {course?.modules.map((module) => (
            <div key={module.id}>
              <p className="mb-1 text-sm font-bold text-muted">{module.title}</p>
              <ul>
                {module.lessons.map((l) => (
                  <li key={l.id}>
                    <Link
                      to={`/courses/${slug}/lessons/${l.id}`}
                      aria-current={l.id === lesson.id ? "page" : undefined}
                      className={clsx(
                        "flex items-start gap-2 rounded-sm px-1.5 py-1 text-sm",
                        l.id === lesson.id ? "font-bold text-ink" : "text-muted hover:text-ink",
                      )}
                    >
                      <Check
                        className={clsx("mt-0.5 size-3.5 shrink-0", l.completed ? "text-tick" : "text-transparent")}
                        aria-label={l.completed ? "Completed" : undefined}
                      />
                      <span className={clsx(l.id === lesson.id && "marker")}>{l.title}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </nav>

      <article className="min-w-0">
        <Link to={`/courses/${slug}`} className="mb-3 inline-block text-sm text-muted hover:text-ink lg:hidden">
          {lesson.course_title}
        </Link>
        <p className="text-sm text-muted">
          {lesson.module_title}, {formatMinutes(lesson.duration_minutes)}
        </p>
        <h1 className="mt-1 mb-8 max-w-[22ch] text-[2.5rem] leading-[1.1] font-semibold">{lesson.title}</h1>

        {lesson.video_url && (
          <a
            href={lesson.video_url}
            target="_blank"
            rel="noreferrer"
            className="mb-8 flex items-center gap-3 border border-rule bg-paper px-5 py-4 text-ink hover:border-ink"
          >
            <PlayCircle className="size-6" /> Watch the video for this lesson
          </a>
        )}

        {lesson.content ? (
          <Markdown>{lesson.content}</Markdown>
        ) : (
          <p className="text-muted">This lesson has no written content yet.</p>
        )}

        <footer className="mt-14 flex max-w-[66ch] flex-col gap-6 border-t border-rule pt-6">
          {learner && (
            <div className="flex flex-wrap items-center gap-4">
              <Button
                variant={lesson.completed ? "secondary" : "primary"}
                loading={toggle.isPending}
                onClick={onToggle}
                icon={<Check className="size-4" />}
              >
                {lesson.completed ? "Completed" : "Mark as complete"}
              </Button>
              {lesson.completed && (
                <span className="relative inline-block font-serif text-lg text-ink">
                  <span
                    className={clsx("absolute inset-x-[-4px] bottom-0.5 h-3 bg-highlighter", justCompleted && "animate-draw")}
                    style={{ borderRadius: "2px 7px 3px 6px / 6px 2px 7px 3px" }}
                    aria-hidden
                  />
                  <span className="relative">Done. Nice work.</span>
                </span>
              )}
              <ButtonLink
                to={`/courses/${slug}?tab=tutor`}
                variant="ghost"
                className="ml-auto"
                icon={<MessagesSquare className="size-4" />}
              >
                Ask the tutor
              </ButtonLink>
            </div>
          )}
          <div className="flex justify-between gap-3">
            {lesson.previous_lesson ? (
              <ButtonLink to={`/courses/${slug}/lessons/${lesson.previous_lesson}`} variant="secondary" icon={<ChevronLeft className="size-4" />}>
                Previous lesson
              </ButtonLink>
            ) : (
              <span />
            )}
            {lesson.next_lesson ? (
              <ButtonLink to={`/courses/${slug}/lessons/${lesson.next_lesson}`}>
                Next lesson <ChevronRight className="size-4" />
              </ButtonLink>
            ) : (
              <ButtonLink to={`/courses/${slug}`} variant="secondary">
                Back to course
              </ButtonLink>
            )}
          </div>
        </footer>
        {(learner || course?.can_manage) && <LessonQuestions key={lesson.id} slug={slug} lessonId={lesson.id} />}
      </article>
    </div>
  );
}
