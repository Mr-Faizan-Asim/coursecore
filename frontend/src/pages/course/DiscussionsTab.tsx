import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { useDiscussions } from "../../api/discussions";
import { DiscussionComposer, DiscussionList } from "../../components/discussions/Discussions";
import { Button } from "../../components/ui/Button";
import { SelectField, TextField } from "../../components/ui/Field";
import { EmptyState, ErrorState } from "../../components/ui/Feedback";
import { PageSpinner } from "../../components/ui/Spinner";
import type { CourseDetail } from "../../lib/types";

type Status = "all" | "open" | "answered";

export function DiscussionsTab({ course }: { course: CourseDetail }) {
  const navigate = useNavigate();
  const [status, setStatus] = useState<Status>("all");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const { data, isLoading, error, refetch } = useDiscussions({
    course: course.slug,
    search: search.trim(),
    answered: status === "all" ? undefined : status === "answered",
    page,
  });
  const filtered = status !== "all" || search.trim() !== "";

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)]">
      <div className="flex min-w-0 flex-col gap-5">
        <div className="grid gap-4 sm:grid-cols-[minmax(0,1fr)_12rem]">
          <TextField
            label="Search discussions"
            type="search"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
          <SelectField
            label="Show"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value as Status);
              setPage(1);
            }}
          >
            <option value="all">Everything</option>
            <option value="open">Waiting for an answer</option>
            <option value="answered">Answered</option>
          </SelectField>
        </div>
        {isLoading && <PageSpinner />}
        {error && <ErrorState error={error} onRetry={() => void refetch()} />}
        {data && data.results.length === 0 && (
          <EmptyState title={filtered ? "Nothing matches" : "No discussions yet"}>
            {filtered ? "Try another search or show everything." : "Ask the first question. Your classmates and instructors can reply."}
          </EmptyState>
        )}
        {data && data.results.length > 0 && <DiscussionList discussions={data.results} />}
        {data && (data.previous || data.next) && (
          <div className="flex justify-between">
            <Button variant="secondary" size="sm" disabled={!data.previous} onClick={() => setPage((p) => p - 1)}>
              Newer
            </Button>
            <Button variant="secondary" size="sm" disabled={!data.next} onClick={() => setPage((p) => p + 1)}>
              Older
            </Button>
          </div>
        )}
      </div>
      <div>
        <DiscussionComposer course={course.slug} onPosted={(d) => navigate(`/courses/${course.slug}/discussions/${d.id}`)} />
      </div>
    </div>
  );
}
