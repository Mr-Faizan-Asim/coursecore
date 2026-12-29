import { Link } from "react-router-dom";

import { PageHeader } from "../components/ui/Layout";

export function NotFoundPage() {
  return (
    <div className="py-16">
      <PageHeader title="This page isn't in the notebook" description="The link may be out of date, or you may not have access to it." />
      <Link to="/" className="font-bold text-ink underline underline-offset-4">
        Go to your dashboard
      </Link>
    </div>
  );
}
