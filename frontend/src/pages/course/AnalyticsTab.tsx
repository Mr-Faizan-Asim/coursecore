import { useCourseAnalytics } from "../../api/courses";
import { ActivityChart, CategoryBars } from "../../components/charts/Charts";
import { ErrorState } from "../../components/ui/Feedback";
import { Section, Stat } from "../../components/ui/Layout";
import { PageSpinner } from "../../components/ui/Spinner";
import type { CourseDetail } from "../../lib/types";

export function AnalyticsTab({ course, onOpenLearners }: { course: CourseDetail; onOpenLearners: () => void }) {
  const { data, isLoading, error } = useCourseAnalytics(course.slug);
  if (isLoading) return <PageSpinner />;
  if (error || !data) return <ErrorState error={error} />;

  const quizAvg = data.quizzes.length
    ? Math.round(data.quizzes.reduce((s, q) => s + q.avg_score, 0) / data.quizzes.length)
    : 0;
  const submissions = data.assignments.reduce((s, a) => s + a.submissions, 0);

  return (
    <div className="flex flex-col gap-10">
      <div className="sheet grid grid-cols-2 md:grid-cols-4 md:divide-x md:divide-rule">
        <button type="button" onClick={onOpenLearners} className="text-left hover:bg-desk/60">
          <Stat label="Learners" value={data.students} />
        </button>
        <Stat label="Average progress" value={data.avg_progress} hint="%" />
        <Stat label="Submissions" value={submissions} />
        <Stat label="Quiz average" value={quizAvg} hint="%" />
      </div>

      <div className="grid gap-10 lg:grid-cols-2">
        <Section title="Where learners are">
          <div className="sheet p-5">
            <CategoryBars data={data.progress_distribution} labelKey="bucket" />
          </div>
        </Section>
        <Section title="Lesson completion">
          <div className="sheet p-5">
            {data.lesson_completion.length ? (
              <CategoryBars data={data.lesson_completion} labelKey="lesson" valueKey="rate" suffix="%" max={100} />
            ) : (
              <p className="text-muted">No lessons yet.</p>
            )}
          </div>
        </Section>
        <Section title="Assignments">
          <ul className="sheet ruled">
            {data.assignments.map((a) => (
              <li key={a.id} className="flex items-baseline justify-between gap-3 px-5 py-3">
                <span className="font-bold text-ink">{a.title}</span>
                <span className="text-sm text-muted">
                  {a.submissions} in, average {a.avg_score ?? "—"}/{a.max_points}
                </span>
              </li>
            ))}
            {data.assignments.length === 0 && <li className="px-5 py-3 text-muted">No assignments.</li>}
          </ul>
        </Section>
        <Section title="Quizzes">
          <ul className="sheet ruled">
            {data.quizzes.map((q) => (
              <li key={q.id} className="flex items-baseline justify-between gap-3 px-5 py-3">
                <span className="font-bold text-ink">{q.title}</span>
                <span className="text-sm text-muted">
                  {q.attempts} attempts, {q.pass_rate}% passed
                </span>
              </li>
            ))}
            {data.quizzes.length === 0 && <li className="px-5 py-3 text-muted">No quizzes.</li>}
          </ul>
        </Section>
      </div>

      <Section title="Enrollments in the last 30 days">
        <div className="sheet p-4">
          <ActivityChart data={data.enrollment_trend} label="New enrollments" />
        </div>
      </Section>
    </div>
  );
}
