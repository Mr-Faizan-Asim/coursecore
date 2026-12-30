import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { AxiosError, type AxiosResponse } from "axios";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { api } from "../lib/api";
import { CertificatePage } from "../pages/CertificatePages";

const certificate = {
  code: "CC-7K2M-QX4P-9RTA",
  course_title: "Containers 101",
  learner_name: "Sam Rivera",
  instructor_name: "Maya Chen",
  lesson_count: 3,
  total_minutes: 30,
  issued_at: "2026-12-30T01:00:00Z",
  is_valid: true,
  revoked_at: null,
};

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[`/certificates/${certificate.code}`]}>
        <Routes>
          <Route path="/certificates/:code" element={<CertificatePage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.restoreAllMocks());

describe("CertificatePage", () => {
  it("shows a valid certificate without needing a session", async () => {
    vi.spyOn(api, "get").mockResolvedValue({ data: certificate });
    renderPage();
    expect(await screen.findByRole("heading", { name: "Sam Rivera" })).toBeInTheDocument();
    expect(screen.getByText(/genuine and valid/)).toBeInTheDocument();
  });

  it("never presents a revoked certificate as valid", async () => {
    vi.spyOn(api, "get").mockResolvedValue({
      data: { ...certificate, is_valid: false, revoked_at: "2026-12-30T02:00:00Z" },
    });
    renderPage();
    expect(await screen.findByRole("alert")).toHaveTextContent("revoked");
    expect(screen.queryByText(/genuine and valid/)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /print/i })).not.toBeInTheDocument();
  });

  it("explains when no certificate has the code", async () => {
    vi.spyOn(api, "get").mockRejectedValue(
      new AxiosError("Not found", "ERR", undefined, undefined, { status: 404, data: {} } as AxiosResponse),
    );
    renderPage();
    expect(await screen.findByText("No certificate has this code")).toBeInTheDocument();
  });
});
