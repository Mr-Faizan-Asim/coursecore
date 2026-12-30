import clsx from "clsx";
import { Check, Lock, LockOpen, Pin, PinOff, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";

import {
  useAddReply,
  useDeleteDiscussion,
  useDeleteReply,
  useDiscussion,
  useModerateDiscussion,
  useSetAnswer,
} from "../api/discussions";
import { useUser } from "../auth/AuthContext";
import { Button } from "../components/ui/Button";
import { TextArea } from "../components/ui/Field";
import { Badge, ErrorState } from "../components/ui/Feedback";
import { Avatar, Dialog, Markdown, PageHeader } from "../components/ui/Layout";
import { PageSpinner } from "../components/ui/Spinner";
import { errorMessage } from "../lib/api";
import { authorName, pluralize, timeAgo } from "../lib/format";
import type { DiscussionAuthor } from "../lib/types";

function Byline({ author, date }: { author: DiscussionAuthor | null; date: string }) {
  return (
    <div className="flex items-center gap-3">
      <Avatar name={authorName(author)} />
      <div className="flex flex-wrap items-center gap-x-2 text-sm">
        <span className="font-bold text-ink">{authorName(author)}</span>
        {author && author.role !== "student" && <Badge tone="ink">{author.role === "admin" ? "Administrator" : "Instructor"}</Badge>}
        <span className="text-muted">{timeAgo(date)}</span>
      </div>
    </div>
  );
}

export function DiscussionPage() {
  const { slug = "", discussionId } = useParams();
  const id = Number(discussionId);
  const navigate = useNavigate();
  const user = useUser();
  const { data: discussion, isLoading, error, refetch } = useDiscussion(id);
  const addReply = useAddReply(id);
  const moderate = useModerateDiscussion(id);
  const setAnswer = useSetAnswer();
  const deleteReply = useDeleteReply();
  const deleteDiscussion = useDeleteDiscussion();
  const [body, setBody] = useState("");
  const [confirming, setConfirming] = useState<"discussion" | number | null>(null);

  if (isLoading) return <PageSpinner />;
  if (error || !discussion) return <ErrorState error={error} onRetry={() => void refetch()} />;

  const isAuthor = discussion.author?.id === user.id;
  const canModerate = discussion.can_moderate;
  const canReply = !discussion.locked || canModerate;
  const onError = (e: unknown) => toast.error(errorMessage(e));

  function onReply(e: FormEvent) {
    e.preventDefault();
    addReply.mutate(body.trim(), { onSuccess: () => setBody(""), onError });
  }

  function onConfirmDelete() {
    if (confirming === "discussion") {
      deleteDiscussion.mutate(id, {
        onSuccess: () => {
          toast.success("Discussion deleted");
          navigate(`/courses/${slug}?tab=discussions`, { replace: true });
        },
        onError,
      });
    } else if (confirming !== null) {
      deleteReply.mutate(confirming, { onSuccess: () => setConfirming(null), onError });
    }
  }

  return (
    <div className="max-w-3xl">
      <PageHeader
        title={<span className="break-words">{discussion.title}</span>}
        back={{ to: `/courses/${slug}?tab=discussions`, label: "All discussions" }}
        description={
          discussion.lesson && (
            <>
              About the lesson{" "}
              <Link to={`/courses/${slug}/lessons/${discussion.lesson}`} className="text-ink underline underline-offset-4">
                {discussion.lesson_title}
              </Link>
            </>
          )
        }
        actions={
          (canModerate || isAuthor) && (
            <>
              {canModerate && (
                <>
                  <Button
                    variant="secondary"
                    size="sm"
                    icon={discussion.pinned ? <PinOff className="size-4" /> : <Pin className="size-4" />}
                    onClick={() => moderate.mutate({ pinned: !discussion.pinned }, { onError })}
                  >
                    {discussion.pinned ? "Unpin" : "Pin"}
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    icon={discussion.locked ? <LockOpen className="size-4" /> : <Lock className="size-4" />}
                    onClick={() => moderate.mutate({ locked: !discussion.locked }, { onError })}
                  >
                    {discussion.locked ? "Unlock" : "Lock"}
                  </Button>
                </>
              )}
              <Button variant="danger" size="sm" icon={<Trash2 className="size-4" />} onClick={() => setConfirming("discussion")}>
                Delete
              </Button>
            </>
          )
        }
      />

      <article className="sheet flex flex-col gap-4 px-6 py-5">
        <Byline author={discussion.author} date={discussion.created_at} />
        <Markdown className="prose-chat break-words">{discussion.body}</Markdown>
      </article>

      <h2 className="mt-10 mb-3 text-xl font-semibold">{pluralize(discussion.replies.length, "reply", "replies")}</h2>
      {discussion.replies.length > 0 && (
        <ul className="sheet ruled">
          {discussion.replies.map((reply) => (
            <li key={reply.id} className={clsx("flex flex-col gap-3 px-6 py-5", reply.is_answer && "border-l-4 border-l-tick")}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <Byline author={reply.author} date={reply.created_at} />
                {reply.is_answer && <Badge tone="good">Accepted answer</Badge>}
              </div>
              <Markdown className="prose-chat break-words">{reply.body}</Markdown>
              <div className="flex gap-2">
                {(isAuthor || canModerate) && (
                  <Button
                    variant="ghost"
                    size="sm"
                    icon={<Check className="size-4" />}
                    disabled={setAnswer.isPending}
                    onClick={() => setAnswer.mutate({ id: reply.id, accepted: !reply.is_answer }, { onError })}
                  >
                    {reply.is_answer ? "Remove as answer" : "Accept as answer"}
                  </Button>
                )}
                {(reply.author?.id === user.id || canModerate) && (
                  <Button variant="ghost" size="sm" icon={<Trash2 className="size-4" />} onClick={() => setConfirming(reply.id)}>
                    Delete reply
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}

      {canReply ? (
        <form onSubmit={onReply} className="mt-8 flex flex-col gap-4">
          <TextArea
            label="Your reply"
            value={body}
            onChange={(e) => setBody(e.target.value)}
            required
            maxLength={10000}
            hint={discussion.locked ? "This discussion is locked. Only course staff can reply." : "Markdown supported."}
          />
          <Button type="submit" loading={addReply.isPending} disabled={!body.trim()} className="self-start">
            Post reply
          </Button>
        </form>
      ) : (
        <p className="mt-8 flex items-center gap-2 text-muted">
          <Lock className="size-4" aria-hidden /> An instructor locked this discussion, so it no longer takes replies.
        </p>
      )}

      <Dialog
        open={confirming !== null}
        onClose={() => setConfirming(null)}
        title={confirming === "discussion" ? "Delete this discussion?" : "Delete this reply?"}
      >
        <p className="mb-5 text-muted">
          {confirming === "discussion" ? "Every reply is deleted with it. This can't be undone." : "This can't be undone."}
        </p>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setConfirming(null)}>
            Keep it
          </Button>
          <Button variant="danger" loading={deleteDiscussion.isPending || deleteReply.isPending} onClick={onConfirmDelete}>
            Delete
          </Button>
        </div>
      </Dialog>
    </div>
  );
}
