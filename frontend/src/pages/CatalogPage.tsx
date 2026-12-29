import { Plus, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { useCategories, useCourses, type CourseFilters } from "../api/courses";
import { useAuth } from "../auth/AuthContext";
import { CourseRow } from "../components/courses/CourseRow";
import { Button, ButtonLink } from "../components/ui/Button";
import { EmptyState, ErrorState } from "../components/ui/Feedback";
import { PageHeader, Tabs } from "../components/ui/Layout";
import { PageSpinner } from "../components/ui/Spinner";
import { pluralize } from "../lib/format";

type Scope = "catalog" | "enrolled" | "teaching";

export function CatalogPage() {
  const { hasRole } = useAuth();
  const teaches = hasRole("instructor", "admin");
  const [params, setParams] = useSearchParams();
  const scope = (params.get("scope") as Scope) || (teaches ? "teaching" : "catalog");
  const page = Number(params.get("page") ?? 1);
  const [searchDraft, setSearchDraft] = useState(params.get("search") ?? "");

  const filters: CourseFilters = {
    scope: hasRole("admin") && scope === "teaching" ? "" : scope,
    search: params.get("search") ?? "",
    category: params.get("category") ?? "",
    level: params.get("level") ?? "",
    page,
  };
  const { data, isLoading, isFetching, error, refetch } = useCourses(filters);
  const { data: categories = [] } = useCategories();

  function update(next: Record<string, string>) {
    const merged = new URLSearchParams(params);
    for (const [key, value] of Object.entries(next)) {
      if (value) merged.set(key, value);
      else merged.delete(key);
    }
    if (!("page" in next)) merged.delete("page");
    setParams(merged, { replace: true });
  }

  // Debounce search typing into the URL.
  useEffect(() => {
    const handle = setTimeout(() => {
      if ((params.get("search") ?? "") !== searchDraft) update({ search: searchDraft });
    }, 300);
    return () => clearTimeout(handle);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchDraft]);

  const tabs: { value: Scope; label: string }[] = [
    ...(teaches ? [{ value: "teaching" as const, label: hasRole("admin") ? "All courses" : "Teaching" }] : []),
    { value: "catalog", label: "Catalogue" },
    { value: "enrolled", label: "My learning" },
  ];
  const pages = data ? Math.max(1, Math.ceil(data.count / 20)) : 1;

  return (
    <>
      <PageHeader
        title="Courses"
        description={
          scope === "teaching"
            ? "Courses you run, including drafts only you and your co-instructors can see."
            : "Published courses open for enrollment."
        }
        actions={
          teaches && (
            <ButtonLink to="/courses/new" icon={<Plus className="size-4" />}>
              New course
            </ButtonLink>
          )
        }
      />

      <div className="mb-6 flex flex-col gap-5">
        <Tabs label="Course lists" tabs={tabs} value={scope} onChange={(value) => update({ scope: value })} />
        <div className="flex flex-wrap items-end gap-3">
          <label className="relative min-w-60 flex-1">
            <span className="sr-only">Search courses</span>
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted" aria-hidden />
            <input
              type="search"
              value={searchDraft}
              onChange={(e) => setSearchDraft(e.target.value)}
              placeholder="Search by title or topic"
              className="h-10 w-full rounded-sm border border-rule-strong bg-paper pr-3 pl-9 focus:border-ink focus:outline-none"
            />
          </label>
          <select
            aria-label="Category"
            value={filters.category}
            onChange={(e) => update({ category: e.target.value })}
            className="h-10 rounded-sm border border-rule-strong bg-paper px-3"
          >
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c.slug} value={c.slug}>
                {c.name}
              </option>
            ))}
          </select>
          <select
            aria-label="Level"
            value={filters.level}
            onChange={(e) => update({ level: e.target.value })}
            className="h-10 rounded-sm border border-rule-strong bg-paper px-3"
          >
            <option value="">Any level</option>
            <option value="beginner">Beginner</option>
            <option value="intermediate">Intermediate</option>
            <option value="advanced">Advanced</option>
          </select>
        </div>
      </div>

      {isLoading && <PageSpinner />}
      {error && <ErrorState error={error} onRetry={() => void refetch()} />}
      {data && (
        <>
          <p className="mb-3 text-sm text-muted" aria-live="polite">
            {isFetching ? "Updating…" : pluralize(data.count, "course")}
          </p>
          {data.results.length === 0 ? (
            <EmptyState
              title={scope === "enrolled" ? "You haven't enrolled in anything yet" : "No courses match"}
              action={
                scope === "enrolled" ? (
                  <Button variant="secondary" onClick={() => update({ scope: "catalog" })}>
                    Browse the catalogue
                  </Button>
                ) : undefined
              }
            >
              {scope === "enrolled"
                ? "Courses you enroll in appear here with your progress."
                : "Try a different search, or clear the category and level filters."}
            </EmptyState>
          ) : (
            <div className="sheet ruled">
              {data.results.map((course) => (
                <CourseRow key={course.id} course={course} />
              ))}
            </div>
          )}
          {pages > 1 && (
            <nav aria-label="Pagination" className="mt-6 flex items-center justify-between">
              <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => update({ page: String(page - 1) })}>
                Previous
              </Button>
              <span className="text-sm text-muted">
                Page {page} of {pages}
              </span>
              <Button
                variant="secondary"
                size="sm"
                disabled={page >= pages}
                onClick={() => update({ page: String(page + 1) })}
              >
                Next
              </Button>
            </nav>
          )}
        </>
      )}
    </>
  );
}
