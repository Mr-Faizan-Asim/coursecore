import { Archive, Award, Pencil, Send } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { useMyCertificates } from "../../api/certificates";
import { useCourse, useCourseStatus, useEnroll } from "../../api/courses";
import { CourseFacts } from "../../components/courses/CourseRow";
import { TutorChat } from "../../components/ai/TutorChat";
import { Button, ButtonLink } from "../../components/ui/Button";
import { Badge, ErrorState, ProgressStroke } from "../../components/ui/Feedback";
import { Dialog, Tabs } from "../../components/ui/Layout";
import { PageSpinner } from "../../components/ui/Spinner";
import { errorMessage } from "../../lib/api";
import { formatDate, LEVEL_LABEL } from "../../lib/format";
import type { CourseDetail } from "../../lib/types";
import { AnalyticsTab } from "./AnalyticsTab";
import { AnnouncementsTab } from "./AnnouncementsTab";
import { AssignmentsTab } from "./AssignmentsTab";
import { DiscussionsTab } from "./DiscussionsTab";
import { LearnersTab } from "./LearnersTab";
import { LessonsTab } from "./LessonsTab";
import { QuizzesTab } from "./QuizzesTab";

type Tab = "lessons" | "announcements" | "discussions" | "assignments" | "quizzes" | "tutor" | "learners" | "analytics";

function nextLesson(course: CourseDetail) {
  const lessons = course.modules.flatMap((m) => m.lessons);
  return lessons.find((l) => !l.completed) ?? lessons[0];
}

function EnrollmentPanel({ course }: { course: CourseDetail }) {
  const enroll = useEnroll(course.slug);
  const [confirmLeave, setConfirmLeave] = useState(false);
  const enrolled = course.enrollment_status === "active" || course.enrollment_status === "completed";
  const next = nextLesson(course);
  const { data: certificates } = useMyCertificates(enrolled && !course.can_manage);
  const certificate = certificates?.find((c) => c.course === course.slug && c.is_valid);

  if (course.can_manage) return null;
  if (!enrolled) {
    const full = course.capacity !== null && course.student_count >= course.capacity;
    return (
      <div className="sheet flex flex-col gap-3 p-5">
        <p className="text-muted">
          {course.status === "published"
            ? full
              ? "This course is full."
              : "Enroll to unlock every lesson, the assignments and the course tutor."
            : "This course isn't open for enrollment."}
        </p>
        <Button
          disabled={course.status !== "published" || full}
          loading={enroll.isPending}
          onClick={() =>
            enroll.mutate("enroll", {
              onSuccess: () => toast.success(`Enrolled in ${course.title}`),
              onError: (e) => toast.error(errorMessage(e)),
            })
          }
        >
          Enroll in this course
        </Button>
      </div>
    );
  }
  return (
    <div className="sheet flex flex-col gap-4 p-5">
      <ProgressStroke value={course.progress ?? 0} label="Your progress" />
      {next && (
        <div className="flex flex-col gap-1.5">
          <ButtonLink to={`/courses/${course.slug}/lessons/${next.id}`}>
            {course.progress === 100 ? "Review the course" : course.progress ? "Continue learning" : "Start the course"}
          </ButtonLink>
          {course.progress !== 100 && <p className="text-sm text-muted">Next up: {next.title}</p>}
        </div>
      )}
      {certificate && (
        <ButtonLink to={`/certificates/${certificate.code}`} variant="secondary" icon={<Award className="size-4" />}>
          View certificate
        </ButtonLink>
      )}
      <button type="button" className="self-start text-sm text-muted hover:text-redpen" onClick={() => setConfirmLeave(true)}>
        Leave this course
      </button>
      <Dialog open={confirmLeave} onClose={() => setConfirmLeave(false)} title="Leave this course?">
        <p className="mb-5 text-muted">
          You'll lose access to lessons and the tutor. Your progress is kept if you enroll again later.
        </p>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setConfirmLeave(false)}>
            Stay enrolled
          </Button>
          <Button
            variant="danger"
            loading={enroll.isPending}
            onClick={() =>
              enroll.mutate("unenroll", {
                onSuccess: () => {
                  setConfirmLeave(false);
                  toast.success("You left the course");
                },
                onError: (e) => toast.error(errorMessage(e)),
              })
            }
          >
            Leave course
          </Button>
        </div>
      </Dialog>
    </div>
  );
}

