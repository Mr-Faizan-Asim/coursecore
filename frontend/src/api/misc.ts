import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "../lib/api";
import type { Notification, Overview, Paginated, Role, User } from "../lib/types";

export function useOverview() {
  return useQuery({
    queryKey: ["overview"],
    queryFn: async () => (await api.get<Overview>("/analytics/overview/")).data,
  });
}

export function useUnreadCount() {
  return useQuery({
    queryKey: ["notifications", "unread"],
    queryFn: async () => (await api.get<{ count: number }>("/notifications/unread-count/")).data.count,
    refetchInterval: 30_000,
  });
}

export function useNotifications(unreadOnly = false) {
  return useQuery({
    queryKey: ["notifications", "list", unreadOnly],
    queryFn: async () =>
      (
        await api.get<Paginated<Notification>>("/notifications/", {
          params: { unread: unreadOnly ? "true" : undefined, page_size: 50 },
        })
      ).data,
  });
}

export function useMarkRead() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: number | "all") =>
      id === "all" ? api.post("/notifications/read-all/") : api.post(`/notifications/${id}/read/`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });
}

export function useUsers(params: { search?: string; role?: string; page?: number }) {
  return useQuery({
    queryKey: ["users", params],
    queryFn: async () => {
      const clean = Object.fromEntries(Object.entries(params).filter(([, v]) => v !== "" && v != null));
      return (await api.get<Paginated<User>>("/auth/users/", { params: clean })).data;
    },
  });
}

export function useUpdateUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (vars: { id: number; role?: Role; is_active?: boolean }) =>
      (await api.patch<User>(`/auth/users/${vars.id}/`, vars)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["users"] }),
  });
}
