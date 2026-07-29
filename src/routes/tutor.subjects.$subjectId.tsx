import { createFileRoute, Link } from "@tanstack/react-router";
import { ArrowLeft, BookOpen } from "lucide-react";
import { TutorLayout } from "@/components/tutor/TutorLayout";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { SubjectCoursesContent } from "./tutor.courses.subjects.$subjectId";

export const Route = createFileRoute("/tutor/subjects/$subjectId")({
  head: () => ({ meta: [{ title: "Subject Courses - AI Tutor" }] }),
  component: SubjectCoursesPage,
});

function SubjectCoursesPage() {
  const { subjectId: subjectIdParam } = Route.useParams();
  const subjectId = Number(subjectIdParam);

  if (!Number.isFinite(subjectId)) {
    return (
      <TutorLayout title="Subject Courses" subtitle="The subject link is invalid.">
        <Card className="border-dashed p-10 text-center shadow-soft">
          <BookOpen className="mx-auto h-9 w-9 text-muted-foreground" />
          <h3 className="mt-3 font-semibold">Invalid subject</h3>
          <p className="mt-1 text-sm text-muted-foreground">
            Go back to the subjects page and open a valid subject.
          </p>
          <Button asChild className="mt-5">
            <Link to="/tutor/subjects">
              <ArrowLeft className="h-4 w-4" /> Back to Subjects
            </Link>
          </Button>
        </Card>
      </TutorLayout>
    );
  }

  return <SubjectCoursesContent subjectId={subjectId} />;
}
