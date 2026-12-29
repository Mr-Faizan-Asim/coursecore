import { Sparkles } from "lucide-react";
import { toast } from "sonner";

import { useQuizzes, useUpdateQuiz } from "../../api/assessments";
import { Button, ButtonLink } from "../../components/ui/Button";
import { Badge, EmptyState, ErrorState } from "../../components/ui/Feedback";
import { PageSpinner } from "../../components/ui/Spinner";
import { errorMessage } from "../../lib/api";
import { pluralize } from "../../lib/format";
import type { CourseDetail, Quiz } from "../../lib/types";

function PublishToggle({ quiz }: { quiz: Quiz }) {
  const update = useUpdateQuiz(quiz.id);
  const next = quiz.status === "draft" ? "published" : "draft";
  return (
    <Button
      variant="secondary"
      size="sm"
      loading={update.isPending}
      onClick={() =>
        update.mutate(
          { status: next },
          {
            onSuccess: () => toast.success(next === "published" ? "Quiz published" : "Quiz moved to drafts"),
            onError: (e) => toast.error(errorMessage(e)),
          },
        )
      }
    >
      {quiz.status === "draft" ? "Publish" : "Unpublish"}
    </Button>
  );
}

export function QuizzesTab({ course }: { course: CourseDetail }) {
  const { data, isLoading, error } = useQuizzes(course.slug);
  const enrolled = course.enrollment_status === "active" || course.enrollment_status === "completed";

  return (
    <div className="flex flex-col gap-4">
      {course.can_manage && (
        <ButtonLink
          to={`/ai-studio?tool=quiz&course=${course.slug}`}
          variant="secondary"
          className="self-start"
          icon={<Sparkles className="size-4" />}
        >
          Generate a quiz from a lesson
        </ButtonLink>
      )}
      {isLoading && <PageSpinner />}
      {error && <ErrorState error={error} />}
      {data && data.results.length === 0 && (
        <EmptyState title="No quizzes">
          {course.can_manage
            ? "Generate a quiz from any lesson with AI Studio, review it, then publish."
            : "Quizzes for self-checking will appear here."}
        </EmptyState>
      )}
      {data && data.results.length > 0 && (
        <ul className="sheet ruled">
          {data.results.map((quiz) => (
            <li key={quiz.id} className="flex flex-wrap items-center gap-4 px-6 py-4">
              <div className="min-w-0 flex-1">
                <h3 className="text-lg font-semibold">
                  {quiz.title}
                  {quiz.status === "draft" && (
                    <span className="ml-2 align-middle">
                      <Badge tone="warn">Draft</Badge>
                    </span>
                  )}
                </h3>
                <p className="text-sm text-muted">
                  {pluralize(quiz.question_count, "question")}, pass mark {quiz.pass_score}%
                </p>
              </div>
              {quiz.best_score !== null && (
                <span className="text-sm">
                  Best score <strong className="text-ink">{quiz.best_score}%</strong>
                </span>
              )}
              {course.can_manage && <PublishToggle quiz={quiz} />}
              {(enrolled || course.can_manage) && quiz.status === "published" && (
                <ButtonLink to={`/courses/${course.slug}/quizzes/${quiz.id}`} size="sm">
                  {quiz.best_score !== null ? "Retake quiz" : course.can_manage ? "Preview quiz" : "Take quiz"}
                </ButtonLink>
              )}
              {course.can_manage && quiz.status === "draft" && (
                <ButtonLink to={`/courses/${course.slug}/quizzes/${quiz.id}`} size="sm" variant="ghost">
                  Review questions
                </ButtonLink>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
