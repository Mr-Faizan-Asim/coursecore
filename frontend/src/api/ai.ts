import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "../lib/api";
import type { AIJob, AIJobKind, AIStatus, Paginated, TutorMessage, TutorThread } from "../lib/types";

export function useAIStatus() {
  return useQuery({
    queryKey: ["ai", "status"],
    queryFn: async () => (await api.get<AIStatus>("/ai/status/")).data,
    staleTime: 5 * 60_000,
  });
}

export function useAIJobs(kind?: AIJobKind) {
  return useQuery({
    queryKey: ["ai", "jobs", kind ?? "all"],
    queryFn: async () =>
      (await api.get<Paginated<AIJob>>("/ai/jobs/", { params: { kind, page_size: 15 } })).data,
  });
}

/** Polls a job every second until it finishes. */
export function useAIJob(id: string | null | undefined) {
  const qc = useQueryClient();
  return useQuery({
    queryKey: ["ai", "job", id],
    queryFn: async () => {
      const job = (await api.get<AIJob>(`/ai/jobs/${id}/`)).data;
      if (job.status === "succeeded" || job.status === "failed") {
        void qc.invalidateQueries({ queryKey: ["ai", "jobs"] });
      }
      return job;
    },
    enabled: Boolean(id),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "succeeded" || status === "failed" ? false : 1000;
    },
  });
}

export function useCreateAIJob() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (vars: { kind: AIJobKind; input: Record<string, unknown> }) =>
      (await api.post<AIJob>("/ai/jobs/", vars)).data,
    onSuccess: (job) => {
      qc.setQueryData(["ai", "job", job.id], job);
      qc.invalidateQueries({ queryKey: ["ai", "jobs"] });
    },
  });
}

export function useTutorThreads(courseSlug?: string) {
  return useQuery({
    queryKey: ["tutor", "threads", courseSlug ?? "all"],
    queryFn: async () =>
      (
        await api.get<Paginated<TutorThread>>("/ai/tutor/threads/", {
          params: { course: courseSlug, page_size: 50 },
        })
      ).data,
  });
}

export function useTutorThread(id: number | null) {
  return useQuery({
    queryKey: ["tutor", "thread", id],
    queryFn: async () => (await api.get<TutorThread>(`/ai/tutor/threads/${id}/`)).data,
    enabled: Boolean(id),
  });
}

export function useCreateThread() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (course: string) => (await api.post<TutorThread>("/ai/tutor/threads/", { course })).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["tutor", "threads"] }),
  });
}

export function useDeleteThread() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: number) => api.delete(`/ai/tutor/threads/${id}/`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["tutor", "threads"] }),
  });
}

export function useAskTutor() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ threadId, content }: { threadId: number; content: string }) =>
      (await api.post<TutorMessage>(`/ai/tutor/threads/${threadId}/messages/`, { content })).data,
    onMutate: async ({ threadId, content }) => {
      // Optimistically show the learner's message while the tutor thinks.
      const key = ["tutor", "thread", threadId];
      await qc.cancelQueries({ queryKey: key });
      qc.setQueryData<TutorThread>(key, (old) =>
        old
          ? {
              ...old,
              messages: [
                ...(old.messages ?? []),
                {
                  id: -Date.now(),
                  role: "user",
                  content,
                  citations: [],
                  trace: [],
                  intent: "",
                  created_at: new Date().toISOString(),
                },
              ],
            }
          : old,
      );
    },
    onSettled: (_data, _error, { threadId }) => {
      qc.invalidateQueries({ queryKey: ["tutor", "thread", threadId] });
      qc.invalidateQueries({ queryKey: ["tutor", "threads"] });
    },
  });
}
