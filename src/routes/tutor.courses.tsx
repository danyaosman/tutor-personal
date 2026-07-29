import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createFileRoute,
  Outlet,
  useNavigate,
  useRouterState,
} from "@tanstack/react-router";
import { ArrowRight, BookOpen, Pencil, Plus, Trash2, Users } from "lucide-react";
import { TutorLayout } from "@/components/tutor/TutorLayout";
import { Alert, AlertDescription } from "@/components/ui/alert";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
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
  createSubject,
  deleteSubject,
  listSubjects,
  updateSubject,
  type Subject,
} from "@/lib/api";
import { gradeLevels } from "@/lib/grades";

export const Route = createFileRoute("/tutor/courses")({
  head: () => ({ meta: [{ title: "Subjects - AI Tutor" }] }),
  component: TutorCoursesRedirect,
});

const subjectQueryKey = ["subjects"] as const;

export function TutorSubjectsPage() {
  return <TutorSubjectsListPage />;
}

function TutorCoursesRedirect() {
  const navigate = useNavigate();
  const pathname = useRouterState({ select: (state) => state.location.pathname });
  const isCoursesIndex = pathname.replace(/\/$/, "") === "/tutor/courses";

  useEffect(() => {
    if (isCoursesIndex) {
      void navigate({ to: "/tutor/subjects", replace: true });
    }
  }, [isCoursesIndex, navigate]);

  if (!isCoursesIndex) {
    return <Outlet />;
  }

  return <div className="min-h-screen bg-background" />;
}

