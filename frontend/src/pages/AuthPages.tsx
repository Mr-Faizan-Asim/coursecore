import { useState, type FormEvent, type ReactNode } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { useAuth } from "../auth/AuthContext";
import { Brand } from "../components/layout/AppShell";
import { Button } from "../components/ui/Button";
import { SelectField, TextField } from "../components/ui/Field";
import { errorMessage, fieldErrors } from "../lib/api";

const DEMO_PASSWORD = "LearnTeach!2026";
const DEMO_ACCOUNTS = [
  { label: "Student", email: "student@coursecore.dev" },
  { label: "Instructor", email: "maya.chen@coursecore.dev" },
  { label: "Admin", email: "admin@coursecore.dev" },
];
const SHOW_DEMO = import.meta.env.VITE_SHOW_DEMO_ACCOUNTS !== "false";

/** The left-hand page: a week of a syllabus, with what's done highlighted. */
function SyllabusPage() {
  const rows = [
    { day: "Mon", title: "The DataFrame", done: true },
    { day: "Tue", title: "Cleaning messy data", done: true },
    { day: "Wed", title: "Grouping and aggregation", done: false },
    { day: "Fri", title: "Assignment: clean a sales dataset", done: false, due: true },
  ];
  return (
    <div className="relative hidden overflow-hidden bg-desk lg:flex lg:flex-col lg:justify-center lg:px-14">
      <div className="relative max-w-md">
        <p className="mb-6 font-serif text-[2.6rem] leading-[1.1] font-semibold text-ink">
          Your courses, kept in one notebook.
        </p>
        <p className="mb-10 max-w-sm text-muted">
          Lessons, coursework, grading and an AI tutor that answers from your own course material.
        </p>
        <div
          className="sheet relative py-5 pr-6 pl-16"
          style={{
            backgroundImage: "repeating-linear-gradient(transparent 0 39px, var(--color-rule) 39px 40px)",
            backgroundPosition: "0 20px",
          }}
        >
          <span className="absolute inset-y-0 left-11 w-0.5 bg-margin" aria-hidden />
          <p className="font-serif text-lg leading-10 font-semibold text-ink">Week 3: Working with pandas</p>
          <ul>
            {rows.map((row) => (
              <li key={row.title} className="flex gap-4 leading-10">
                <span className="w-9 shrink-0 text-muted">{row.day}</span>
                <span className={row.done ? "marker text-ink" : row.due ? "text-redpen" : "text-text"}>
                  {row.title}
                </span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

function AuthLayout({ title, children, footer }: { title: string; children: ReactNode; footer: ReactNode }) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-2">
      <SyllabusPage />
      <div className="flex flex-col justify-center bg-paper px-6 py-12 sm:px-16 lg:border-l-2 lg:border-margin">
        <div className="mx-auto w-full max-w-sm">
          <div className="mb-10">
            <Brand />
          </div>
          <h1 className="mb-6 text-[1.75rem] font-semibold">{title}</h1>
          {children}
          <div className="mt-8 text-sm text-muted">{footer}</div>
        </div>
      </div>
    </div>
  );
}

export function LoginPage() {
  const { login, status } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (status === "authenticated") return <Navigate to="/" replace />;
  const from = (location.state as { from?: string } | null)?.from ?? "/";

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const user = await login(email, password);
      toast.success(`Welcome back, ${user.first_name || user.email}`);
      navigate(from, { replace: true });
    } catch (err) {
      setError(errorMessage(err, "Email or password is incorrect."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthLayout
      title="Sign in"
      footer={
        <>
          New to CourseCore?{" "}
          <Link to="/register" className="font-bold text-ink underline underline-offset-4">
            Create an account
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />
        <TextField
          label="Password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />
        {error && (
          <p role="alert" className="text-sm text-redpen">
            {error}
          </p>
        )}
        <Button type="submit" loading={busy} className="mt-2">
          Sign in
        </Button>
      </form>

      {SHOW_DEMO && (
        <div className="mt-8 border-t border-rule pt-5">
          <p className="mb-3 text-sm text-muted">
            Exploring the demo? Fill in a sample account (password <code className="text-ink">{DEMO_PASSWORD}</code>):
          </p>
          <div className="flex flex-wrap gap-2">
            {DEMO_ACCOUNTS.map((acct) => (
              <Button
                key={acct.email}
                variant="secondary"
                size="sm"
                onClick={() => {
                  setEmail(acct.email);
                  setPassword(DEMO_PASSWORD);
                }}
              >
                {acct.label}
              </Button>
            ))}
          </div>
        </div>
      )}
    </AuthLayout>
  );
}

export function RegisterPage() {
  const { register, status } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    first_name: "",
    last_name: "",
    email: "",
    password: "",
    role: "student" as "student" | "instructor",
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);

  if (status === "authenticated") return <Navigate to="/" replace />;
  const set = (key: keyof typeof form) => (e: { target: { value: string } }) =>
    setForm((f) => ({ ...f, [key]: e.target.value }));

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setErrors({});
    try {
      await register(form);
      toast.success("Account created");
      navigate("/", { replace: true });
    } catch (err) {
      const fields = fieldErrors(err);
      setErrors(Object.keys(fields).length ? fields : { non_field_errors: errorMessage(err) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthLayout
      title="Create your account"
      footer={
        <>
          Already have an account?{" "}
          <Link to="/login" className="font-bold text-ink underline underline-offset-4">
            Sign in
          </Link>
        </>
      }
    >
      <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
        <div className="grid grid-cols-2 gap-3">
          <TextField label="First name" value={form.first_name} onChange={set("first_name")} autoComplete="given-name" />
          <TextField label="Last name" value={form.last_name} onChange={set("last_name")} autoComplete="family-name" />
        </div>
        <TextField
          label="Email"
          type="email"
          value={form.email}
          onChange={set("email")}
          error={errors.email}
          autoComplete="email"
          required
        />
        <TextField
          label="Password"
          type="password"
          value={form.password}
          onChange={set("password")}
          error={errors.password ?? errors.non_field_errors}
          hint="At least 8 characters. Avoid common passwords."
          autoComplete="new-password"
          required
        />
        <SelectField label="I want to" value={form.role} onChange={set("role")} error={errors.role}>
          <option value="student">Take courses</option>
          <option value="instructor">Teach courses</option>
        </SelectField>
        <Button type="submit" loading={busy} className="mt-2">
          Create account
        </Button>
      </form>
    </AuthLayout>
  );
}
