import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createFileRoute, Link } from "@tanstack/react-router";
import { ArrowLeft, ArrowRight, BookOpen, FolderOpen, Plus, Users } from "lucide-react";
import { TutorLayout } from "@/components/tutor/TutorLayout";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import {
  createSubjectCourse,
  getSubject,
  listSubjectCourses,
  type Course,
  type CourseStatus,
} from "@/lib/api";

export const Route = createFileRoute("/tutor/courses/subjects/$subjectId")({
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

export function SubjectCoursesContent({ subjectId }: { subjectId: number }) {
  const [courseDialogOpen, setCourseDialogOpen] = useState(false);
  const [courseStatus, setCourseStatus] = useState<CourseStatus>("draft");
  const [courseSearch, setCourseSearch] = useState("");
  const queryClient = useQueryClient();

  const subjectQuery = useQuery({
    queryKey: ["subjects", subjectId],
    queryFn: () => getSubject(subjectId),
  });
  const coursesQuery = useQuery({
    queryKey: ["subjects", subjectId, "courses"],
    queryFn: () => listSubjectCourses(subjectId),
  });
  const filteredCourses = useMemo(() => {
    const courses = coursesQuery.data ?? [];
    const search = courseSearch.trim().toLowerCase();
    if (!search) return courses;
    return courses.filter((course) => course.title.toLowerCase().includes(search));
  }, [courseSearch, coursesQuery.data]);

  const createCourseMutation = useMutation({
    mutationFn: (input: Omit<Parameters<typeof createSubjectCourse>[1], "subject_id">) =>
      createSubjectCourse(subjectId, input),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["subjects"] }),
        queryClient.invalidateQueries({ queryKey: ["subjects", subjectId, "courses"] }),
        queryClient.invalidateQueries({ queryKey: ["courses"] }),
      ]);
    },
  });

  return (
    <TutorLayout
      title={subjectQuery.data?.name ?? "Subject Courses"}
      subtitle={
        subjectQuery.data
          ? `Grade ${subjectQuery.data.grade_level} - ${subjectQuery.data.description}`
          : "Open a subject to manage the courses inside it."
      }
      actions={
        <div className="flex flex-wrap items-center gap-2">
          <Button asChild variant="outline">
            <Link to="/tutor/subjects">
              <ArrowLeft className="h-4 w-4" /> Back to Subjects
            </Link>
          </Button>
          <Dialog
            open={courseDialogOpen}
            onOpenChange={(nextOpen) => {
              setCourseDialogOpen(nextOpen);
              if (!nextOpen) {
                setCourseStatus("draft");
                createCourseMutation.reset();
              }
            }}
          >
            <DialogTrigger asChild>
              <Button className="gradient-ai text-white">
                <Plus className="h-4 w-4" /> Add Course
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Create a new course</DialogTitle>
              </DialogHeader>
              <form
                className="space-y-4"
                onSubmit={async (event) => {
                  event.preventDefault();
                  const formElement = event.currentTarget;
                  const form = new FormData(formElement);

                  try {
                    await createCourseMutation.mutateAsync({
                      title: String(form.get("title")),
                      description: String(form.get("description")),
                      status: courseStatus,
                    });
                    formElement.reset();
                    setCourseStatus("draft");
                    setCourseDialogOpen(false);
                  } catch {
                    // The mutation error is shown below.
                  }
                }}
              >
                {createCourseMutation.error && (
                  <Alert variant="destructive">
                    <AlertDescription>{createCourseMutation.error.message}</AlertDescription>
                  </Alert>
                )}
                <div className="space-y-1.5">
                  <Label htmlFor="course-title">Title</Label>
                  <Input
                    id="course-title"
                    name="title"
                    placeholder="e.g. Cell Structure"
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="course-description">Description</Label>
                  <Textarea
                    id="course-description"
                    name="description"
                    rows={3}
                    placeholder="What students will learn in this course..."
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label>Status</Label>
                  <Select
                    value={courseStatus}
                    onValueChange={(value) => setCourseStatus(value as CourseStatus)}
                  >
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="active">Active</SelectItem>
                      <SelectItem value="draft">Draft</SelectItem>
                      <SelectItem value="archived">Archived</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <DialogFooter>
                  <Button type="button" variant="outline" onClick={() => setCourseDialogOpen(false)}>
                    Cancel
                  </Button>
                  <Button
                    type="submit"
                    disabled={createCourseMutation.isPending}
                    className="gradient-ai text-white"
                  >
                    {createCourseMutation.isPending ? "Creating..." : "Create Course"}
                  </Button>
                </DialogFooter>
              </form>
            </DialogContent>
          </Dialog>
        </div>
      }
    >
      <div className="space-y-5">
        {subjectQuery.isPending && (
          <Card className="border-dashed p-8 text-center text-sm text-muted-foreground">
            Loading subject...
          </Card>
        )}

        {subjectQuery.error && (
          <Alert variant="destructive">
            <AlertDescription>{subjectQuery.error.message}</AlertDescription>
          </Alert>
        )}

        {subjectQuery.data && (
          <Card className="shadow-soft">
            <CardContent className="grid gap-4 p-5 md:grid-cols-4">
              <div>
                <div className="text-xs text-muted-foreground">Subject</div>
                <div className="font-semibold">{subjectQuery.data.name}</div>
              </div>
              <div>
                <div className="text-xs text-muted-foreground">Grade</div>
                <div className="font-semibold">Grade {subjectQuery.data.grade_level}</div>
              </div>
              <div>
                <div className="text-xs text-muted-foreground">Courses</div>
                <div className="font-semibold">{subjectQuery.data.course_count}</div>
              </div>
              <div>
                <div className="text-xs text-muted-foreground">Students</div>
                <div className="font-semibold">{subjectQuery.data.student_count}</div>
              </div>
              <p className="text-sm text-muted-foreground md:col-span-4">{subjectQuery.data.description}</p>
            </CardContent>
          </Card>
        )}

        <Card className="shadow-soft">
          <CardContent className="flex flex-col gap-4 p-5 md:flex-row md:items-end md:justify-between">
            <div className="space-y-1.5">
              <div className="text-sm font-semibold text-muted-foreground">Search courses</div>
              <p className="text-sm text-muted-foreground">
                Find a course in this subject by typing part of its name.
              </p>
            </div>
            <div className="w-full md:w-72">
              <Input
                value={courseSearch}
                onChange={(event) => setCourseSearch(event.target.value)}
                placeholder="Search by course name"
              />
            </div>
          </CardContent>
        </Card>

        {coursesQuery.isPending && (
          <Card className="border-dashed p-8 text-center text-sm text-muted-foreground">
            Loading courses...
          </Card>
        )}

        {coursesQuery.error && (
          <Alert variant="destructive">
            <AlertDescription>{coursesQuery.error.message}</AlertDescription>
          </Alert>
        )}

        {coursesQuery.data?.length === 0 && (
          <Card className="border-dashed p-10 text-center shadow-soft">
            <FolderOpen className="mx-auto h-9 w-9 text-muted-foreground" />
            <h3 className="mt-3 font-semibold">No courses in this subject yet</h3>
            <p className="mt-1 text-sm text-muted-foreground">
              Add the first learning unit for {subjectQuery.data?.name ?? "this subject"}.
            </p>
          </Card>
        )}

        {coursesQuery.data && coursesQuery.data.length > 0 && filteredCourses.length === 0 && (
          <Card className="border-dashed p-10 text-center shadow-soft">
            <FolderOpen className="mx-auto h-9 w-9 text-muted-foreground" />
            <h3 className="mt-3 font-semibold">No matching courses</h3>
            <p className="mt-1 text-sm text-muted-foreground">
              Try a different course name or clear the search field.
            </p>
          </Card>
        )}

        {filteredCourses.length > 0 && (
          <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
            {filteredCourses.map((course) => (
              <CourseCard key={course.id} course={course} />
            ))}
          </div>
        )}
      </div>
    </TutorLayout>
  );
}

