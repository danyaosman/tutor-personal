import { createFileRoute, Outlet, useRouterState } from "@tanstack/react-router";
import { TutorSubjectsListPage } from "./tutor.courses";

export const Route = createFileRoute("/tutor/subjects")({
  head: () => ({ meta: [{ title: "Subjects - AI Tutor" }] }),
  component: TutorSubjectsRoute,
});

function TutorSubjectsRoute() {
  const pathname = useRouterState({ select: (state) => state.location.pathname });
  if (pathname.replace(/\/$/, "") !== "/tutor/subjects") {
    return <Outlet />;
  }
  return <TutorSubjectsListPage />;
}
