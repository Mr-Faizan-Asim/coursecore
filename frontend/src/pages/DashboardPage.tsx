import clsx from "clsx";
import { Plus, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";

import { useMyLearning } from "../api/courses";
import { useOverview } from "../api/misc";
import { useUser } from "../auth/AuthContext";
import { ActivityChart, CategoryBars } from "../components/charts/Charts";
import { ButtonLink } from "../components/ui/Button";
import { Badge, EmptyState, ErrorState, ProgressStroke } from "../components/ui/Feedback";
import { PageHeader, Section, Stat } from "../components/ui/Layout";
import { PageSpinner } from "../components/ui/Spinner";
import { dueLabel, formatDate, pluralize, timeAgo } from "../lib/format";
import type { Overview } from "../lib/types";

function greeting(now = new Date()) {
  const h = now.getHours();
  if (h < 12) return "Good morning";
  if (h < 18) return "Good afternoon";
  return "Good evening";
}

function StatStrip({ cards }: { cards: Overview["cards"] }) {
  return (
    <div className="sheet mb-10 grid grid-cols-2 divide-rule md:grid-cols-4 md:divide-x [&>*:nth-child(n+3)]:border-t [&>*:nth-child(n+3)]:border-rule md:[&>*:nth-child(n+3)]:border-t-0">
      {cards.map((card) => (
        <Stat key={card.key} label={card.label} value={card.value} hint={card.hint} />
      ))}
    </div>
  );
}

function StudentDashboard({ data }: { data: Overview }) {
  const { data: courses = [] } = useMyLearning();
  const active = courses.filter((c) => c.enrollment_status === "active");
  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
      <div className="flex flex-col gap-10">
        <Section
          title="Continue learning"
          action={
            <Link to="/courses" className="text-sm font-bold text-ink underline-offset-4 hover:underline">
              Browse catalogue
            </Link>
          }
        >
          {active.length === 0 ? (
            <EmptyState
              title="You're not taking any courses yet"
              action={<ButtonLink to="/courses">Find a course</ButtonLink>}
            >
              Enroll in a course and your progress will show up here.
            </EmptyState>
          ) : (
            <ul className="sheet ruled">
              {active.map((course) => (
                <li key={course.id} className="relative py-4 pr-5 pl-7">
                  <span className="absolute inset-y-0 left-0 w-1.5" style={{ background: course.cover_color }} aria-hidden />
                  <Link
                    to={`/courses/${course.slug}`}
                    className="font-serif text-lg font-semibold text-ink hover:underline hover:underline-offset-4"
                  >
                    {course.title}
                  </Link>
                  <ProgressStroke value={course.progress ?? 0} className="mt-2 max-w-md" label={`Progress in ${course.title}`} />
                </li>
              ))}
            </ul>
          )}
        </Section>
        <Section title="Lessons completed in the last two weeks">
          <div className="sheet p-4">
            <ActivityChart data={data.activity} label="Lessons completed" />
          </div>
        </Section>
      </div>

      <div className="flex flex-col gap-10">
        <Section title="Due soon">
          {data.upcoming?.length ? (
            <ul className="sheet ruled">
              {data.upcoming.map((item) => {
                const due = dueLabel(item.due_at);
                return (
                  <li key={item.id} className="px-5 py-3">
                    <Link
                      to={`/courses/${item.course}?tab=assignments`}
                      className="font-bold text-ink hover:underline hover:underline-offset-4"
                    >
                      {item.title}
                    </Link>
                    <p className="text-sm text-muted">{item.course_title}</p>
                    <p className="mt-1 flex items-center gap-2 text-sm">
                      {item.submitted ? (
                        <Badge tone="good">Submitted</Badge>
                      ) : (
                        <span className={clsx(due.tone === "overdue" && "text-redpen", due.tone === "soon" && "font-bold text-ink")}>
                          {due.text}
                        </span>
                      )}
                    </p>
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="text-muted">Nothing due. Enjoy the breathing room.</p>
          )}
        </Section>
        <Section title="Recent grades">
          {data.recent_grades?.length ? (
            <ul className="sheet ruled">
              {data.recent_grades.map((g) => (
                <li key={g.id} className="flex items-baseline justify-between gap-3 px-5 py-3">
                  <span className="min-w-0">
                    <span className="block truncate font-bold text-ink">{g.assignment}</span>
                    <span className="text-sm text-muted">{g.course_title}</span>
                  </span>
                  <span className="font-serif text-lg font-semibold whitespace-nowrap text-ink tabular-nums">
                    {g.score}
                    <span className="text-sm text-muted">/{g.max_points}</span>
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-muted">Grades appear here once your instructor marks your work.</p>
          )}
        </Section>
      </div>
    </div>
  );
}

function InstructorDashboard({ data }: { data: Overview }) {
  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
      <div className="flex flex-col gap-10">
        <Section
          title="Your courses"
          action={
            <ButtonLink to="/courses/new" size="sm" variant="secondary" icon={<Plus className="size-4" />}>
              New course
            </ButtonLink>
          }
        >
          {data.courses?.length ? (
            <div className="sheet overflow-x-auto">
              <table className="w-full text-left">
                <thead className="border-b border-rule text-sm text-muted">
                  <tr>
                    <th className="px-5 py-2.5 font-normal">Course</th>
                    <th className="px-3 py-2.5 text-right font-normal">Learners</th>
                    <th className="w-48 px-5 py-2.5 font-normal">Average progress</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-rule">
                  {data.courses.map((c) => (
                    <tr key={c.slug}>
                      <td className="px-5 py-3">
                        <Link to={`/courses/${c.slug}`} className="font-bold text-ink hover:underline hover:underline-offset-4">
                          {c.title}
                        </Link>
                        {c.status !== "published" && (
                          <span className="ml-2">
                            <Badge tone={c.status === "draft" ? "warn" : "neutral"}>
                              {c.status === "draft" ? "Draft" : "Archived"}
                            </Badge>
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-3 text-right tabular-nums">{c.students}</td>
                      <td className="px-5 py-3">
                        <ProgressStroke value={c.avg_progress} label={`Average progress in ${c.title}`} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState title="No courses yet" action={<ButtonLink to="/courses/new">Create a course</ButtonLink>}>
              Draft a course by hand, or let AI Studio propose an outline you can edit.
            </EmptyState>
          )}
        </Section>
        <Section title="New enrollments in the last 30 days">
          <div className="sheet p-4">
            <ActivityChart data={data.activity} label="New enrollments" />
          </div>
        </Section>
      </div>
      <div className="flex flex-col gap-10">
        <Section
          title="Waiting for grading"
          action={
            <Link to="/grading" className="text-sm font-bold text-ink underline-offset-4 hover:underline">
              Open grading
            </Link>
          }
        >
          {data.to_grade?.length ? (
            <ul className="sheet ruled">
              {data.to_grade.map((s) => (
                <li key={s.id} className="px-5 py-3">
                  <Link to={`/grading?submission=${s.id}`} className="font-bold text-ink hover:underline hover:underline-offset-4">
                    {s.student}
                  </Link>
                  <p className="text-sm text-muted">
                    {s.assignment}, submitted {timeAgo(s.submitted_at)}
                  </p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-muted">You're all caught up.</p>
          )}
        </Section>
        <div className="sheet flex flex-col gap-3 p-5">
          <h2 className="text-lg font-semibold">Plan a course with AI</h2>
          <p className="text-muted">
            Describe a topic and AI Studio drafts modules and lessons, reviews them and revises before you see the result.
          </p>
          <ButtonLink to="/ai-studio" variant="secondary" className="self-start" icon={<Sparkles className="size-4" />}>
            Open AI Studio
          </ButtonLink>
        </div>
      </div>
    </div>
  );
}

function AdminDashboard({ data }: { data: Overview }) {
  return (
    <div className="grid gap-10 lg:grid-cols-2">
      <Section title="Enrollments in the last 30 days" className="lg:col-span-2">
        <div className="sheet p-4">
          <ActivityChart data={data.activity} label="New enrollments" height={220} />
        </div>
      </Section>
      <Section
        title="People"
        action={
          <Link to="/users" className="text-sm font-bold text-ink underline-offset-4 hover:underline">
            Manage people
          </Link>
        }
      >
        <div className="sheet p-5">
          <CategoryBars data={data.users_by_role ?? []} labelKey="role" />
        </div>
      </Section>
      <Section title="Courses by status">
        <div className="sheet p-5">
          <CategoryBars data={data.courses_by_status ?? []} labelKey="status" />
        </div>
      </Section>
      <Section title="Most popular courses" className="lg:col-span-2">
        <ol className="sheet ruled">
          {(data.top_courses ?? []).map((c, i) => (
            <li key={c.slug} className="flex items-center gap-4 px-5 py-3">
              <span className="w-5 text-right font-serif font-semibold text-muted">{i + 1}</span>
              <Link to={`/courses/${c.slug}`} className="flex-1 font-bold text-ink hover:underline hover:underline-offset-4">
                {c.title}
              </Link>
              <span className="text-sm text-muted">{pluralize(c.students, "learner")}</span>
            </li>
          ))}
        </ol>
      </Section>
    </div>
  );
}

export function DashboardPage() {
  const user = useUser();
  const { data, isLoading, error, refetch } = useOverview();

  const subtitle = (() => {
    if (!data) return null;
    if (data.role === "student") {
      const pending = data.upcoming?.filter((u) => !u.submitted).length ?? 0;
      return pending ? `You have ${pluralize(pending, "assignment")} to hand in.` : "You're up to date with your coursework.";
    }
    if (data.role === "instructor") {
      const pending = data.cards.find((c) => c.key === "pending")?.value ?? 0;
      return pending ? `${pluralize(pending, "submission")} waiting for your feedback.` : "No submissions waiting for feedback.";
    }
    return `Platform overview for ${formatDate(new Date().toISOString())}.`;
  })();

  return (
    <>
      <PageHeader title={`${greeting()}, ${user.first_name || user.email.split("@")[0]}`} description={subtitle} />
      {isLoading && <PageSpinner />}
      {error && <ErrorState error={error} onRetry={() => void refetch()} />}
      {data && (
        <>
          <StatStrip cards={data.cards} />
          {data.role === "student" && <StudentDashboard data={data} />}
          {data.role === "instructor" && <InstructorDashboard data={data} />}
          {data.role === "admin" && <AdminDashboard data={data} />}
        </>
      )}
    </>
  );
}
