import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DiscussionComposer, DiscussionList } from "../components/discussions/Discussions";
import { api } from "../lib/api";
import type { Discussion } from "../lib/types";

const discussion: Discussion = {
  id: 7,
  course: "containers-101",
  lesson: 3,
  lesson_title: "Health probes",
  author: null,
  title: "Probe timing?",
  body: "How long should it wait?",
  pinned: true,
  locked: false,
  reply_count: 1,
  is_answered: true,
  last_activity_at: "2026-12-30T01:00:00Z",
  created_at: "2026-12-30T01:00:00Z",
};

function renderUi(ui: React.ReactNode) {
  return render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => vi.restoreAllMocks());

describe("DiscussionList", () => {
  it("links to the discussion and copes with a deleted author", () => {
    renderUi(<DiscussionList discussions={[discussion]} />);
    expect(screen.getByRole("link")).toHaveAttribute("href", "/courses/containers-101/discussions/7");
    expect(screen.getByText(/Former member/)).toBeInTheDocument();
    expect(screen.getByText("1 reply")).toBeInTheDocument();
    expect(screen.getByText("Answered")).toBeInTheDocument();
  });
});

describe("DiscussionComposer", () => {
  it("posts the question against its lesson and clears the form", async () => {
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: discussion });
    const onPosted = vi.fn();
    const user = userEvent.setup();
    renderUi(<DiscussionComposer course="containers-101" lesson={3} onPosted={onPosted} />);

    expect(screen.getByRole("button", { name: "Post" })).toBeDisabled();
    await user.type(screen.getByLabelText("Title"), "Probe timing?");
    await user.type(screen.getByLabelText("Details"), "How long?");
    await user.click(screen.getByRole("button", { name: "Post" }));

    expect(post).toHaveBeenCalledWith("/discussions/", {
      course: "containers-101",
      lesson: 3,
      title: "Probe timing?",
      body: "How long?",
    });
    expect(onPosted).toHaveBeenCalledWith(discussion);
    expect(screen.getByLabelText("Title")).toHaveValue("");
  });
});
