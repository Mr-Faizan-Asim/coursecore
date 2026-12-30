import clsx from "clsx";
import { Search } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import { useCourses, useMyLearning } from "../api/courses";
import { useMarkRead, useNotifications, useUpdateUser, useUsers } from "../api/misc";
import { useAuth, useUser } from "../auth/AuthContext";
import { TutorChat } from "../components/ai/TutorChat";
import { Button, ButtonLink } from "../components/ui/Button";
import { TextArea, TextField } from "../components/ui/Field";
import { Badge, EmptyState, ErrorState } from "../components/ui/Feedback";
import { Avatar, PageHeader, Section, Tabs } from "../components/ui/Layout";
import { PageSpinner } from "../components/ui/Spinner";
import { api, errorMessage, fieldErrors } from "../lib/api";
import { formatDate, timeAgo } from "../lib/format";
import type { Role, User } from "../lib/types";

// --- Tutor ------------------------------------------------------------------------------

export function TutorPage() {
  const { hasRole } = useAuth();
  const [params, setParams] = useSearchParams();
  const { data: learning = [], isLoading: loadingLearning } = useMyLearning();
  const { data: teaching, isLoading: loadingTeaching } = useCourses({ scope: "teaching" });
  const courses = [
    ...learning.map((c) => ({ slug: c.slug, title: c.title })),
    ...(hasRole("instructor", "admin") ? (teaching?.results ?? []).map((c) => ({ slug: c.slug, title: c.title })) : []),
  ];
  const slug = params.get("course") ?? courses[0]?.slug;
  const current = courses.find((c) => c.slug === slug);

  if (loadingLearning || (hasRole("instructor", "admin") && loadingTeaching)) return <PageSpinner />;

  return (
    <>
      <PageHeader
        title="Tutor"
        description="Ask questions about a course. Answers come from its lessons, with the source lesson linked."
        actions={
          courses.length > 1 && (
            <select
              aria-label="Course"
              value={slug}
              onChange={(e) => setParams({ course: e.target.value }, { replace: true })}
              className="h-10 max-w-72 rounded-sm border border-rule-strong bg-paper px-3"
            >
              {courses.map((c) => (
                <option key={c.slug} value={c.slug}>
                  {c.title}
                </option>
              ))}
            </select>
          )
        }
      />
      {current ? (
        <TutorChat key={current.slug} courseSlug={current.slug} courseTitle={current.title} />
      ) : (
        <EmptyState title="Enroll in a course to use the tutor" action={<ButtonLink to="/courses?scope=catalog">Browse courses</ButtonLink>}>
          The tutor answers from a course's own lessons, so it needs a course to work with.
        </EmptyState>
      )}
    </>
  );
}

// --- Notifications ---------------------------------------------------------------------