function CourseCard({ course }: { course: Course }) {
  const statusStyles: Record<CourseStatus, string> = {
    active: "bg-emerald-500/10 text-emerald-600",
    draft: "bg-amber-500/10 text-amber-600",
    archived: "bg-muted text-muted-foreground",
  };

  return (
    <Card className="group overflow-hidden border-border/60 shadow-soft transition hover:-translate-y-0.5 hover:shadow-glow">
      <div className="h-1.5 gradient-ai" />
      <CardContent className="p-5">
        <div className="flex items-start justify-between gap-3">
          <h3 className="text-base font-bold leading-tight">{course.title}</h3>
          <Badge variant="secondary" className={statusStyles[course.status]}>
            {course.status[0].toUpperCase() + course.status.slice(1)}
          </Badge>
        </div>
        <p className="mt-1 text-xs font-medium text-primary">
          {course.subject} - Grade {course.grade_level}
        </p>
        <p className="mt-2 line-clamp-2 text-sm text-muted-foreground">{course.description}</p>
        <div className="mt-4 flex items-center gap-4 text-xs text-muted-foreground">
          <span className="inline-flex items-center gap-1">
            <Users className="h-3.5 w-3.5" /> {course.student_count} students
          </span>
          <span className="inline-flex items-center gap-1">
            <FolderOpen className="h-3.5 w-3.5" /> {course.resource_count} resources
          </span>
        </div>
        <Button asChild variant="outline" className="mt-5 w-full">
          <Link to="/tutor/courses/$courseId" params={{ courseId: String(course.id) }}>
            Open Course <ArrowRight className="h-4 w-4" />
          </Link>
        </Button>
      </CardContent>
    </Card>
  );
}
