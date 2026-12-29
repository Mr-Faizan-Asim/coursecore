import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { AuthProvider } from "../auth/AuthContext";
import { RunTrace } from "../components/ai/RunTrace";
import { ProgressStroke } from "../components/ui/Feedback";
import { api } from "../lib/api";
import { LoginPage } from "../pages/AuthPages";

function renderWithProviders(ui: React.ReactNode) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>{ui}</AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("ProgressStroke", () => {
  it("clamps and exposes progress to assistive tech", () => {
    render(<ProgressStroke value={142.4} label="Course progress" />);
    const bar = screen.getByRole("progressbar", { name: "Course progress" });
    expect(bar).toHaveAttribute("aria-valuenow", "100");
    expect(screen.getByText("100%")).toBeInTheDocument();
  });
});

describe("RunTrace", () => {
  it("numbers each agent step in order", () => {
    render(
      <RunTrace
        steps={[
          { node: "draft", label: "Draft outline", detail: "4 modules", ms: 12 },
          { node: "review", label: "Quality review", detail: "Approved", ms: 3 },
        ]}
      />,
    );
    const items = screen.getAllByRole("listitem");
    expect(items[0]).toHaveTextContent("1Draft outline4 modules");
    expect(items[1]).toHaveTextContent("2Quality review");
    expect(screen.getByText("Done")).toBeInTheDocument();
  });
});

describe("LoginPage", () => {
  it("fills a demo account and signs in", async () => {
    const post = vi.spyOn(api, "post").mockResolvedValue({
      data: {
        access: "acc",
        refresh: "ref",
        user: { id: 1, email: "student@coursecore.dev", first_name: "Sam", role: "student" },
      },
    });
    const user = userEvent.setup();
    renderWithProviders(<LoginPage />);

    await user.click(screen.getByRole("button", { name: "Student" }));
    expect(screen.getByLabelText("Email")).toHaveValue("student@coursecore.dev");

    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(post).toHaveBeenCalledWith("/auth/token/", {
      email: "student@coursecore.dev",
      password: "LearnTeach!2026",
    });
    expect(window.localStorage.getItem("coursecore.access")).toBe("acc");
  });

  it("shows the server's error message", async () => {
    vi.spyOn(api, "post").mockRejectedValue(new Error("Email or password is incorrect."));
    const user = userEvent.setup();
    renderWithProviders(<LoginPage />);
    await user.type(screen.getByLabelText("Email"), "x@example.com");
    await user.type(screen.getByLabelText("Password"), "nope");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("incorrect");
  });
});
