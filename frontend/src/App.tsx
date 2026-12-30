import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router-dom";

import { RequireAuth, RequireRole } from "./auth/RequireAuth";
import { AppShell } from "./components/layout/AppShell";
import { PageSpinner } from "./components/ui/Spinner";
import { LoginPage, RegisterPage } from "./pages/AuthPages";
import { CatalogPage } from "./pages/CatalogPage";
import { DashboardPage } from "./pages/DashboardPage";
import { NotFoundPage } from "./pages/NotFoundPage";

// Heavier, role-specific screens are code-split.
const CourseDetailPage = lazy(() => import("./pages/course/CourseDetailPage").then((m) => ({ default: m.CourseDetailPage })));
const LessonPage = lazy(() => import("./pages/LessonPage").then((m) => ({ default: m.LessonPage })));
const DiscussionPage = lazy(() => import("./pages/DiscussionPage").then((m) => ({ default: m.DiscussionPage })));
const QuizPage = lazy(() => import("./pages/QuizPage").then((m) => ({ default: m.QuizPage })));
const CourseEditorPage = lazy(() => import("./pages/CourseEditorPage").then((m) => ({ default: m.CourseEditorPage })));
const GradingPage = lazy(() => import("./pages/GradingPage").then((m) => ({ default: m.GradingPage })));
const AIStudioPage = lazy(() => import("./pages/AIStudioPage").then((m) => ({ default: m.AIStudioPage })));
const CertificatesPage = lazy(() => import("./pages/CertificatePages").then((m) => ({ default: m.CertificatesPage })));
const CertificatePage = lazy(() => import("./pages/CertificatePages").then((m) => ({ default: m.CertificatePage })));
const TutorPage = lazy(() => import("./pages/OtherPages").then((m) => ({ default: m.TutorPage })));
const NotificationsPage = lazy(() => import("./pages/OtherPages").then((m) => ({ default: m.NotificationsPage })));
const UsersPage = lazy(() => import("./pages/OtherPages").then((m) => ({ default: m.UsersPage })));
const ProfilePage = lazy(() => import("./pages/OtherPages").then((m) => ({ default: m.ProfilePage })));

export default function App() {
  return (
    <Suspense fallback={<PageSpinner />}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/certificates/:code" element={<CertificatePage />} />
        <Route element={<RequireAuth />}>
          <Route element={<AppShell />}>
            <Route index element={<DashboardPage />} />
            <Route path="courses" element={<CatalogPage />} />
            <Route path="courses/:slug" element={<CourseDetailPage />} />
            <Route path="courses/:slug/lessons/:lessonId" element={<LessonPage />} />
            <Route path="courses/:slug/quizzes/:quizId" element={<QuizPage />} />
            <Route path="courses/:slug/discussions/:discussionId" element={<DiscussionPage />} />
            <Route path="tutor" element={<TutorPage />} />
            <Route path="certificates" element={<CertificatesPage />} />
            <Route path="notifications" element={<NotificationsPage />} />
            <Route path="profile" element={<ProfilePage />} />
            <Route element={<RequireRole roles={["instructor", "admin"]} />}>
              <Route path="courses/new" element={<CourseEditorPage />} />
              <Route path="courses/:slug/edit" element={<CourseEditorPage />} />
              <Route path="grading" element={<GradingPage />} />
              <Route path="ai-studio" element={<AIStudioPage />} />
            </Route>
            <Route element={<RequireRole roles={["admin"]} />}>
              <Route path="users" element={<UsersPage />} />
            </Route>
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Route>
      </Routes>
    </Suspense>
  );
}