export function TutorSubjectsListPage() {
  const [subjectDialogOpen, setSubjectDialogOpen] = useState(false);
  const [editingSubject, setEditingSubject] = useState<Subject | null>(null);
  const [subjectStatus, setSubjectStatus] = useState<"create" | "update">("create");
  const [gradeFilter, setGradeFilter] = useState<string>("all");
  const [deletingSubject, setDeletingSubject] = useState<Subject | null>(null);
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const subjectsQuery = useQuery({
    queryKey: subjectQueryKey,
    queryFn: listSubjects,
  });

  const filteredSubjects = useMemo(() => {
    const subjects = subjectsQuery.data ?? [];
    if (gradeFilter === "all") return subjects;
    return subjects.filter((subject) => String(subject.grade_level) === gradeFilter);
  }, [gradeFilter, subjectsQuery.data]);

  const createSubjectMutation = useMutation({
    mutationFn: createSubject,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: subjectQueryKey });
    },
  });
  const updateSubjectMutation = useMutation({
    mutationFn: ({ subjectId, input }: { subjectId: number; input: Parameters<typeof updateSubject>[1] }) =>
      updateSubject(subjectId, input),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: subjectQueryKey });
    },
  });
  const deleteSubjectMutation = useMutation({
    mutationFn: deleteSubject,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: subjectQueryKey });
    },
  });

  return (
    <TutorLayout
      title="Subjects"
      subtitle="Showcase every subject here, filter them by grade, and open one to manage its courses."
      actions={
        <Dialog
          open={subjectDialogOpen}
          onOpenChange={(nextOpen) => {
            setSubjectDialogOpen(nextOpen);
            if (!nextOpen) {
              setEditingSubject(null);
              setSubjectStatus("create");
              createSubjectMutation.reset();
              updateSubjectMutation.reset();
            }
          }}
        >
          <DialogTrigger asChild>
            <Button className="gradient-ai text-white shadow-glow hover:opacity-90">
              <Plus className="h-4 w-4" /> Add Subject
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>
                {subjectStatus === "create" ? "Create a new subject" : "Edit subject"}
              </DialogTitle>
            </DialogHeader>
            <form
              className="space-y-4"
              onSubmit={async (event) => {
                event.preventDefault();
                const formElement = event.currentTarget;
                const form = new FormData(formElement);
                const payload = {
                  name: String(form.get("name")),
                  description: String(form.get("description")),
                  grade_level: Number(form.get("grade_level")),
                };

                try {
                  if (editingSubject) {
                    await updateSubjectMutation.mutateAsync({
                      subjectId: editingSubject.id,
                      input: payload,
                    });
                  } else {
                    await createSubjectMutation.mutateAsync(payload);
                  }
                  formElement.reset();
                  setEditingSubject(null);
                  setSubjectStatus("create");
                  setSubjectDialogOpen(false);
                } catch {
                  // The mutation error is rendered below.
                }
              }}
            >
              {(createSubjectMutation.error || updateSubjectMutation.error) && (
                <Alert variant="destructive">
                  <AlertDescription>
                    {createSubjectMutation.error?.message ?? updateSubjectMutation.error?.message}
                  </AlertDescription>
                </Alert>
              )}
              <div className="space-y-1.5">
                <Label htmlFor="name">Name</Label>
                <Input
                  id="name"
                  name="name"
                  placeholder="Biology"
                  defaultValue={editingSubject?.name ?? ""}
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="description">Description</Label>
                <Textarea
                  id="description"
                  name="description"
                  rows={3}
                  placeholder="What this subject covers..."
                  defaultValue={editingSubject?.description ?? ""}
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label>Grade Level</Label>
                <Select name="grade_level" defaultValue={String(editingSubject?.grade_level ?? 10)} required>
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {gradeLevels.map((grade) => (
                      <SelectItem key={grade.value} value={grade.value}>
                        {grade.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <DialogFooter>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => {
                    setSubjectDialogOpen(false);
                    setEditingSubject(null);
                    setSubjectStatus("create");
                  }}
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  disabled={createSubjectMutation.isPending || updateSubjectMutation.isPending}
                  className="gradient-ai text-white"
                >
                  {subjectStatus === "create"
                    ? createSubjectMutation.isPending
                      ? "Creating..."
                      : "Create Subject"
                    : updateSubjectMutation.isPending
                      ? "Saving..."
                      : "Save Changes"}
                </Button>
              </DialogFooter>
            </form>
          </DialogContent>
        </Dialog>
      }
    >
      <div className="space-y-5">
        <Card className="shadow-soft">
          <CardContent className="flex flex-col gap-4 p-5 md:flex-row md:items-end md:justify-between">
            <div className="space-y-1.5">
              <div className="text-sm font-semibold text-muted-foreground">Filter by grade</div>
              <p className="text-sm text-muted-foreground">
                Narrow the subject list to the grade you want to teach.
              </p>
            </div>
            <div className="w-full md:w-56">
              <Select value={gradeFilter} onValueChange={setGradeFilter}>
                <SelectTrigger>
                  <SelectValue placeholder="All grades" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All grades</SelectItem>
                  {gradeLevels.map((grade) => (
                    <SelectItem key={grade.value} value={grade.value}>
                      {grade.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </CardContent>
        </Card>

        {subjectsQuery.isPending && (
          <Card className="border-dashed p-8 text-center text-sm text-muted-foreground">
            Loading subjects...
          </Card>
        )}

      {subjectsQuery.error && (
          <Alert variant="destructive">
            <AlertDescription className="flex items-center justify-between gap-4">
              <span>{subjectsQuery.error.message}</span>
              <Button size="sm" variant="outline" onClick={() => subjectsQuery.refetch()}>
                Try Again
              </Button>
            </AlertDescription>
          </Alert>
      )}
      {deleteSubjectMutation.error && (
        <Alert variant="destructive">
          <AlertDescription>{deleteSubjectMutation.error.message}</AlertDescription>
        </Alert>
      )}

      <AlertDialog
        open={deletingSubject !== null}
        onOpenChange={(open) => {
          if (!open && !deleteSubjectMutation.isPending) setDeletingSubject(null);
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete this subject and all of its courses?</AlertDialogTitle>
            <AlertDialogDescription>
              {deletingSubject
                ? `"${deletingSubject.name}" and its courses, resources, practice quizzes, flashcards, chats, and syllabus will be permanently deleted.`
                : ""}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deleteSubjectMutation.isPending}>Cancel</AlertDialogCancel>
            <AlertDialogAction
              disabled={deleteSubjectMutation.isPending}
              onClick={async (event) => {
                event.preventDefault();
                if (!deletingSubject) return;
                try {
                  await deleteSubjectMutation.mutateAsync(deletingSubject.id);
                  if (editingSubject?.id === deletingSubject.id) {
                    setEditingSubject(null);
                    setSubjectStatus("create");
                  }
                  setDeletingSubject(null);
                } catch {
                  // The error remains visible and the dialog stays open.
                }
              }}
            >
              {deleteSubjectMutation.isPending ? "Deleting..." : "Delete subject"}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

        {subjectsQuery.data?.length === 0 && (
          <Card className="border-dashed p-10 text-center shadow-soft">
            <BookOpen className="mx-auto h-9 w-9 text-muted-foreground" />
            <h3 className="mt-3 font-semibold">No subjects yet</h3>
            <p className="mt-1 text-sm text-muted-foreground">
              Create your first subject, then open it to add courses.
            </p>
          </Card>
        )}

        {subjectsQuery.data && subjectsQuery.data.length > 0 && filteredSubjects.length === 0 && (
          <Card className="border-dashed p-10 text-center shadow-soft">
            <BookOpen className="mx-auto h-9 w-9 text-muted-foreground" />
            <h3 className="mt-3 font-semibold">No subjects for this grade</h3>
            <p className="mt-1 text-sm text-muted-foreground">
              Try a different grade or clear the filter to see every subject.
            </p>
          </Card>
        )}

        {filteredSubjects.length > 0 && (
          <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
            {filteredSubjects.map((subject) => (
              <Card
                key={subject.id}
                className="group overflow-hidden border-border/60 shadow-soft transition hover:-translate-y-0.5 hover:shadow-glow"
                role="button"
                tabIndex={0}
                onClick={() =>
                  navigate({
                    to: "/tutor/subjects/$subjectId",
                    params: { subjectId: String(subject.id) },
                  })
                }
                onKeyDown={(event) => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    navigate({
                      to: "/tutor/subjects/$subjectId",
                      params: { subjectId: String(subject.id) },
                    });
                  }
                }}
              >
                <div className="h-1.5 gradient-ai" />
                <CardContent className="p-5">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <h3 className="text-base font-bold leading-tight">{subject.name}</h3>
                      <p className="mt-1 text-xs font-medium text-primary">
                        Grade {subject.grade_level}
                      </p>
                    </div>
                    <Badge variant="secondary" className="bg-primary/10 text-primary">
                      {subject.course_count} courses
                    </Badge>
                  </div>
                  <p className="mt-2 line-clamp-3 text-sm text-muted-foreground">
                    {subject.description}
                  </p>
                  <div className="mt-4 flex items-center gap-4 text-xs text-muted-foreground">
                    <span className="inline-flex items-center gap-1">
                      <Users className="h-3.5 w-3.5" /> {subject.student_count} students
                    </span>
                  </div>
                  <div className="mt-4 flex gap-2">
                    <Button
                      size="sm"
                      variant="outline"
                      className="flex-1"
                      onClick={(event) => {
                        event.stopPropagation();
                        navigate({
                          to: "/tutor/subjects/$subjectId",
                          params: { subjectId: String(subject.id) },
                        });
                      }}
                    >
                      View Courses <ArrowRight className="h-4 w-4" />
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={(event) => {
                        event.stopPropagation();
                        setEditingSubject(subject);
                        setSubjectStatus("update");
                        setSubjectDialogOpen(true);
                      }}
                    >
                      <Pencil className="h-4 w-4" />
                    </Button>
                    <Button
                      size="sm"
                      variant="outline"
                      className="text-destructive hover:text-destructive"
                      onClick={(event) => {
                        event.stopPropagation();
                        deleteSubjectMutation.reset();
                        setDeletingSubject(subject);
                      }}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>
    </TutorLayout>
  );
}
