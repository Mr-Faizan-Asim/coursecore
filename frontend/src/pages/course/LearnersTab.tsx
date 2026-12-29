import { useCourseStudents } from "../../api/courses";
import { Badge, EmptyState, ErrorState, ProgressStroke } from "../../components/ui/Feedback";
import { Avatar } from "../../components/ui/Layout";
import { PageSpinner } from "../../components/ui/Spinner";
import { formatDate, timeAgo } from "../../lib/format";
import type { CourseDetail } from "../../lib/types";

const STATUS = {
  active: { label: "Active", tone: "ink" },
  completed: { label: "Completed", tone: "good" },
  dropped: { label: "Left", tone: "neutral" },
} as const;

export function LearnersTab({ course }: { course: CourseDetail }) {
  const { data, isLoading, error } = useCourseStudents(course.slug);
  if (isLoading) return <PageSpinner />;
  if (error) return <ErrorState error={error} />;
  if (!data?.results.length) {
    return <EmptyState title="No learners yet">Learners show up here as soon as they enroll.</EmptyState>;
  }
  return (
    <div className="sheet overflow-x-auto">
      <table className="w-full min-w-[40rem] text-left">
        <thead className="border-b border-rule text-sm text-muted">
          <tr>
            <th className="px-5 py-2.5 font-normal">Learner</th>
            <th className="px-3 py-2.5 font-normal">Status</th>
            <th className="w-56 px-3 py-2.5 font-normal">Progress</th>
            <th className="px-3 py-2.5 font-normal">Enrolled</th>
            <th className="px-5 py-2.5 font-normal">Last active</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-rule">
          {data.results.map((e) => (
            <tr key={e.id}>
              <td className="px-5 py-3">
                <span className="flex items-center gap-3">
                  <Avatar name={e.user.full_name || e.user.email} />
                  <span>
                    <span className="block font-bold text-ink">{e.user.full_name}</span>
                    <span className="text-sm text-muted">{e.user.email}</span>
                  </span>
                </span>
              </td>
              <td className="px-3 py-3">
                <Badge tone={STATUS[e.status].tone}>{STATUS[e.status].label}</Badge>
              </td>
              <td className="px-3 py-3">
                <ProgressStroke value={e.progress} label={`${e.user.full_name} progress`} />
              </td>
              <td className="px-3 py-3 text-sm text-muted">{formatDate(e.enrolled_at)}</td>
              <td className="px-5 py-3 text-sm text-muted">{timeAgo(e.last_accessed_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
