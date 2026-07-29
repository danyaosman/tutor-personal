import { useMemo, useState } from "react";
import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { createFileRoute, Link, Outlet, useRouterState } from "@tanstack/react-router";
import { BookOpen, MessageCircle, Search, Trash2, Users } from "lucide-react";
import { LearnerLayout } from "@/components/learner/LearnerLayout";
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
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import {
  enrollInSubject,
  getProfile,
  listAvailableSubjects,
  listEnrolledSubjects,
  listSubjectCourses,
  unenrollFromSubject,
  type Course,
  type LearnerSubject,
} from "@/lib/api";

export const Route = createFileRoute("/learner/courses")({
  head: () => ({ meta: [{ title: "My Subjects - AI Tutor" }] }),
  component: LearnerSubjectsPage,
});

function LearnerSubjectsPage() {
  const pathname = useRouterState({ select: (state) => state.location.pathname });
  if (pathname.replace(/\/$/, "") !== "/learner/courses") return <Outlet />;
  return <LearnerSubjectsList />;
}

function LearnerSubjectsList() {
  const [catalogOpen, setCatalogOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [enrolledSearchQuery, setEnrolledSearchQuery] = useState("");
  const queryClient = useQueryClient();
  const profileQuery = useQuery({ queryKey: ["auth", "profile"], queryFn: getProfile });
  const enrolledSubjectsQuery = useQuery({
    queryKey: ["enrolled-subjects"],
    queryFn: listEnrolledSubjects,
  });
  const availableSubjectsQuery = useQuery({
    queryKey: ["available-subjects"],
    queryFn: listAvailableSubjects,
  });
  const subjectCoursesQueries = useQueries({
    queries: (enrolledSubjectsQuery.data ?? []).map((subject) => ({
      queryKey: ["subjects", subject.id, "courses"],
      queryFn: () => listSubjectCourses(subject.id),
    })),
  });
  const enrollMutation = useMutation({
    mutationFn: enrollInSubject,
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["enrolled-subjects"] }),
        queryClient.invalidateQueries({ queryKey: ["available-subjects"] }),
        queryClient.invalidateQueries({ queryKey: ["enrolled-courses"] }),
      ]);
      setCatalogOpen(false);
      setSearchQuery("");
    },
  });
  const unenrollMutation = useMutation<void, Error, number>({
    mutationFn: unenrollFromSubject,
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["enrolled-subjects"] }),
        queryClient.invalidateQueries({ queryKey: ["available-subjects"] }),
        queryClient.invalidateQueries({ queryKey: ["enrolled-courses"] }),
        queryClient.invalidateQueries({ queryKey: ["learner-analytics-overview"] }),
      ]);
    },
  });

  const filteredAvailableSubjects = useMemo(() => {
    const normalizedQuery = searchQuery.trim().toLowerCase();
    if (!normalizedQuery) return availableSubjectsQuery.data ?? [];
    return (availableSubjectsQuery.data ?? []).filter((subject) =>
      [subject.name, subject.teacher_name, subject.description]
        .join(" ")
        .toLowerCase()
        .includes(normalizedQuery),
    );
  }, [availableSubjectsQuery.data, searchQuery]);

  const gradeLabel = profileQuery.data?.grade_level ? `Grade ${profileQuery.data.grade_level}` : "your grade";
  const normalizedEnrolledSearch = enrolledSearchQuery.trim().toLowerCase();
  const visibleSubjectGroups = (enrolledSubjectsQuery.data ?? [])
    .map((subject, index) => {
      const coursesQuery = subjectCoursesQueries[index];
      const subjectMatches = subject.name.toLowerCase().includes(normalizedEnrolledSearch);
      const matchingCourses =
        coursesQuery.data?.filter((course) =>
          course.title.toLowerCase().includes(normalizedEnrolledSearch),
        ) ?? [];
      return {
        subject,
        coursesQuery: {
          ...coursesQuery,
          data:
            !normalizedEnrolledSearch || subjectMatches
              ? coursesQuery.data
              : matchingCourses,
        },
        isVisible:
          !normalizedEnrolledSearch ||
          subjectMatches ||
          coursesQuery.isPending ||
          matchingCourses.length > 0,
      };
    })
    .filter((group) => group.isVisible);

  return (
    <LearnerLayout
      title="My Subjects"
      subtitle="Enrolling in a subject gives you access to every active course inside it."
      actions={
        <Dialog open={catalogOpen} onOpenChange={setCatalogOpen}>
          <DialogTrigger asChild>
            <Button className="gradient-ai text-white shadow-glow">
              <Search className="h-4 w-4" /> Browse {gradeLabel} Subjects
            </Button>
          </DialogTrigger>
          <DialogContent className="sm:max-w-2xl">
            <DialogHeader>
              <DialogTitle>Subjects for {gradeLabel}</DialogTitle>
            </DialogHeader>
            <div className="relative">
              <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                value={searchQuery}
                onChange={(event) => setSearchQuery(event.target.value)}
                placeholder="Search by subject, teacher, or description..."
                className="pl-9"
              />
            </div>
            {availableSubjectsQuery.isPending && <p className="text-sm text-muted-foreground">Loading subjects...</p>}
            {(availableSubjectsQuery.error || enrollMutation.error) && (
              <Alert variant="destructive">
                <AlertDescription>{availableSubjectsQuery.error?.message ?? enrollMutation.error?.message}</AlertDescription>
              </Alert>
            )}
            {!availableSubjectsQuery.isPending && filteredAvailableSubjects.length === 0 && (
              <p className="text-sm text-muted-foreground">No subjects match your search for {gradeLabel}.</p>
            )}
            <div className="max-h-[420px] space-y-3 overflow-y-auto pr-1">
              {filteredAvailableSubjects.map((subject) => (
                <BrowseSubjectRow
                  key={subject.id}
                  subject={subject}
                  isEnrolling={enrollMutation.isPending}
                  onEnroll={() => enrollMutation.mutate(subject.id)}
                />
              ))}
            </div>
            <DialogFooter>
              <DialogClose asChild><Button variant="outline">Close</Button></DialogClose>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      }
    >
      {(enrolledSubjectsQuery.data?.length ?? 0) > 0 && (
        <div className="relative mb-7">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground rtl:left-auto rtl:right-3" />
          <Input
            value={enrolledSearchQuery}
            onChange={(event) => setEnrolledSearchQuery(event.target.value)}
            placeholder="Search your subjects or courses..."
            className="pl-9 rtl:pl-3 rtl:pr-9"
          />
        </div>
      )}
      {enrolledSubjectsQuery.isPending && <LoadingCard text="Loading your subjects..." />}
      {enrolledSubjectsQuery.error && <ErrorAlert error={enrolledSubjectsQuery.error} />}
      {unenrollMutation.error && <ErrorAlert error={unenrollMutation.error} />}

      {enrolledSubjectsQuery.data?.length === 0 && (
        <Card className="border-dashed p-10 text-center shadow-soft">
          <BookOpen className="mx-auto h-9 w-9 text-muted-foreground" />
          <h3 className="mt-3 font-semibold">You are not enrolled in any subjects yet</h3>
          <p className="mt-1 text-sm text-muted-foreground">Browse the subjects created for {gradeLabel}, then enroll once to unlock all of their active courses.</p>
        </Card>
      )}

      <div className="space-y-10">
        {visibleSubjectGroups.map(({ subject, coursesQuery }) => (
          <SubjectCourseGroup
            key={subject.id}
            subject={subject}
            coursesQuery={coursesQuery}
            isUnenrolling={unenrollMutation.isPending}
            onUnenroll={() => unenrollMutation.mutateAsync(subject.id)}
          />
        ))}
        {!enrolledSubjectsQuery.isPending &&
          normalizedEnrolledSearch &&
          visibleSubjectGroups.length === 0 && (
            <Card className="border-dashed p-8 text-center text-sm text-muted-foreground">
              No subjects or courses match your search.
            </Card>
          )}
      </div>
    </LearnerLayout>
  );
}