export function NotificationsPage() {
  const [unreadOnly, setUnreadOnly] = useState(false);
  const { data, isLoading, error } = useNotifications(unreadOnly);
  const markRead = useMarkRead();
  const navigate = useNavigate();

  return (
    <>
      <PageHeader
        title="Notifications"
        actions={
          <Button variant="secondary" loading={markRead.isPending && markRead.variables === "all"} onClick={() => markRead.mutate("all")}>
            Mark all as read
          </Button>
        }
      />
      <div className="mb-6">
        <Tabs
          label="Filter notifications"
          value={unreadOnly ? "unread" : "all"}
          onChange={(v) => setUnreadOnly(v === "unread")}
          tabs={[
            { value: "all", label: "All" },
            { value: "unread", label: "Unread" },
          ]}
        />
      </div>
      {isLoading && <PageSpinner />}
      {error && <ErrorState error={error} />}
      {data && data.results.length === 0 && (
        <EmptyState title={unreadOnly ? "No unread notifications" : "No notifications yet"}>
          Announcements, replies, grades, certificates, deadlines and finished AI runs show up here.
        </EmptyState>
      )}
      {data && data.results.length > 0 && (
        <ul className="sheet ruled">
          {data.results.map((n) => (
            <li key={n.id}>
              <button
                type="button"
                className="flex w-full gap-4 px-5 py-4 text-left hover:bg-desk/60"
                onClick={() => {
                  if (!n.is_read) markRead.mutate(n.id);
                  if (n.url) navigate(n.url);
                }}
              >
                <span
                  className={clsx("mt-2 size-2.5 shrink-0 rounded-full", n.is_read ? "bg-transparent" : "bg-highlighter-deep")}
                  aria-label={n.is_read ? undefined : "Unread"}
                />
                <span className="min-w-0 flex-1">
                  <span className={clsx("block text-ink", !n.is_read && "font-bold")}>{n.title}</span>
                  {n.body && <span className="block truncate text-sm text-muted">{n.body}</span>}
                </span>
                <span className="shrink-0 text-sm text-muted">{timeAgo(n.created_at)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

// --- Admin: people -----------------------------------------------------------------------

const ROLE_OPTIONS: { value: Role; label: string }[] = [
  { value: "student", label: "Student" },
  { value: "instructor", label: "Instructor" },
  { value: "admin", label: "Administrator" },
];

function UserRow({ person, isSelf }: { person: User; isSelf: boolean }) {
  const update = useUpdateUser();
  const change = (vars: { role?: Role; is_active?: boolean }, message: string) =>
    update.mutate(
      { id: person.id, ...vars },
      { onSuccess: () => toast.success(message), onError: (e) => toast.error(errorMessage(e)) },
    );
  return (
    <tr className={clsx(!person.is_active && "opacity-60")}>
      <td className="px-5 py-3">
        <span className="flex items-center gap-3">
          <Avatar name={person.full_name || person.email} />
          <span className="min-w-0">
            <span className="block font-bold text-ink">
              {person.full_name || "No name"}
              {isSelf && <span className="ml-2 text-sm font-normal text-muted">(you)</span>}
            </span>
            <span className="text-sm text-muted">{person.email}</span>
          </span>
        </span>
      </td>
      <td className="px-3 py-3">
        <select
          aria-label={`Role for ${person.email}`}
          value={person.role}
          disabled={isSelf || update.isPending}
          onChange={(e) => change({ role: e.target.value as Role }, `${person.full_name || person.email} is now ${e.target.value}`)}
          className="h-9 rounded-sm border border-rule-strong bg-paper px-2 text-sm"
        >
          {ROLE_OPTIONS.map((r) => (
            <option key={r.value} value={r.value}>
              {r.label}
            </option>
          ))}
        </select>
      </td>
      <td className="px-3 py-3 text-sm text-muted tabular-nums">
        {person.role === "student" ? `${person.enrollment_count ?? 0} enrolled` : `${person.teaching_count ?? 0} teaching`}
      </td>
      <td className="px-3 py-3 text-sm text-muted">{formatDate(person.date_joined)}</td>
      <td className="px-5 py-3 text-right">
        {person.is_active ? (
          <Button
            variant="ghost"
            size="sm"
            disabled={isSelf}
            onClick={() => change({ is_active: false }, "Account deactivated")}
          >
            Deactivate
          </Button>
        ) : (
          <Button variant="secondary" size="sm" onClick={() => change({ is_active: true }, "Account reactivated")}>
            Reactivate
          </Button>
        )}
      </td>
    </tr>
  );
}

export function UsersPage() {
  const me = useUser();
  const [search, setSearch] = useState("");
  const [role, setRole] = useState("");
  const [page, setPage] = useState(1);
  const { data, isLoading, error } = useUsers({ search, role, page });
  const pages = data ? Math.max(1, Math.ceil(data.count / 20)) : 1;

  return (
    <>
      <PageHeader title="People" description="Change roles and deactivate accounts. Deactivated people can't sign in." />
      <div className="mb-5 flex flex-wrap gap-3">
        <label className="relative min-w-60 flex-1">
          <span className="sr-only">Search people</span>
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted" aria-hidden />
          <input
            type="search"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Search by name or email"
            className="h-10 w-full rounded-sm border border-rule-strong bg-paper pr-3 pl-9 focus:border-ink focus:outline-none"
          />
        </label>
        <select
          aria-label="Role"
          value={role}
          onChange={(e) => {
            setRole(e.target.value);
            setPage(1);
          }}
          className="h-10 rounded-sm border border-rule-strong bg-paper px-3"
        >
          <option value="">Every role</option>
          {ROLE_OPTIONS.map((r) => (
            <option key={r.value} value={r.value}>
              {r.label}
            </option>
          ))}
        </select>
      </div>
      {isLoading && <PageSpinner />}
      {error && <ErrorState error={error} />}
      {data && (
        <div className="sheet overflow-x-auto">
          <table className="w-full min-w-[44rem] text-left">
            <thead className="border-b border-rule text-sm text-muted">
              <tr>
                <th className="px-5 py-2.5 font-normal">Person</th>
                <th className="px-3 py-2.5 font-normal">Role</th>
                <th className="px-3 py-2.5 font-normal">Courses</th>
                <th className="px-3 py-2.5 font-normal">Joined</th>
                <th className="px-5 py-2.5" />
              </tr>
            </thead>
            <tbody className="divide-y divide-rule">
              {data.results.map((person) => (
                <UserRow key={person.id} person={person} isSelf={person.id === me.id} />
              ))}
            </tbody>
          </table>
          {data.results.length === 0 && <p className="px-5 py-6 text-muted">No one matches that search.</p>}
        </div>
      )}
      {pages > 1 && (
        <nav aria-label="Pagination" className="mt-5 flex items-center justify-between">
          <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <span className="text-sm text-muted">
            Page {page} of {pages}
          </span>
          <Button variant="secondary" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>
            Next
          </Button>
        </nav>
      )}
    </>
  );
}

// --- Profile ------------------------------------------------------------------------------

export function ProfilePage() {
  const user = useUser();
  const { refreshUser } = useAuth();
  const [profile, setProfile] = useState({
    first_name: user.first_name,
    last_name: user.last_name,
    headline: user.headline,
    bio: user.bio,
  });
  const [saving, setSaving] = useState(false);
  const [passwords, setPasswords] = useState({ current_password: "", new_password: "" });
  const [pwErrors, setPwErrors] = useState<Record<string, string>>({});
  const [changing, setChanging] = useState(false);

  async function saveProfile(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      await api.patch("/auth/me/", profile);
      await refreshUser();
      toast.success("Profile saved");
    } catch (err) {
      toast.error(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  async function changePassword(e: FormEvent) {
    e.preventDefault();
    setChanging(true);
    setPwErrors({});
    try {
      await api.post("/auth/change-password/", passwords);
      setPasswords({ current_password: "", new_password: "" });
      toast.success("Password changed");
    } catch (err) {
      setPwErrors(fieldErrors(err));
    } finally {
      setChanging(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Your profile"
        description={
          <span className="flex items-center gap-2">
            {user.email} <Badge tone="ink">{ROLE_OPTIONS.find((r) => r.value === user.role)?.label}</Badge>
          </span>
        }
      />
      <div className="grid max-w-4xl gap-12">
        <Section title="About you">
          <form onSubmit={saveProfile} className="sheet flex flex-col gap-4 p-6">
            <div className="grid gap-4 sm:grid-cols-2">
              <TextField label="First name" value={profile.first_name} onChange={(e) => setProfile({ ...profile, first_name: e.target.value })} />
              <TextField label="Last name" value={profile.last_name} onChange={(e) => setProfile({ ...profile, last_name: e.target.value })} />
            </div>
            <TextField
              label="Headline"
              value={profile.headline}
              maxLength={120}
              onChange={(e) => setProfile({ ...profile, headline: e.target.value })}
              hint="Shown next to your name on courses you teach."
            />
            <TextArea label="Bio" value={profile.bio} rows={4} onChange={(e) => setProfile({ ...profile, bio: e.target.value })} />
            <Button type="submit" loading={saving} className="self-start">
              Save profile
            </Button>
          </form>
        </Section>
        <Section title="Password">
          <form onSubmit={changePassword} className="sheet flex flex-col gap-4 p-6">
            <div className="grid gap-4 sm:grid-cols-2">
              <TextField
                label="Current password"
                type="password"
                autoComplete="current-password"
                value={passwords.current_password}
                error={pwErrors.current_password}
                onChange={(e) => setPasswords({ ...passwords, current_password: e.target.value })}
              />
              <TextField
                label="New password"
                type="password"
                autoComplete="new-password"
                value={passwords.new_password}
                error={pwErrors.new_password}
                onChange={(e) => setPasswords({ ...passwords, new_password: e.target.value })}
              />
            </div>
            <Button type="submit" variant="secondary" loading={changing} className="self-start" disabled={!passwords.current_password || !passwords.new_password}>
              Change password
            </Button>
          </form>
        </Section>
      </div>
    </>
  );
}