function StaffPanel({ course }: { course: CourseDetail }) {
  const status = useCourseStatus(course.slug);
  if (!course.can_manage) return null;
  const run = (action: "publish" | "archive") =>
    status.mutate(action, {
      onSuccess: () => toast.success(action === "publish" ? "Course published" : "Course archived"),
      onError: (e) => toast.error(errorMessage(e)),
    });
  return (
    <div className="sheet flex flex-col gap-3 p-5">
      <p className="flex items-center gap-2 text-sm text-muted">
        Status
        <Badge tone={course.status === "published" ? "good" : course.status === "draft" ? "warn" : "neutral"}>
          {course.status === "published" ? "Published" : course.status === "draft" ? "Draft" : "Archived"}
        </Badge>
      </p>
      <ButtonLink to={`/courses/${course.slug}/edit`} variant="secondary" icon={<Pencil className="size-4" />}>
        Edit course
      </ButtonLink>
      {course.status !== "published" ? (
        <Button loading={status.isPending} onClick={() => run("publish")} icon={<Send className="size-4" />}>
          Publish
        </Button>
      ) : (
        <Button variant="ghost" loading={status.isPending} onClick={() => run("archive")} icon={<Archive className="size-4" />}>
          Archive
        </Button>
      )}
    </div>
  );
}

export function CourseDetailPage() {
  const { slug = "" } = useParams();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const { data: course, isLoading, error, refetch } = useCourse(slug);

  if (isLoading) return <PageSpinner />;
  if (error || !course) return <ErrorState error={error ?? new Error("Course not found")} onRetry={() => void refetch()} />;

  const enrolled = course.enrollment_status === "active" || course.enrollment_status === "completed";
  const tabs: { value: Tab; label: string }[] = [
    { value: "lessons", label: "Lessons" },
    { value: "announcements", label: "Announcements" },
    ...(enrolled || course.can_manage ? [{ value: "discussions" as const, label: "Discussions" }] : []),
    { value: "assignments", label: "Assignments" },
    { value: "quizzes", label: "Quizzes" },
    ...(enrolled || course.can_manage ? [{ value: "tutor" as const, label: "Tutor" }] : []),
    ...(course.can_manage
      ? [
          { value: "learners" as const, label: "Learners" },
          { value: "analytics" as const, label: "Analytics" },
        ]
      : []),
  ];
  const requested = params.get("tab") as Tab | null;
  const tab: Tab = requested && tabs.some((t) => t.value === requested) ? requested : "lessons";

  return (
    <>
      <header className="mb-8 grid gap-6 border-b border-rule pb-8 lg:grid-cols-[minmax(0,1fr)_18rem]">
        <div className="relative min-w-0 pl-6">
          <span className="absolute inset-y-0 left-0 w-2" style={{ background: course.cover_color }} aria-hidden />
          <Link to="/courses" className="mb-3 inline-block text-sm text-muted hover:text-ink hover:underline hover:underline-offset-4">
            All courses
          </Link>
          <p className="mb-1 flex flex-wrap gap-x-3 text-sm text-muted">
            {course.category && <span>{course.category.name}</span>}
            <span>{LEVEL_LABEL[course.level]}</span>
            {course.start_date && (
              <span>
                Runs {formatDate(course.start_date)} to {formatDate(course.end_date)}
              </span>
            )}
          </p>
          <h1 className="text-[2.4rem] leading-[1.1] font-semibold">{course.title}</h1>
          <p className="mt-3 mb-4 max-w-2xl text-lg text-muted">{course.summary}</p>
          <CourseFacts course={course} />
          {course.tags.length > 0 && (
            <ul className="mt-4 flex flex-wrap gap-2">
              {course.tags.map((tag) => (
                <li key={tag}>
                  <Link
                    to={`/courses?scope=catalog&search=${encodeURIComponent(tag)}`}
                    className="rounded-sm bg-paper px-2 py-0.5 text-sm text-ink hover:underline"
                  >
                    #{tag}
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
        <aside className="flex flex-col gap-4">
          <EnrollmentPanel course={course} />
          <StaffPanel course={course} />
        </aside>
      </header>

      <div className="mb-8">
        <Tabs
          label="Course sections"
          tabs={tabs}
          value={tab}
          onChange={(value) => {
            const next = new URLSearchParams(params);
            next.set("tab", value);
            setParams(next, { replace: true });
          }}
        />
      </div>

      {tab === "lessons" && <LessonsTab course={course} />}
      {tab === "announcements" && <AnnouncementsTab course={course} />}
      {tab === "discussions" && <DiscussionsTab course={course} />}
      {tab === "assignments" && <AssignmentsTab course={course} />}
      {tab === "quizzes" && <QuizzesTab course={course} />}
      {tab === "tutor" && <TutorChat courseSlug={course.slug} courseTitle={course.title} />}
      {tab === "learners" && <LearnersTab course={course} />}
      {tab === "analytics" && <AnalyticsTab course={course} onOpenLearners={() => navigate(`?tab=learners`)} />}
    </>
  );
}