function BrowseSubjectRow({ subject, isEnrolling, onEnroll }: { subject: LearnerSubject; isEnrolling: boolean; onEnroll: () => void }) {
  return (
    <div className="rounded-lg border p-3">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-semibold">{subject.name}</h3>
            <Badge variant="secondary" className="bg-emerald-500/10 text-emerald-600">Grade {subject.grade_level}</Badge>
          </div>
          <div className="mt-1 text-xs text-muted-foreground">{subject.teacher_name} · {subject.course_count} courses</div>
          <p className="mt-2 line-clamp-2 text-xs text-muted-foreground">{subject.description}</p>
        </div>
        <Button size="sm" disabled={subject.is_enrolled || isEnrolling} onClick={onEnroll} className={subject.is_enrolled ? "" : "gradient-ai text-white"} variant={subject.is_enrolled ? "outline" : "default"}>
          {subject.is_enrolled ? "Enrolled" : isEnrolling ? "Enrolling..." : "Enroll"}
        </Button>
      </div>
    </div>
  );
}

function SubjectCourseGroup({ subject, coursesQuery, isUnenrolling, onUnenroll }: { subject: LearnerSubject; coursesQuery: { data?: Course[]; isPending: boolean; error: Error | null }; isUnenrolling: boolean; onUnenroll: () => Promise<void> }) {
  const [deleteOpen, setDeleteOpen] = useState(false);
  return (
    <section className="relative border border-border/80 px-5 pb-5 pt-9 shadow-soft sm:px-6">
      <div className="absolute -top-4 left-4 flex items-center gap-2 bg-background px-3">
        <h2 className="text-lg font-bold">{subject.name}</h2>
        <Badge variant="secondary" className="bg-primary/10 text-primary">Grade {subject.grade_level}</Badge>
      </div>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-sm text-muted-foreground">{subject.teacher_name} · {subject.description}</p>
          <p className="mt-1 text-xs text-muted-foreground">Enrollment includes every active course in this subject.</p>
        </div>
        <AlertDialog open={deleteOpen} onOpenChange={setDeleteOpen}>
          <AlertDialogTrigger asChild><Button size="sm" variant="outline" className="text-destructive hover:text-destructive"><Trash2 className="h-4 w-4" /> Unenroll</Button></AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader><AlertDialogTitle>Unenroll from {subject.name}?</AlertDialogTitle><AlertDialogDescription>This removes access to every course in this subject.</AlertDialogDescription></AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel disabled={isUnenrolling}>Cancel</AlertDialogCancel>
              <AlertDialogAction disabled={isUnenrolling} className="bg-destructive text-destructive-foreground hover:bg-destructive/90" onClick={async (event) => { event.preventDefault(); try { await onUnenroll(); setDeleteOpen(false); } catch { /* The mutation error is shown above. */ } }}>{isUnenrolling ? "Unenrolling..." : "Unenroll"}</AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </div>
      <div className="mt-5">
        {coursesQuery.isPending && <LoadingCard text="Loading courses..." />}
        {coursesQuery.error && <ErrorAlert error={coursesQuery.error} />}
        {coursesQuery.data?.length === 0 && <Card className="border-dashed p-8 text-center text-sm text-muted-foreground">No active courses have been added to this subject yet.</Card>}
        {coursesQuery.data && coursesQuery.data.length > 0 && <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">{coursesQuery.data.map((course) => <EnrolledCourseCard key={course.id} course={course} />)}</div>}
      </div>
    </section>
  );
}

function EnrolledCourseCard({ course }: { course: Course }) {
  return <Card className="overflow-hidden border-border/60 shadow-soft transition hover:shadow-glow/40"><div className="h-1.5 gradient-ai" /><CardContent className="p-5"><div className="flex items-start justify-between gap-2"><h3 className="text-base font-bold leading-tight">{course.title}</h3><Badge variant="secondary" className="bg-blue-500/10 text-blue-600">{course.status[0].toUpperCase() + course.status.slice(1)}</Badge></div><p className="mt-3 line-clamp-3 text-sm text-muted-foreground">{course.description}</p><div className="mt-4 text-xs text-muted-foreground"><span className="inline-flex items-center gap-1"><Users className="h-3.5 w-3.5" /> {course.student_count} students</span></div><Button className="mt-4 w-full gradient-ai text-white shadow-glow" asChild><Link to="/learner/courses/$courseId" params={{ courseId: String(course.id) }}><MessageCircle className="h-4 w-4" /> Open Course</Link></Button></CardContent></Card>;
}

function LoadingCard({ text }: { text: string }) { return <Card className="border-dashed p-8 text-center text-sm text-muted-foreground">{text}</Card>; }
function ErrorAlert({ error }: { error: Error }) { return <Alert variant="destructive"><AlertDescription>{error.message}</AlertDescription></Alert>; }
