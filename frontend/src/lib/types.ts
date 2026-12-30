// Types mirror the Django REST serializers (see backend/apps/*/serializers.py).

export type Role = "admin" | "instructor" | "student";

export interface User {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  role: Role;
  headline: string;
  bio: string;
  is_active: boolean;
  date_joined: string;
  last_login: string | null;
  enrollment_count?: number;
  teaching_count?: number;
}

export interface UserSummary {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  headline: string;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface Category {
  id: number;
  name: string;
  slug: string;
  description: string;
  course_count: number;
}

export type CourseLevel = "beginner" | "intermediate" | "advanced";
export type CourseStatus = "draft" | "published" | "archived";
export type EnrollmentStatus = "active" | "completed" | "dropped";

export interface CourseListItem {
  id: number;
  slug: string;
  title: string;
  summary: string;
  category: { id: number; name: string; slug: string } | null;
  level: CourseLevel;
  status: CourseStatus;
  owner: UserSummary;
  cover_color: string;
  tags: string[];
  capacity: number | null;
  start_date: string | null;
  end_date: string | null;
  published_at: string | null;
  created_at: string;
  lesson_count: number;
  module_count: number;
  student_count: number;
  total_minutes: number;
  enrollment_status: EnrollmentStatus | null;
  progress: number | null;
  can_manage: boolean;
}

export interface LessonSummary {
  id: number;
  module: number;
  title: string;
  kind: "article" | "video" | "exercise";
  duration_minutes: number;
  order: number;
  is_preview: boolean;
  completed: boolean;
}

export interface Module {
  id: number;
  course: string;
  title: string;
  summary: string;
  order: number;
  lessons: LessonSummary[];
}

export interface CourseDetail extends CourseListItem {
  description: string;
  instructors: UserSummary[];
  modules: Module[];
}

export interface Lesson extends LessonSummary {
  module_title: string;
  course: string;
  course_title: string;
  content: string;
  video_url: string;
  previous_lesson: number | null;
  next_lesson: number | null;
}

export interface Enrollment {
  id: number;
  user: UserSummary;
  course: { id: number; slug: string; title: string; cover_color: string; level: CourseLevel; status: CourseStatus };
  status: EnrollmentStatus;
  progress: number;
  enrolled_at: string;
  completed_at: string | null;
  last_accessed_at: string | null;
}

export interface PublicCertificate {
  code: string;
  course_title: string;
  learner_name: string;
  instructor_name: string;
  lesson_count: number;
  total_minutes: number;
  issued_at: string;
  is_valid: boolean;
  revoked_at: string | null;
}

export interface Certificate extends PublicCertificate {
  course: string | null;
  revoked_reason: string;
}

export interface DiscussionAuthor {
  id: number;
  full_name: string;
  role: Role;
}

export interface Discussion {
  id: number;
  course: string;
  lesson: number | null;
  lesson_title: string | null;
  author: DiscussionAuthor | null;
  title: string;
  body: string;
  pinned: boolean;
  locked: boolean;
  reply_count: number;
  is_answered: boolean;
  last_activity_at: string;
  created_at: string;
}

export interface DiscussionReply {
  id: number;
  discussion: number;
  author: DiscussionAuthor | null;
  body: string;
  is_answer: boolean;
  created_at: string;
  updated_at: string;
}

export interface DiscussionDetail extends Discussion {
  can_moderate: boolean;
  replies: DiscussionReply[];
}

export interface Announcement {
  id: number;
  course: string;
  course_title: string;
  author: UserSummary | null;
  title: string;
  body: string;
  pinned: boolean;
  created_at: string;
}

export interface SubmissionBrief {
  id: number;
  status: "submitted" | "graded";
  submitted_at: string;
  score: string | null;
  feedback: string;
  graded_at: string | null;
}

export interface Assignment {
  id: number;
  course: string;
  course_title: string;
  title: string;
  description: string;
  rubric: string;
  due_at: string | null;
  max_points: number;
  status: "draft" | "published";
  is_overdue: boolean;
  submission_count: number;
  graded_count: number;
  my_submission: SubmissionBrief | null;
}

export interface Submission {
  id: number;
  assignment: number;
  assignment_title: string;
  course: string;
  course_title: string;
  student: UserSummary;
  content: string;
  link: string;
  status: "submitted" | "graded";
  submitted_at: string;
  is_late: boolean;
  score: string | null;
  max_points: number;
  feedback: string;
  graded_by: UserSummary | null;
  graded_at: string | null;
}

export interface Question {
  id: number;
  prompt: string;
  choices: string[];
  order: number;
  correct_index?: number;
  explanation?: string;
}

export interface Quiz {
  id: number;
  course: string;
  course_title: string;
  lesson: number | null;
  title: string;
  description: string;
  status: "draft" | "published";
  pass_score: number;
  question_count: number;
  best_score: number | null;
  questions: Question[];
  created_at: string;
}

export interface QuizReviewItem {
  question: number;
  selected: number;
  correct_index: number;
  is_correct: boolean;
  explanation: string;
}

export interface QuizAttemptResult {
  attempt: { id: number; score: number; passed: boolean; correct_count: number; total: number };
  review: QuizReviewItem[];
}

export interface Notification {
  id: number;
  kind: string;
  title: string;
  body: string;
  url: string;
  is_read: boolean;
  created_at: string;
}

export interface StatCard {
  key: string;
  label: string;
  value: number;
  hint: string;
}

export interface SeriesPoint {
  date: string;
  value: number;
}

export interface Overview {
  role: Role;
  cards: StatCard[];
  activity: SeriesPoint[];
  upcoming?: {
    id: number;
    title: string;
    course: string;
    course_title: string;
    due_at: string | null;
    submitted: boolean;
  }[];
  recent_grades?: {
    id: number;
    assignment: string;
    course_title: string;
    score: number;
    max_points: number;
    graded_at: string;
  }[];
  courses?: { slug: string; title: string; status: CourseStatus; students: number; avg_progress: number; completed: number }[];
  to_grade?: { id: number; assignment: string; course_title: string; student: string; submitted_at: string }[];
  users_by_role?: { role: string; value: number }[];
  courses_by_status?: { status: string; value: number }[];
  top_courses?: { slug: string; title: string; students: number }[];
}

export interface CourseAnalytics {
  course: { slug: string; title: string };
  students: number;
  avg_progress: number;
  progress_distribution: { bucket: string; value: number }[];
  lesson_completion: { lesson: string; rate: number }[];
  assignments: { id: number; title: string; submissions: number; avg_score: number | null; max_points: number }[];
  quizzes: { id: number; title: string; attempts: number; avg_score: number; pass_rate: number }[];
  enrollment_trend: SeriesPoint[];
}

// --- AI ------------------------------------------------------------------------------

export interface TraceStep {
  node: string;
  label: string;
  detail: string;
  ms: number;
}

export interface OutlineLesson {
  title: string;
  summary: string;
  duration_minutes: number;
  content?: string;
}

export interface OutlineModule {
  title: string;
  summary: string;
  lessons: OutlineLesson[];
}

export interface CourseOutline {
  title: string;
  description: string;
  learning_objectives: string[];
  modules: OutlineModule[];
}

export type AIJobKind = "course_outline" | "quiz" | "grading";
export type AIJobStatus = "pending" | "running" | "succeeded" | "failed";

export interface GradingSuggestion {
  criteria: { criterion: string; score: number; comment: string }[];
  suggested_score: number;
  feedback: string;
  strengths: string[];
  improvements: string[];
  max_points: number;
}

export interface AIJob {
  id: string;
  kind: AIJobKind;
  status: AIJobStatus;
  input: Record<string, unknown>;
  result: {
    outline?: CourseOutline;
    review?: { approved: boolean; score: number; issues: string[] };
    stats?: { modules: number; lessons: number; total_minutes: number; revisions: number };
    quiz?: { title: string; questions: Question[] };
    quiz_id?: number | null;
    concepts?: string[];
    suggestion?: GradingSuggestion;
  } | null;
  trace: TraceStep[];
  error: string;
  provider: string;
  course: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  duration_ms: number | null;
}

export interface AIStatus {
  provider: string;
  model: string;
  offline: boolean;
  agents: { name: string; description: string }[];
}

export interface TutorMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  citations: { lesson_id: number; title: string }[];
  trace: TraceStep[];
  intent: string;
  created_at: string;
}

export interface TutorThread {
  id: number;
  course: string;
  course_title: string;
  title: string;
  message_count: number;
  created_at: string;
  updated_at: string;
  messages?: TutorMessage[];
}
