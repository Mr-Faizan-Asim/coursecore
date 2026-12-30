import clsx from "clsx";
import {
  Award,
  Bell,
  BookOpen,
  ClipboardCheck,
  LayoutDashboard,
  LogOut,
  Menu,
  MessagesSquare,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import { useState, type ComponentType } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";

import { useUnreadCount } from "../../api/misc";
import { useAuth, useUser } from "../../auth/AuthContext";
import type { Role } from "../../lib/types";
import { Avatar } from "../ui/Layout";

interface NavItem {
  to: string;
  label: string;
  icon: ComponentType<{ className?: string }>;
  roles?: Role[];
  end?: boolean;
}

const NAV: NavItem[] = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/courses", label: "Courses", icon: BookOpen },
  { to: "/tutor", label: "Tutor", icon: MessagesSquare },
  { to: "/certificates", label: "Certificates", icon: Award, roles: ["student"] },
  { to: "/grading", label: "Grading", icon: ClipboardCheck, roles: ["instructor", "admin"] },
  { to: "/ai-studio", label: "AI Studio", icon: Sparkles, roles: ["instructor", "admin"] },
  { to: "/users", label: "People", icon: Users, roles: ["admin"] },
];

const ROLE_LABEL: Record<Role, string> = { admin: "Administrator", instructor: "Instructor", student: "Student" };

export function Brand() {
  return (
    <Link to="/" className="flex items-center gap-2.5 text-ink">
      <svg viewBox="0 0 32 32" className="size-8" aria-hidden>
        <rect width="32" height="32" rx="4" fill="currentColor" />
        <rect x="7" y="18" width="18" height="6" fill="#ffe45c" transform="rotate(-4 16 21)" />
        <path d="M9 9h14M9 13h10" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" />
      </svg>
      <span className="font-serif text-xl font-semibold tracking-tight">CourseCore</span>
    </Link>
  );
}

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const user = useUser();
  const { logout } = useAuth();
  const items = NAV.filter((item) => !item.roles || item.roles.includes(user.role));

  return (
    <div className="flex h-full flex-col gap-8 px-5 py-6">
      <Brand />
      <nav aria-label="Main" className="flex flex-col gap-1">
        {items.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={onNavigate}
            className={({ isActive }) =>
              clsx(
                "flex items-center gap-3 rounded-sm px-2 py-2 text-[0.95rem] font-bold",
                isActive ? "text-ink" : "text-muted hover:bg-desk hover:text-ink",
              )
            }
          >
            {({ isActive }) => (
              <>
                <Icon className="size-[18px] shrink-0" />
                <span className={clsx(isActive && "marker")}>{label}</span>
              </>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="mt-auto flex flex-col gap-3 border-t border-rule pt-4">
        <Link to="/profile" onClick={onNavigate} className="flex items-center gap-3 rounded-sm hover:bg-desk">
          <Avatar name={user.full_name || user.email} size={36} />
          <span className="min-w-0">
            <span className="block truncate font-bold text-ink">{user.full_name || user.email}</span>
            <span className="block text-sm text-muted">{ROLE_LABEL[user.role]}</span>
          </span>
        </Link>
        <button
          type="button"
          onClick={() => void logout()}
          className="flex items-center gap-2 self-start rounded-sm px-1 text-sm text-muted hover:text-redpen"
        >
          <LogOut className="size-4" /> Sign out
        </button>
      </div>
    </div>
  );
}

function NotificationBell() {
  const { data: count = 0 } = useUnreadCount();
  return (
    <Link
      to="/notifications"
      className="relative inline-flex size-10 items-center justify-center rounded-sm text-ink hover:bg-paper"
      aria-label={count ? `Notifications, ${count} unread` : "Notifications"}
    >
      <Bell className="size-5" />
      {count > 0 && (
        <span className="absolute top-1 right-0.5 min-w-5 rounded-sm bg-highlighter px-1 text-center text-xs font-bold text-ink">
          {count > 99 ? "99+" : count}
        </span>
      )}
    </Link>
  );
}

export function AppShell() {
  const [drawerOpen, setDrawerOpen] = useState(false);

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[15.5rem_1fr]">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:bg-paper focus:px-3 focus:py-2"
      >
        Skip to content
      </a>

      {/* Desktop sidebar — the red rule is the notebook margin. */}
      <aside className="hidden border-r-2 border-margin bg-paper lg:block">
        <div className="sticky top-0 h-dvh">
          <Sidebar />
        </div>
      </aside>

      {/* Mobile drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button
            type="button"
            className="absolute inset-0 bg-ink/40"
            aria-label="Close menu"
            onClick={() => setDrawerOpen(false)}
          />
          <aside className="relative h-full w-72 border-r-2 border-margin bg-paper">
            <button
              type="button"
              onClick={() => setDrawerOpen(false)}
              className="absolute top-6 right-4 text-muted"
              aria-label="Close menu"
            >
              <X className="size-5" />
            </button>
            <Sidebar onNavigate={() => setDrawerOpen(false)} />
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-col">
        <div className="flex items-center justify-between gap-3 px-4 pt-3 sm:px-8 lg:justify-end">
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            className="inline-flex size-10 items-center justify-center rounded-sm text-ink hover:bg-paper lg:hidden"
            aria-label="Open menu"
          >
            <Menu className="size-5" />
          </button>
          <span className="lg:hidden">
            <Brand />
          </span>
          <NotificationBell />
        </div>
        <main id="main" className="mx-auto w-full max-w-6xl flex-1 px-4 pt-2 pb-16 sm:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
