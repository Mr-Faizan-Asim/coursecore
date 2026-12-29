import { Pin } from "lucide-react";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";

import { useAnnouncements, usePostAnnouncement } from "../../api/courses";
import { Button } from "../../components/ui/Button";
import { Checkbox, TextArea, TextField } from "../../components/ui/Field";
import { EmptyState, ErrorState } from "../../components/ui/Feedback";
import { Markdown } from "../../components/ui/Layout";
import { PageSpinner } from "../../components/ui/Spinner";
import { errorMessage } from "../../lib/api";
import { formatDate } from "../../lib/format";
import type { CourseDetail } from "../../lib/types";

function Composer({ slug }: { slug: string }) {
  const post = usePostAnnouncement(slug);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [pinned, setPinned] = useState(false);

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    post.mutate(
      { title, body, pinned },
      {
        onSuccess: () => {
          toast.success("Announcement posted. Learners are being notified.");
          setTitle("");
          setBody("");
          setPinned(false);
        },
        onError: (err) => toast.error(errorMessage(err)),
      },
    );
  }

  return (
    <form onSubmit={onSubmit} className="sheet flex flex-col gap-4 p-5">
      <h2 className="text-lg font-semibold">Post an announcement</h2>
      <TextField label="Title" value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={160} />
      <TextArea label="Message" value={body} onChange={(e) => setBody(e.target.value)} required rows={4} hint="Markdown supported." />
      <Checkbox label="Pin to the top" checked={pinned} onChange={(e) => setPinned(e.target.checked)} />
      <Button type="submit" loading={post.isPending} disabled={!title.trim() || !body.trim()} className="self-start">
        Post announcement
      </Button>
    </form>
  );
}

export function AnnouncementsTab({ course }: { course: CourseDetail }) {
  const { data, isLoading, error } = useAnnouncements(course.slug);
  const unlocked = course.can_manage || course.enrollment_status !== null;

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)]">
      <div>
        {isLoading && <PageSpinner />}
        {error && <ErrorState error={error} />}
        {data && data.results.length === 0 && (
          <EmptyState title="No announcements">
            {unlocked ? "Updates from your instructors will appear here." : "Enroll to see course announcements."}
          </EmptyState>
        )}
        {data && data.results.length > 0 && (
          <ul className="sheet ruled">
            {data.results.map((a) => (
              <li key={a.id} className="px-6 py-5">
                <div className="mb-1 flex items-center gap-2 text-sm text-muted">
                  {a.pinned && <Pin className="size-3.5 text-ink" aria-label="Pinned" />}
                  <span>{formatDate(a.created_at)}</span>
                  {a.author && <span>by {a.author.full_name}</span>}
                </div>
                <h3 className="mb-2 text-lg font-semibold">{a.title}</h3>
                <Markdown className="prose-chat">{a.body}</Markdown>
              </li>
            ))}
          </ul>
        )}
      </div>
      {course.can_manage && <Composer slug={course.slug} />}
    </div>
  );
}
