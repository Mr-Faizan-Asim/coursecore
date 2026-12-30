import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "../lib/api";
import type {
  Announcement,
  Category,
  CourseAnalytics,
  CourseDetail,
  CourseListItem,
  CourseOutline,
  Enrollment,
  Lesson,
  Module,
  Paginated,
} from "../lib/types";

export interface CourseFilters {
  scope?: "catalog" | "teaching" | "enrolled" | "";
  search?: string;
  category?: string;
  level?: string;
  page?: number;
}

export const courseKeys = {
  all: ["courses"] as const,
  list: (filters: CourseFilters) => ["courses", "list", filters] as const,
  detail: (slug: string) => ["courses", "detail", slug] as const,
  lesson: (id: number) => ["lessons", id] as const,
  analytics: (slug: string) => ["courses", "analytics", slug] as const,
  students: (slug: string) => ["courses", "students", slug] as const,
};

export function useCourses(filters: CourseFilters) {
  return useQuery({
    queryKey: courseKeys.list(filters),
    queryFn: async () => {
      const params = Object.fromEntries(Object.entries(filters).filter(([, v]) => v !== "" && v != null));
      const { data } = await api.get<Paginated<CourseListItem>>("/courses/", { params });
      return data;
    },
    placeholderData: keepPreviousData,
  });
}

export function useMyLearning() {
  return useQuery({
    queryKey: ["my-learning"],
    queryFn: async () => (await api.get<CourseListItem[]>("/my-learning/")).data,
  });
}

export function useCategories() {
  return useQuery({
    queryKey: ["categories"],
    queryFn: async () => (await api.get<Category[]>("/categories/")).data,
    staleTime: 5 * 60_000,
  });
}

export function useCourse(slug: string | undefined) {
  return useQuery({
    queryKey: courseKeys.detail(slug ?? ""),
    queryFn: async () => (await api.get<CourseDetail>(`/courses/${slug}/`)).data,
    enabled: Boolean(slug),
  });
}

export function useLesson(id: number | undefined) {
  return useQuery({
    queryKey: courseKeys.lesson(id ?? 0),
    queryFn: async () => (await api.get<Lesson>(`/lessons/${id}/`)).data,
    enabled: Boolean(id),
  });
}

export function useCourseAnalytics(slug: string, enabled = true) {
  return useQuery({
    queryKey: courseKeys.analytics(slug),
    queryFn: async () => (await api.get<CourseAnalytics>(`/analytics/courses/${slug}/`)).data,
    enabled,
  });
}

export function useCourseStudents(slug: string, enabled = true) {
  return useQuery({
    queryKey: courseKeys.students(slug),
    queryFn: async () =>
      (await api.get<Paginated<Enrollment>>(`/courses/${slug}/students/`, { params: { page_size: 100 } })).data,
    enabled,
  });
}

export function useAnnouncements(slug: string) {
  return useQuery({
    queryKey: ["announcements", slug],
    queryFn: async () =>
      (await api.get<Paginated<Announcement>>("/announcements/", { params: { course: slug } })).data,
  });
}

function useInvalidateCourse(slug?: string) {
  const qc = useQueryClient();
  return () => {
    qc.invalidateQueries({ queryKey: courseKeys.all });
    qc.invalidateQueries({ queryKey: ["my-learning"] });
    qc.invalidateQueries({ queryKey: ["overview"] });
    qc.invalidateQueries({ queryKey: ["certificates"] });
    if (slug) qc.invalidateQueries({ queryKey: courseKeys.detail(slug) });
  };
}

export function useEnroll(slug: string) {
  const invalidate = useInvalidateCourse(slug);
  return useMutation({
    mutationFn: async (action: "enroll" | "unenroll") =>
      (await api.post<Enrollment>(`/courses/${slug}/${action}/`)).data,
    onSuccess: invalidate,
  });
}

export function useCourseStatus(slug: string) {
  const invalidate = useInvalidateCourse(slug);
  return useMutation({
    mutationFn: async (action: "publish" | "archive") =>
      (await api.post<CourseListItem>(`/courses/${slug}/${action}/`)).data,
    onSuccess: invalidate,
  });
}

export interface CoursePayload {
  title: string;
  summary: string;
  description: string;
  category: string | null;
  level: string;
  capacity: number | null;
  start_date: string | null;
  end_date: string | null;
  cover_color: string;
  tags: string[];
}

export function useSaveCourse(slug?: string) {
  const invalidate = useInvalidateCourse(slug);
  return useMutation({
    mutationFn: async (payload: Partial<CoursePayload>) =>
      slug
        ? (await api.patch<CourseListItem>(`/courses/${slug}/`, payload)).data
        : (await api.post<CourseListItem>("/courses/", payload)).data,
    onSuccess: invalidate,
  });
}

export function useDeleteCourse() {
  const invalidate = useInvalidateCourse();
  return useMutation({
    mutationFn: async (slug: string) => api.delete(`/courses/${slug}/`),
    onSuccess: invalidate,
  });
}

export function useApplyOutline(slug: string) {
  const invalidate = useInvalidateCourse(slug);
  return useMutation({
    mutationFn: async (vars: { outline: CourseOutline; replace?: boolean }) =>
      (await api.post<Module[]>(`/courses/${slug}/apply-outline/`, vars)).data,
    onSuccess: invalidate,
  });
}

export function useSaveModule(slug: string) {
  const invalidate = useInvalidateCourse(slug);
  return useMutation({
    mutationFn: async (vars: { id?: number; title: string; summary?: string }) =>
      vars.id
        ? (await api.patch<Module>(`/modules/${vars.id}/`, vars)).data
        : (await api.post<Module>("/modules/", { ...vars, course: slug })).data,
    onSuccess: invalidate,
  });
}

export function useDeleteModule(slug: string) {
  const invalidate = useInvalidateCourse(slug);
  return useMutation({
    mutationFn: async (id: number) => api.delete(`/modules/${id}/`),
    onSuccess: invalidate,
  });
}

export interface LessonPayload {
  id?: number;
  module: number;
  title: string;
  content: string;
  kind: string;
  duration_minutes: number;
  is_preview: boolean;
  video_url?: string;
}

export function useSaveLesson(slug: string) {
  const invalidate = useInvalidateCourse(slug);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (vars: LessonPayload) =>
      vars.id
        ? (await api.patch<Lesson>(`/lessons/${vars.id}/`, vars)).data
        : (await api.post<Lesson>("/lessons/", vars)).data,
    onSuccess: (lesson) => {
      invalidate();
      qc.invalidateQueries({ queryKey: courseKeys.lesson(lesson.id) });
    },
  });
}

export function useDeleteLesson(slug: string) {
  const invalidate = useInvalidateCourse(slug);
  return useMutation({
    mutationFn: async (id: number) => api.delete(`/lessons/${id}/`),
    onSuccess: invalidate,
  });
}

export function useToggleLesson(slug: string, lessonId: number) {
  const invalidate = useInvalidateCourse(slug);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (complete: boolean) =>
      (
        await api.post<{ completed: boolean; progress: number; status: string }>(
          `/lessons/${lessonId}/${complete ? "complete" : "uncomplete"}/`,
        )
      ).data,
    onSuccess: (result) => {
      qc.setQueryData<Lesson>(courseKeys.lesson(lessonId), (old) => (old ? { ...old, completed: result.completed } : old));
      invalidate();
    },
  });
}

export function usePostAnnouncement(slug: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (vars: { title: string; body: string; pinned: boolean }) =>
      (await api.post<Announcement>("/announcements/", { ...vars, course: slug })).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["announcements", slug] }),
  });
}
