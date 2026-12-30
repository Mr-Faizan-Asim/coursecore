import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "../lib/api";
import type { Discussion, DiscussionDetail, DiscussionReply, Paginated } from "../lib/types";

export interface DiscussionFilters {
  course: string;
  lesson?: number;
  answered?: boolean;
  search?: string;
  page?: number;
}

export function useDiscussions(filters: DiscussionFilters, enabled = true) {
  return useQuery({
    queryKey: ["discussions", "list", filters],
    queryFn: async () => {
      const params = Object.fromEntries(Object.entries(filters).filter(([, v]) => v !== "" && v != null));
      return (await api.get<Paginated<Discussion>>("/discussions/", { params })).data;
    },
    placeholderData: keepPreviousData,
    enabled,
  });
}

export function useDiscussion(id: number) {
  return useQuery({
    queryKey: ["discussions", "detail", id],
    queryFn: async () => (await api.get<DiscussionDetail>(`/discussions/${id}/`)).data,
    enabled: Boolean(id),
  });
}

function useDiscussionMutation<Vars, Result>(mutationFn: (vars: Vars) => Promise<Result>) {
  const qc = useQueryClient();
  return useMutation({ mutationFn, onSuccess: () => qc.invalidateQueries({ queryKey: ["discussions"] }) });
}

export function useStartDiscussion() {
  return useDiscussionMutation(
    async (vars: { course: string; lesson?: number | null; title: string; body: string }) =>
      (await api.post<Discussion>("/discussions/", vars)).data,
  );
}

export function useModerateDiscussion(id: number) {
  return useDiscussionMutation(
    async (vars: { pinned?: boolean; locked?: boolean }) => (await api.patch<Discussion>(`/discussions/${id}/`, vars)).data,
  );
}

export function useDeleteDiscussion() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: number) => api.delete(`/discussions/${id}/`),
    // Refresh lists only: refetching the deleted discussion would flash an error.
    onSuccess: () => qc.invalidateQueries({ queryKey: ["discussions", "list"] }),
  });
}

export function useAddReply(discussionId: number) {
  return useDiscussionMutation(
    async (body: string) => (await api.post<DiscussionReply>(`/discussions/${discussionId}/replies/`, { body })).data,
  );
}

export function useDeleteReply() {
  return useDiscussionMutation(async (id: number) => api.delete(`/discussion-replies/${id}/`));
}

export function useSetAnswer() {
  return useDiscussionMutation(
    async (vars: { id: number; accepted: boolean }) =>
      (await api.post<DiscussionReply>(`/discussion-replies/${vars.id}/${vars.accepted ? "accept" : "unaccept"}/`)).data,
  );
}
