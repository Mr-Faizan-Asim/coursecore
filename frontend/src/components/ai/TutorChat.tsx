import clsx from "clsx";
import { MessageSquarePlus, SendHorizontal, Trash2 } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";

import { useAskTutor, useCreateThread, useDeleteThread, useTutorThread, useTutorThreads } from "../../api/ai";
import { errorMessage } from "../../lib/api";
import { timeAgo } from "../../lib/format";
import type { TutorMessage } from "../../lib/types";
import { Button } from "../ui/Button";
import { Markdown } from "../ui/Layout";
import { Spinner } from "../ui/Spinner";
import { RunTrace } from "./RunTrace";

const STARTERS = [
  "Explain the key idea of the last lesson in simple terms",
  "When is my next assignment due?",
  "Give me a practice question on this module",
];

function MessageView({ message, courseSlug }: { message: TutorMessage; courseSlug: string }) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <p className="max-w-[85%] rounded-sm bg-ink px-4 py-2.5 whitespace-pre-line text-white">{message.content}</p>
      </div>
    );
  }
  return (
    <div className="max-w-[92%] border-l-2 border-margin pl-4">
      <p className="mb-1 text-sm font-bold text-ink">Tutor</p>
      <Markdown className="prose-chat">{message.content}</Markdown>
      {message.citations.length > 0 && (
        <div className="mt-3 text-sm">
          <p className="text-muted">From the course:</p>
          <ol className="mt-1 list-decimal pl-5">
            {message.citations.map((c) => (
              <li key={c.lesson_id}>
                <Link to={`/courses/${courseSlug}/lessons/${c.lesson_id}`} className="text-ink underline underline-offset-4">
                  {c.title}
                </Link>
              </li>
            ))}
          </ol>
        </div>
      )}
      {message.trace.length > 0 && (
        <details className="mt-2 text-sm">
          <summary className="cursor-pointer text-muted hover:text-ink">How this answer was put together</summary>
          <div className="mt-2">
            <RunTrace steps={message.trace} compact />
          </div>
        </details>
      )}
    </div>
  );
}

