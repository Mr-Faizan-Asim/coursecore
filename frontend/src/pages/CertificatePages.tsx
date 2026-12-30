import axios from "axios";
import { BadgeCheck, Copy, Printer } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";

import { useMyCertificates, useVerifyCertificate } from "../api/certificates";
import { Brand } from "../components/layout/AppShell";
import { Button, ButtonLink } from "../components/ui/Button";
import { Badge, EmptyState, ErrorState } from "../components/ui/Feedback";
import { PageHeader } from "../components/ui/Layout";
import { PageSpinner } from "../components/ui/Spinner";
import { formatDate, formatMinutes, pluralize } from "../lib/format";
import type { PublicCertificate } from "../lib/types";

export function CertificatesPage() {
  const { data, isLoading, error, refetch } = useMyCertificates();

  return (
    <>
      <PageHeader title="Certificates" description="You earn one each time you finish every lesson in a course." />
      {isLoading && <PageSpinner />}
      {error && <ErrorState error={error} onRetry={() => void refetch()} />}
      {data?.length === 0 && (
        <EmptyState title="No certificates yet" action={<ButtonLink to="/courses?scope=enrolled">Go to your courses</ButtonLink>}>
          Finish every lesson in a course and its certificate appears here.
        </EmptyState>
      )}
      {data && data.length > 0 && (
        <ul className="sheet ruled">
          {data.map((c) => (
            <li key={c.code} className="flex flex-wrap items-center justify-between gap-4 px-5 py-4">
              <div className="min-w-0">
                <Link to={`/certificates/${c.code}`} className="font-serif text-lg font-semibold text-ink hover:underline hover:underline-offset-4">
                  {c.course_title}
                </Link>
                <p className="text-sm text-muted">
                  Issued {formatDate(c.issued_at)}, {c.code}
                </p>
                {!c.is_valid && c.revoked_reason && <p className="mt-1 text-sm text-redpen">Reason: {c.revoked_reason}</p>}
              </div>
              <Badge tone={c.is_valid ? "good" : "bad"}>{c.is_valid ? "Valid" : "Revoked"}</Badge>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function CertificateSheet({ certificate: c }: { certificate: PublicCertificate }) {
  return (
    <article className="certificate sheet relative flex flex-col gap-8 px-8 py-12 sm:px-16 sm:py-16">
      <span className="absolute inset-y-0 left-5 w-0.5 bg-margin sm:left-9" aria-hidden />
      <p className="text-muted">Certificate of completion</p>
      <div>
        <h1 className="text-[2.2rem] leading-tight font-semibold break-words sm:text-[3rem]">{c.learner_name}</h1>
        <p className="mt-4 text-lg text-muted">completed every lesson of</p>
        <p className="mt-1 font-serif text-[1.6rem] leading-snug font-semibold text-ink">
          <span className="marker">{c.course_title}</span>
        </p>
        <p className="mt-3 text-muted">
          {pluralize(c.lesson_count, "lesson")}, {formatMinutes(c.total_minutes)} of material
        </p>
      </div>
      <dl className="grid gap-6 border-t border-rule pt-6 sm:grid-cols-3">
        {c.instructor_name && (
          <div>
            <dt className="text-sm text-muted">Instructor</dt>
            <dd className="font-bold text-ink">{c.instructor_name}</dd>
          </div>
        )}
        <div>
          <dt className="text-sm text-muted">Completed</dt>
          <dd className="font-bold text-ink">{formatDate(c.issued_at)}</dd>
        </div>
        <div>
          <dt className="text-sm text-muted">Certificate code</dt>
          <dd className="font-bold whitespace-nowrap text-ink tabular-nums">{c.code}</dd>
        </div>
      </dl>
    </article>
  );
}

/** Public page: works signed out, so a certificate link can be shared with anyone. */
export function CertificatePage() {
  const { code = "" } = useParams();
  const { data, isLoading, error, refetch } = useVerifyCertificate(code);
  const missing = axios.isAxiosError(error) && error.response?.status === 404;

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(window.location.href);
      toast.success("Link copied");
    } catch {
      toast.error("Couldn't copy the link. Copy it from the address bar.");
    }
  }

  return (
    <div className="mx-auto flex min-h-dvh max-w-4xl flex-col gap-8 px-4 py-8 sm:px-8">
      <div className="flex items-center justify-between gap-4">
        <Brand />
        {data?.is_valid && (
          <div className="flex flex-wrap justify-end gap-2 print:hidden">
            <Button variant="secondary" size="sm" onClick={() => void copyLink()} icon={<Copy className="size-4" />}>
              Copy link
            </Button>
            <Button size="sm" onClick={() => window.print()} icon={<Printer className="size-4" />}>
              Print or save PDF
            </Button>
          </div>
        )}
      </div>
      <main className="flex flex-col gap-5">
        {isLoading && <PageSpinner />}
        {missing && (
          <EmptyState title="No certificate has this code">
            Check the code <strong className="break-all">{code}</strong> against the original and try again.
          </EmptyState>
        )}
        {error && !missing && <ErrorState error={error} onRetry={() => void refetch()} />}
        {data?.is_valid && (
          <>
            <p className="flex items-center gap-2 font-bold text-tick print:hidden">
              <BadgeCheck className="size-5 shrink-0" aria-hidden /> This certificate is genuine and valid.
            </p>
            <CertificateSheet certificate={data} />
            {/* A printed copy can outlive a revocation, so it points at the live check instead. */}
            <p className="hidden text-sm text-muted print:block">Check that this certificate is still valid: {window.location.href}</p>
          </>
        )}
        {data && !data.is_valid && (
          <div role="alert" className="border-l-4 border-redpen bg-paper px-5 py-4">
            <h1 className="text-xl font-semibold">This certificate was revoked</h1>
            <p className="mt-1 text-muted">
              {data.code} for {data.course_title} was withdrawn on {formatDate(data.revoked_at)} and is no longer valid.
            </p>
          </div>
        )}
      </main>
    </div>
  );
}
