import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "../lib/api";
import type { Assignment, Paginated, Quiz, QuizAttemptResult, Submission } from "../lib/types";

export function useAssignments(courseSlug?: string) {
  return useQuery({
    queryKey: ["assignments", courseSlug ?? "all"],
    queryFn: async () =>
      (
        await api.get<Paginated<Assignment>>("/assignments/", {
          params: { course: courseSlug, page_size: 100 },
        })
      ).data,
  });
}

export function useSaveAssignment(courseSlug: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (vars: Partial<Assignment> & { id?: number }) =>
      vars.id
        ? (await api.patch<Assignment>(`/assignments/${vars.id}/`, vars)).data
        : (await api.post<Assignment>("/assignments/", { ...vars, course: courseSlug })).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["assignments"] }),
  });
}

export function useSubmitAssignment(assignmentId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (vars: { content: string; link?: string }) =>
      (await api.post<Submission>(`/assignments/${assignmentId}/submit/`, vars)).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["assignments"] });
      qc.invalidateQueries({ queryKey: ["overview"] });
    },
  });
}

export interface SubmissionFilters {
  status?: string;
  course?: string;
  assignment?: number;
}

export function useSubmissions(filters: SubmissionFilters) {
  return useQuery({
    queryKey: ["submissions", filters],
    queryFn: async () =>
      (
        await api.get<Paginated<Submission>>("/submissions/", {
          params: { ...filters, page_size: 100, ordering: "submitted_at" },
        })
      ).data,
  });
}

export function useGradeSubmission() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (vars: { id: number; score: number; feedback: string }) =>
      (await api.post<Submission>(`/submissions/${vars.id}/grade/`, vars)).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["submissions"] });
      qc.invalidateQueries({ queryKey: ["overview"] });
    },
  });
}

export function useQuizzes(courseSlug: string) {
  return useQuery({
    queryKey: ["quizzes", courseSlug],
    queryFn: async () =>
      (await api.get<Paginated<Quiz>>("/quizzes/", { params: { course: courseSlug, page_size: 100 } })).data,
  });
}

export function useQuiz(id: number | undefined) {
  return useQuery({
    queryKey: ["quiz", id],
    queryFn: async () => (await api.get<Quiz>(`/quizzes/${id}/`)).data,
    enabled: Boolean(id),
  });
}

export function useAttemptQuiz(id: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (answers: number[]) =>
      (await api.post<QuizAttemptResult>(`/quizzes/${id}/attempt/`, { answers })).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["quizzes"] }),
  });
}

export function useUpdateQuiz(id: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (vars: Partial<Pick<Quiz, "status" | "title" | "pass_score">>) =>
      (await api.patch<Quiz>(`/quizzes/${id}/`, vars)).data,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["quizzes"] });
      qc.invalidateQueries({ queryKey: ["quiz", id] });
    },
  });
}