export function TutorChat({ courseSlug, courseTitle }: { courseSlug: string; courseTitle: string }) {
  const { data: threads } = useTutorThreads(courseSlug);
  const [threadId, setThreadId] = useState<number | null>(null);
  const activeId = threadId ?? threads?.results[0]?.id ?? null;
  const { data: thread, isLoading } = useTutorThread(activeId);
  const createThread = useCreateThread();
  const deleteThread = useDeleteThread();
  const ask = useAskTutor();
  const [draft, setDraft] = useState("");
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  // Keep the newest message in view inside the conversation pane.
  useEffect(() => {
    const el = scrollRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [thread?.messages?.length, ask.isPending, pendingQuestion]);

  async function send(question: string) {
    const text = question.trim();
    if (!text || ask.isPending || createThread.isPending) return;
    setDraft("");
    let targetId = activeId;
    if (!targetId) {
      // First question in a fresh conversation: create the thread, then ask.
      setPendingQuestion(text);
      try {
        const created = await createThread.mutateAsync(courseSlug);
        targetId = created.id;
        setThreadId(created.id);
      } catch (e) {
        setPendingQuestion(null);
        toast.error(errorMessage(e));
        return;
      }
    }
    ask.mutate(
      { threadId: targetId, content: text },
      {
        onError: (e) => toast.error(errorMessage(e)),
        onSettled: () => setPendingQuestion(null),
      },
    );
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    void send(draft);
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void send(draft);
    }
  }

  const messages = thread?.messages ?? [];
  const busy = ask.isPending || createThread.isPending || Boolean(pendingQuestion);

  return (
    <div className="grid gap-6 lg:grid-cols-[15rem_minmax(0,1fr)]">
      <aside className="flex flex-col gap-3">
        <Button
          variant="secondary"
          size="sm"
          icon={<MessageSquarePlus className="size-4" />}
          loading={createThread.isPending && !pendingQuestion}
          onClick={() =>
            createThread.mutate(courseSlug, {
              onSuccess: (t) => setThreadId(t.id),
              onError: (e) => toast.error(errorMessage(e)),
            })
          }
        >
          New conversation
        </Button>
        <ul className="flex flex-col">
          {threads?.results.map((t) => (
            <li key={t.id} className="group flex items-center">
              <button
                type="button"
                onClick={() => setThreadId(t.id)}
                className={clsx(
                  "min-w-0 flex-1 rounded-sm px-2 py-2 text-left",
                  t.id === activeId ? "bg-paper" : "hover:bg-paper/60",
                )}
              >
                <span className={clsx("block truncate text-sm font-bold", t.id === activeId ? "text-ink" : "text-muted")}>
                  {t.title}
                </span>
                <span className="text-xs text-muted">{timeAgo(t.updated_at)}</span>
              </button>
              <button
                type="button"
                aria-label={`Delete conversation ${t.title}`}
                className="p-1.5 text-muted opacity-0 group-hover:opacity-100 hover:text-redpen focus:opacity-100"
                onClick={() =>
                  deleteThread.mutate(t.id, {
                    onSuccess: () => {
                      if (t.id === activeId) setThreadId(null);
                    },
                  })
                }
              >
                <Trash2 className="size-4" />
              </button>
            </li>
          ))}
        </ul>
      </aside>

      <section className="sheet flex min-h-[28rem] flex-col" aria-label="Tutor conversation">
        <div ref={scrollRef} className="max-h-[62dvh] flex-1 space-y-6 overflow-y-auto px-6 py-6" aria-live="polite">
          {isLoading && <Spinner label="Loading conversation" />}
          {!isLoading && messages.length === 0 && !busy && (
            <div className="max-w-lg">
              <h3 className="mb-2 text-xl font-semibold">Ask about {courseTitle}</h3>
              <p className="mb-4 text-muted">
                The tutor answers from this course's lessons and tells you which lesson each answer comes from.
                It won't do graded work for you, but it will help you understand it.
              </p>
              <ul className="flex flex-col gap-2">
                {STARTERS.map((s) => (
                  <li key={s}>
                    <button
                      type="button"
                      onClick={() => void send(s)}
                      className="rounded-sm border border-rule-strong px-3 py-1.5 text-left text-sm text-ink hover:border-ink"
                    >
                      {s}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {messages.map((m) => (
            <MessageView key={m.id} message={m} courseSlug={courseSlug} />
          ))}
          {pendingQuestion && !messages.some((m) => m.role === "user" && m.content === pendingQuestion) && (
            <div className="flex justify-end">
              <p className="max-w-[85%] rounded-sm bg-ink px-4 py-2.5 text-white">{pendingQuestion}</p>
            </div>
          )}
          {busy && (
            <div className="flex items-center gap-1.5 border-l-2 border-margin pl-4 text-muted" role="status">
              <span className="sr-only">Tutor is thinking</span>
              <span className="typing-dot size-2 rounded-full bg-ink" />
              <span className="typing-dot size-2 rounded-full bg-ink [animation-delay:150ms]" />
              <span className="typing-dot size-2 rounded-full bg-ink [animation-delay:300ms]" />
            </div>
          )}
        </div>
        <form onSubmit={onSubmit} className="flex items-end gap-3 border-t border-rule p-4">
          <label className="flex-1">
            <span className="sr-only">Your question</span>
            <textarea
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={onKeyDown}
              rows={2}
              maxLength={4000}
              placeholder="Ask a question about the course"
              className="w-full resize-none rounded-sm border border-rule-strong px-3 py-2 focus:border-ink focus:outline-none"
            />
          </label>
          <Button type="submit" disabled={!draft.trim() || busy} icon={<SendHorizontal className="size-4" />}>
            Ask
          </Button>
        </form>
      </section>
    </div>
  );
}
