import { Check, Lock, Pin } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";

import { useStartDiscussion } from "../../api/discussions";
import { errorMessage } from "../../lib/api";
import { authorName, pluralize, timeAgo } from "../../lib/format";
import type { Discussion } from "../../lib/types";
import { Button } from "../ui/Button";
import { TextArea, TextField } from "../ui/Field";
import { Badge } from "../ui/Feedback";

export function DiscussionList({ discussions, showLesson = true }: { discussions: Discussion[]; showLesson?: boolean }) {
  return (
    <ul className="sheet ruled">
      {discussions.map((d) => (
        <li key={d.id} className="flex items-start justify-between gap-4 px-5 py-4">
          <div className="min-w-0">
            <Link
              to={`/courses/${d.course}/discussions/${d.id}`}
              className="font-bold break-words text-ink hover:underline hover:underline-offset-4"
            >
              {d.pinned && <Pin className="mr-1.5 inline size-3.5" aria-label="Pinned" />}
              {d.locked && <Lock className="mr-1.5 inline size-3.5" aria-label="Locked" />}
              {d.title}
            </Link>
            <p className="text-sm text-muted">
              {authorName(d.author)}, active {timeAgo(d.last_activity_at)}
              {showLesson && d.lesson_title && <> in {d.lesson_title}</>}
            </p>
          </div>
          <div className="flex shrink-0 flex-col items-end gap-1 text-sm text-muted">
            <span>{pluralize(d.reply_count, "reply", "replies")}</span>
            {d.is_answered && (
              <Badge tone="good">
                <Check className="mr-1 size-3" aria-hidden /> Answered
              </Badge>
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}

export function DiscussionComposer({
  course,
  lesson,
  heading = "Start a discussion",
  onPosted,
}: {
  course: string;
  lesson?: number;
  heading?: string;
  onPosted?: (discussion: Discussion) => void;
}) {
  const start = useStartDiscussion();
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    start.mutate(
      { course, lesson: lesson ?? null, title: title.trim(), body: body.trim() },
      {
        onSuccess: (discussion) => {
          setTitle("");
          setBody("");
          toast.success("Posted. Your instructors have been notified.");
          onPosted?.(discussion);
        },
        onError: (err) => toast.error(errorMessage(err)),
      },
    );
  }

  return (
    <form onSubmit={onSubmit} className="sheet flex flex-col gap-4 p-5">
      <h2 className="text-lg font-semibold">{heading}</h2>
      <TextField label="Title" value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={160} />
      <TextArea
        label="Details"
        value={body}
        onChange={(e) => setBody(e.target.value)}
        required
        rows={5}
        maxLength={10000}
        hint="Say what you tried. Markdown supported."
      />
      <Button type="submit" loading={start.isPending} disabled={!title.trim() || !body.trim()} className="self-start">
        Post
      </Button>
    </form>
  );
}
