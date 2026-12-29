export function Spinner({ label = "Loading" }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-3 text-muted">
      <span className="size-5 animate-spin rounded-full border-2 border-ink border-r-transparent" aria-hidden />
      <span>{label}…</span>
    </div>
  );
}

export function PageSpinner() {
  return (
    <div className="py-20">
      <Spinner />
    </div>
  );
}
