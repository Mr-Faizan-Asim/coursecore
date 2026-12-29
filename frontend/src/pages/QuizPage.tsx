import clsx from "clsx";
import { Check, X } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useParams } from "react-router-dom";
import { toast } from "sonner";

import { useAttemptQuiz, useQuiz } from "../api/assessments";
import { Button, ButtonLink } from "../components/ui/Button";
import { Badge, ErrorState } from "../components/ui/Feedback";
import { PageHeader } from "../components/ui/Layout";
import { PageSpinner } from "../components/ui/Spinner";
import { errorMessage } from "../lib/api";
import type { QuizAttemptResult } from "../lib/types";

const LETTERS = ["A", "B", "C", "D", "E", "F"];

export function QuizPage() {
  const { slug = "", quizId } = useParams();
  const { data: quiz, isLoading, error } = useQuiz(Number(quizId));
  const attempt = useAttemptQuiz(Number(quizId));
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [result, setResult] = useState<QuizAttemptResult | null>(null);

  if (isLoading) return <PageSpinner />;
  if (error || !quiz) return <ErrorState error={error} />;

  const staffView = quiz.questions.some((q) => q.correct_index !== undefined);
  const answered = Object.keys(answers).length;
  const review = new Map(result?.review.map((r) => [r.question, r]));

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!quiz) return;
    attempt.mutate(
      quiz.questions.map((q) => answers[q.id]),
      {
        onSuccess: (data) => {
          setResult(data);
          window.scrollTo?.({ top: 0, behavior: "smooth" });
        },
        onError: (err) => toast.error(errorMessage(err)),
      },
    );
  }

  return (
    <>
      <PageHeader
        back={{ to: `/courses/${slug}?tab=quizzes`, label: quiz.course_title }}
        title={quiz.title}
        description={
          <>
            {quiz.questions.length} questions. You need {quiz.pass_score}% to pass.
            {quiz.status === "draft" && (
              <span className="ml-2">
                <Badge tone="warn">Draft, only staff can see this</Badge>
              </span>
            )}
          </>
        }
      />

      {result && (
        <div
          role="status"
          className={clsx(
            "mb-8 flex flex-wrap items-center gap-6 border-l-4 bg-paper px-6 py-5",
            result.attempt.passed ? "border-tick" : "border-redpen",
          )}
        >
          <span className="font-serif text-[2.5rem] leading-none font-semibold text-ink">{result.attempt.score}%</span>
          <span>
            <span className="block font-bold text-ink">
              {result.attempt.passed ? "Passed" : "Not quite. Review the explanations and try again."}
            </span>
            <span className="text-muted">
              {result.attempt.correct_count} of {result.attempt.total} correct
            </span>
          </span>
          <div className="ml-auto flex gap-2">
            <Button
              variant="secondary"
              onClick={() => {
                setResult(null);
                setAnswers({});
              }}
            >
              Try again
            </Button>
            <ButtonLink to={`/courses/${slug}`}>Back to course</ButtonLink>
          </div>
        </div>
      )}

      <form onSubmit={onSubmit} className="flex max-w-3xl flex-col gap-6">
        {quiz.questions.map((q, index) => {
          const r = review.get(q.id);
          return (
            <fieldset key={q.id} className="sheet px-6 py-5" disabled={Boolean(result)}>
              <legend className="sr-only">Question {index + 1}</legend>
              <p className="mb-1 text-sm text-muted">Question {index + 1}</p>
              <p className="mb-4 font-serif text-lg text-ink">{q.prompt}</p>
              <div className="flex flex-col gap-2">
                {q.choices.map((choice, ci) => {
                  const selected = answers[q.id] === ci;
                  const isCorrect = r ? r.correct_index === ci : staffView && q.correct_index === ci;
                  const isWrongPick = r && selected && !r.is_correct;
                  return (
                    <label
                      key={ci}
                      className={clsx(
                        "flex cursor-pointer items-start gap-3 rounded-sm border px-3 py-2.5",
                        isCorrect && (r || staffView) ? "border-tick bg-tick/5" : isWrongPick ? "border-redpen bg-redpen/5" : selected ? "border-ink bg-desk" : "border-rule hover:border-rule-strong",
                      )}
                    >
                      <input
                        type="radio"
                        name={`q-${q.id}`}
                        className="sr-only"
                        checked={selected}
                        onChange={() => setAnswers((a) => ({ ...a, [q.id]: ci }))}
                      />
                      <span
                        className={clsx(
                          "grid size-6 shrink-0 place-items-center rounded-full border text-xs font-bold",
                          selected ? "border-ink bg-ink text-white" : "border-rule-strong text-muted",
                        )}
                        aria-hidden
                      >
                        {LETTERS[ci]}
                      </span>
                      <span className="flex-1">{choice}</span>
                      {r && isCorrect && <Check className="size-5 text-tick" aria-label="Correct answer" />}
                      {isWrongPick && <X className="size-5 text-redpen" aria-label="Your answer" />}
                    </label>
                  );
                })}
              </div>
              {(r?.explanation || (staffView && q.explanation)) && (
                <p className="mt-3 text-sm text-muted">{r?.explanation ?? q.explanation}</p>
              )}
            </fieldset>
          );
        })}
        {!result && (
          <div className="flex items-center gap-4">
            <Button type="submit" loading={attempt.isPending} disabled={answered < quiz.questions.length}>
              Submit answers
            </Button>
            <span className="text-sm text-muted">
              {answered} of {quiz.questions.length} answered
            </span>
          </div>
        )}
      </form>
    </>
  );
}
