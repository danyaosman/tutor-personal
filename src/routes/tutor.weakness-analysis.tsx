import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useEffect } from "react";

export const Route = createFileRoute("/tutor/weakness-analysis")({
  component: () => <RedirectToCourses />,
});

function RedirectToCourses() {
  const navigate = useNavigate();
  useEffect(() => {
    void navigate({ to: "/tutor/subjects", replace: true });
  }, [navigate]);
  return <div className="min-h-screen bg-background" />;
}
