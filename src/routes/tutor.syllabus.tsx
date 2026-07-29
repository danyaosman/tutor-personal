import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createFileRoute, Link } from "@tanstack/react-router";
import {
  BookOpen,
  ChevronDown,
  ChevronUp,
  FileText,
  LoaderCircle,
  Save,
  Sparkles,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import { TutorLayout } from "@/components/tutor/TutorLayout";
import { ResourceProcessingJobs } from "@/components/tutor/ResourceProcessingJobs";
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
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import {
  generateSubjectSyllabus,
  getSubjectSyllabus,
  deleteCourseResource,
  listCourseResources,
  listCourses,
  listSubjects,
  listSubjectCourses,
  updateCourse,
  updateSubjectSyllabus,
  uploadCourseResource,
  type CourseResource,
} from "@/lib/api";
import { useEduLang } from "@/lib/edumindUi";

type SyllabusSearch = {
  courseId?: number;
};

export const Route = createFileRoute("/tutor/syllabus")({
  validateSearch: (search: Record<string, unknown>): SyllabusSearch => {
    const rawCourseId = search.courseId;
    const courseId =
      typeof rawCourseId === "number"
        ? rawCourseId
        : typeof rawCourseId === "string"
          ? Number(rawCourseId)
          : undefined;
    return {
      courseId: Number.isFinite(courseId) ? courseId : undefined,
    };
  },
  head: () => ({ meta: [{ title: "Syllabus - AI Tutor" }] }),
  component: TutorSyllabusPage,
});

function formatDateTime(value?: string | null) {
  if (!value) return "Not saved yet";
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function TutorSyllabusPage() {
  const search = Route.useSearch();
  const { lang } = useEduLang();
  const [selectedSubjectId, setSelectedSubjectId] = useState<number | null>(null);
  const [selectedCourseId, setSelectedCourseId] = useState<number | null>(search.courseId ?? null);
  const [draftContent, setDraftContent] = useState("");
  const [notes, setNotes] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [overwriteDialogOpen, setOverwriteDialogOpen] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const queryClient = useQueryClient();
  const coursesQuery = useQuery({
    queryKey: ["courses"],
    queryFn: listCourses,
  });
  const subjectsQuery = useQuery({ queryKey: ["subjects"], queryFn: listSubjects });
  const subjectCoursesQuery = useQuery({
    queryKey: ["subjects", selectedSubjectId, "courses"],
    queryFn: () => listSubjectCourses(selectedSubjectId ?? 0),
    enabled: selectedSubjectId !== null,
  });
  const selectedSubject = subjectsQuery.data?.find((subject) => subject.id === selectedSubjectId);
  const syllabusQuery = useQuery({
    queryKey: ["subjects", selectedSubjectId, "syllabus"],
    queryFn: () => getSubjectSyllabus(selectedSubjectId ?? 0),
    enabled: selectedSubjectId !== null,
    refetchOnMount: "always",
  });
  const resourcesQuery = useQuery({
    queryKey: ["courses", selectedCourseId, "resources"],
    queryFn: () => listCourseResources(selectedCourseId ?? 0),
    enabled: selectedCourseId !== null,
  });
  const uploadMutation = useMutation({
    mutationFn: (file: File) => uploadCourseResource(selectedCourseId ?? 0, file),
    onSuccess: async () => {
      setSelectedFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["courses"] }),
        queryClient.invalidateQueries({
          queryKey: ["courses", selectedCourseId, "resources"],
        }),
        queryClient.invalidateQueries({
          queryKey: ["courses", selectedCourseId, "resource-jobs"],
        }),
      ]);
    },
  });
  const saveMutation = useMutation({
    mutationFn: () => updateSubjectSyllabus(selectedSubjectId ?? 0, draftContent),
    onSuccess: async (syllabus) => {
      queryClient.setQueryData(["subjects", selectedSubjectId, "syllabus"], syllabus);
      setDraftContent(syllabus.content);
    },
  });
  const deleteResourceMutation = useMutation<void, Error, number>({
    mutationFn: (resourceId) =>
      deleteCourseResource(selectedCourseId ?? 0, resourceId),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["courses"] }),
        queryClient.invalidateQueries({
          queryKey: ["courses", selectedCourseId, "resources"],
        }),
      ]);
    },
  });
  const generateMutation = useMutation({
    mutationFn: (overwrite: boolean) =>
      generateSubjectSyllabus(selectedSubjectId ?? 0, notes, lang, overwrite),
    onSuccess: async (syllabus) => {
      queryClient.setQueryData(["subjects", selectedSubjectId, "syllabus"], syllabus);
      setDraftContent(syllabus.content);
    },
  });
  const reorderMutation = useMutation({
    mutationFn: async (courseIds: number[]) => {
      await Promise.all(
        courseIds.map((courseId, orderIndex) =>
          updateCourse(courseId, { order_index: orderIndex }),
        ),
      );
    },
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: ["subjects", selectedSubjectId, "courses"],
        }),
        queryClient.invalidateQueries({ queryKey: ["courses"] }),
      ]);
    },
  });

  function moveCourse(courseIndex: number, direction: -1 | 1) {
    if (!subjectCoursesQuery.data) return;
    const targetIndex = courseIndex + direction;
    if (targetIndex < 0 || targetIndex >= subjectCoursesQuery.data.length) return;
    const reordered = [...subjectCoursesQuery.data];
    [reordered[courseIndex], reordered[targetIndex]] = [
      reordered[targetIndex],
      reordered[courseIndex],
    ];
    reorderMutation.mutate(reordered.map((course) => course.id));
  }

  useEffect(() => {
    if (!subjectsQuery.data?.length) return;
    if (search.courseId && coursesQuery.data) {
      const linkedCourse = coursesQuery.data.find((course) => course.id === search.courseId);
      const linkedSubject = subjectsQuery.data.find((subject) => subject.name === linkedCourse?.subject);
      if (linkedSubject && linkedSubject.id !== selectedSubjectId) {
        setSelectedSubjectId(linkedSubject.id);
      }
      return;
    }
    if (selectedSubjectId === null) {
      setSelectedSubjectId(subjectsQuery.data[0].id);
    }
  }, [coursesQuery.data, search.courseId, selectedSubjectId, subjectsQuery.data]);

  useEffect(() => {
    if (!subjectCoursesQuery.data) return;
    if (!selectedCourseId || !subjectCoursesQuery.data.some((course) => course.id === selectedCourseId)) {
      setSelectedCourseId(subjectCoursesQuery.data[0]?.id ?? null);
    }
  }, [selectedCourseId, subjectCoursesQuery.data]);

  useEffect(() => {
    if (
      syllabusQuery.data &&
      syllabusQuery.data.subject_id === selectedSubjectId
    ) {
      setDraftContent(syllabusQuery.data.content);
    }
  }, [selectedSubjectId, syllabusQuery.data]);

  const hasUnsavedDraftChanges =
    Boolean(syllabusQuery.data) && draftContent !== syllabusQuery.data?.content;

  useEffect(() => {
    const handleBeforeUnload = (event: BeforeUnloadEvent) => {
      if (!hasUnsavedDraftChanges) return;
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", handleBeforeUnload);
    return () => window.removeEventListener("beforeunload", handleBeforeUnload);
  }, [hasUnsavedDraftChanges]);

  return (
    <TutorLayout
      title="Syllabus"
      subtitle="Define one subject-wide plan from the ordered courses and all of their materials."
    >
      {(coursesQuery.error || subjectsQuery.error || subjectCoursesQuery.error || reorderMutation.error) && (
        <Alert variant="destructive">
          <AlertDescription>{coursesQuery.error?.message ?? subjectsQuery.error?.message ?? subjectCoursesQuery.error?.message ?? reorderMutation.error?.message}</AlertDescription>
        </Alert>
      )}

      <div className="grid gap-5 xl:grid-cols-[320px_minmax(0,1fr)]">
        <Card className="h-fit shadow-soft">
          <CardHeader>
            <CardTitle className="text-base">Subject and Course Sequence</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {coursesQuery.isPending && (
              <p className="text-sm text-muted-foreground">Loading courses...</p>
            )}
            {coursesQuery.data?.length === 0 && (
              <div className="rounded-lg border border-dashed p-6 text-center">
                <BookOpen className="mx-auto h-8 w-8 text-muted-foreground" />
                <p className="mt-2 text-sm font-medium">No courses yet</p>
                <Button asChild className="mt-4 gradient-ai text-white">
                  <Link to="/tutor/subjects">Create Course</Link>
                </Button>
              </div>
            )}
            {(subjectsQuery.data?.length ?? 0) > 0 && (
              <div className="space-y-1.5">
                <Label>Subject</Label>
                <Select
                  value={selectedSubjectId ? String(selectedSubjectId) : ""}
                  disabled={hasUnsavedDraftChanges}
                  onValueChange={(value) => {
                    setSelectedSubjectId(Number(value));
                    setSelectedCourseId(null);
                    setDraftContent("");
                    setSelectedFile(null);
                    setNotes("");
                    if (fileInputRef.current) fileInputRef.current.value = "";
                    saveMutation.reset();
                    generateMutation.reset();
                    uploadMutation.reset();
                  }}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {subjectsQuery.data?.map((subject) => (
                      <SelectItem key={subject.id} value={String(subject.id)}>
                        {subject.name} (Grade {subject.grade_level})
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            )}

            {selectedSubjectId !== null && (
              <div className="space-y-1.5">
                <Label>Resource upload course</Label>
                <Select
                  value={selectedCourseId ? String(selectedCourseId) : ""}
                  disabled={
                    subjectCoursesQuery.isPending ||
                    subjectCoursesQuery.data?.length === 0
                  }
                  onValueChange={(value) => {
                    setSelectedCourseId(Number(value));
                    setSelectedFile(null);
                    if (fileInputRef.current) fileInputRef.current.value = "";
                    saveMutation.reset();
                    generateMutation.reset();
                    uploadMutation.reset();
                  }}
                >
                  <SelectTrigger>
                    <SelectValue
                      placeholder={
                        subjectCoursesQuery.isPending
                          ? "Loading courses..."
                          : subjectCoursesQuery.data?.length === 0
                            ? "No courses created"
                            : "Choose a course for uploads"
                      }
                    />
                  </SelectTrigger>
                  <SelectContent>
                    {subjectCoursesQuery.data?.map((course) => (
                      <SelectItem key={course.id} value={String(course.id)}>{course.title}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <p className="text-xs text-muted-foreground">
                  Files uploaded on this page are stored in this course, while syllabus
                  generation uses materials from every course in the subject.
                </p>
                {subjectCoursesQuery.data?.length === 0 && <p className="text-xs text-muted-foreground">Create a course in {selectedSubject?.name ?? "this subject"} before generating its syllabus.</p>}
              </div>
            )}

            {(subjectCoursesQuery.data?.length ?? 0) > 0 && (
              <div className="space-y-2">
                <Label>Course progression</Label>
                <p className="text-xs text-muted-foreground">
                  Arrange the order in which the subject should build from one course to the next.
                </p>
                {subjectCoursesQuery.data?.map((course, index) => (
                  <div key={course.id} className="flex items-center gap-2 rounded-lg border p-2">
                    <Badge variant="secondary">{index + 1}</Badge>
                    <span className="min-w-0 flex-1 truncate text-sm font-medium">
                      {course.title}
                    </span>
                    <Button
                      type="button"
                      size="icon"
                      variant="ghost"
                      className="h-7 w-7"
                      disabled={index === 0 || reorderMutation.isPending}
                      onClick={() => moveCourse(index, -1)}
                    >
                      <ChevronUp className="h-4 w-4" />
                    </Button>
                    <Button
                      type="button"
                      size="icon"
                      variant="ghost"
                      className="h-7 w-7"
                      disabled={
                        index === (subjectCoursesQuery.data?.length ?? 0) - 1 ||
                        reorderMutation.isPending
                      }
                      onClick={() => moveCourse(index, 1)}
                    >
                      <ChevronDown className="h-4 w-4" />
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="shadow-soft">
          <CardHeader>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <CardTitle>Syllabus Draft</CardTitle>
                <p className="mt-1 text-xs text-muted-foreground">
                  Updated {formatDateTime(syllabusQuery.data?.updated_at)}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="outline"
                  disabled={
                    !selectedSubjectId ||
                    subjectCoursesQuery.data?.length === 0 ||
                    generateMutation.isPending
                  }
                  onClick={() => {
                    if (syllabusQuery.data?.content.trim()) {
                      setOverwriteDialogOpen(true);
                    } else {
                      generateMutation.mutate(false);
                    }
                  }}
                >
                  {generateMutation.isPending ? (
                    <LoaderCircle className="h-4 w-4 animate-spin" />
                  ) : (
                    <Sparkles className="h-4 w-4" />
                  )}
                  Generate Subject Draft
                </Button>
                <Button
                  type="button"
                  className="gradient-ai text-white"
                  disabled={!selectedSubjectId || !draftContent.trim() || saveMutation.isPending}
                  onClick={() => saveMutation.mutate()}
                >
                  {saveMutation.isPending ? (
                    <LoaderCircle className="h-4 w-4 animate-spin" />
                  ) : (
                    <Save className="h-4 w-4" />
                  )}
                  Save Draft Changes
                </Button>
                <AlertDialog open={overwriteDialogOpen} onOpenChange={setOverwriteDialogOpen}>
                  <AlertDialogContent>
                    <AlertDialogHeader>
                      <AlertDialogTitle>Replace the saved syllabus draft?</AlertDialogTitle>
                      <AlertDialogDescription>
                        Generating again replaces the current draft. A revision copy will be kept
                        on the server. Save any manual changes first if you want them included in
                        that revision.
                      </AlertDialogDescription>
                    </AlertDialogHeader>
                    <AlertDialogFooter>
                      <AlertDialogCancel>Cancel</AlertDialogCancel>
                      <AlertDialogAction
                        onClick={() => {
                          setOverwriteDialogOpen(false);
                          generateMutation.mutate(true);
                        }}
                      >
                        Replace and generate
                      </AlertDialogAction>
                    </AlertDialogFooter>
                  </AlertDialogContent>
                </AlertDialog>
              </div>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            {(syllabusQuery.error ||
              resourcesQuery.error ||
              uploadMutation.error ||
              deleteResourceMutation.error ||
              saveMutation.error ||
              generateMutation.error) && (
              <Alert variant="destructive">
                <AlertDescription>
                  {syllabusQuery.error?.message ??
                    resourcesQuery.error?.message ??
                    uploadMutation.error?.message ??
                    deleteResourceMutation.error?.message ??
                    saveMutation.error?.message ??
                    generateMutation.error?.message}
                </AlertDescription>
              </Alert>
            )}
            {syllabusQuery.isPending && selectedSubjectId && (
              <div className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground">
                Loading syllabus...
              </div>
            )}
            {!selectedSubjectId && (
              <div className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground">
                Select a subject to manage its syllabus.
              </div>
            )}
            {selectedSubjectId && !syllabusQuery.isPending && (
              <>
                <div className="space-y-1.5">
                  <Label htmlFor="syllabus-source-text">
                    Generation instructions (optional)
                  </Label>
                  <Textarea
                    id="syllabus-source-text"
                    rows={6}
                    value={notes}
                    onChange={(event) => setNotes(event.target.value)}
                    placeholder="Add broad goals, curriculum requirements, or instructions for the next generated subject draft."
                  />
                  <p className="text-xs text-muted-foreground">
                    These instructions are used only when you click Generate Subject Draft.
                    Generating creates and saves a new draft. Use Save Draft Changes only after
                    manually editing the draft below.
                  </p>
                </div>
                <div className="rounded-lg border p-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <Label>Course source files</Label>
                      <p className="mt-1 text-xs text-muted-foreground">
                        Add PDF or TXT material to the selected upload course. The generated
                        subject syllabus uses processed resources from all ordered courses.
                      </p>
                    </div>
                    <Badge variant="secondary">
                      {resourcesQuery.data?.length ?? 0} tutor source
                      {(resourcesQuery.data?.length ?? 0) === 1 ? "" : "s"}
                    </Badge>
                  </div>
                  <form
                    className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center"
                    onSubmit={async (event) => {
                      event.preventDefault();
                      if (!selectedFile) return;
                      try {
                        await uploadMutation.mutateAsync(selectedFile);
                        event.currentTarget.reset();
                      } catch {
                        // React Query exposes the upload error above.
                      }
                    }}
                  >
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept="application/pdf,text/plain,.pdf,.txt"
                      className="sr-only"
                      disabled={uploadMutation.isPending}
                      onChange={(event) => setSelectedFile(event.target.files?.[0] ?? null)}
                    />
                    <Button
                      type="button"
                      variant="outline"
                      disabled={!selectedCourseId || uploadMutation.isPending}
                      onClick={() => fileInputRef.current?.click()}
                    >
                      <UploadCloud className="h-4 w-4" /> Choose File
                    </Button>
                    {selectedFile && (
                      <div className="flex min-w-0 flex-1 items-center gap-2 rounded-lg border bg-muted/30 px-3 py-2">
                        <span className="min-w-0 flex-1 truncate text-sm font-medium">
                          {selectedFile.name}
                        </span>
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          disabled={uploadMutation.isPending}
                          onClick={() => {
                            setSelectedFile(null);
                            if (fileInputRef.current) fileInputRef.current.value = "";
                          }}
                        >
                          <X className="h-4 w-4" /> Clear
                        </Button>
                      </div>
                    )}
                    <Button
                      type="submit"
                      className="gradient-ai text-white"
                      disabled={!selectedFile || uploadMutation.isPending}
                    >
                      {uploadMutation.isPending ? (
                        <LoaderCircle className="h-4 w-4 animate-spin" />
                      ) : (
                        <UploadCloud className="h-4 w-4" />
                      )}
                      {uploadMutation.isPending ? "Uploading..." : "Upload Resource"}
                    </Button>
                  </form>
                  <div className="mt-4">
                    <ResourceProcessingJobs courseId={selectedCourseId} />
                  </div>
                  {resourcesQuery.data && resourcesQuery.data.length > 0 && (
                    <div className="mt-4 grid gap-2 sm:grid-cols-2">
                      {resourcesQuery.data.map((resource) => (
                        <div
                          key={resource.id}
                          className="flex min-w-0 items-center gap-2 rounded-md border bg-muted/30 px-3 py-2 text-xs"
                        >
                          <FileText className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
                          <span className="truncate">{resource.file_name}</span>
                          <Badge variant="secondary" className="ml-auto capitalize">
                            {resource.processing_status}
                          </Badge>
                          <SyllabusResourceDeleteButton
                            resource={resource}
                            lang={lang}
                            isDeleting={
                              deleteResourceMutation.isPending &&
                              deleteResourceMutation.variables === resource.id
                            }
                            onDelete={() => deleteResourceMutation.mutateAsync(resource.id)}
                          />
                        </div>
                      ))}
                    </div>
                  )}
                </div>
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Label htmlFor="syllabus-content">Subject syllabus draft</Label>
                    {hasUnsavedDraftChanges && (
                      <div className="flex items-center gap-2">
                        <Badge variant="secondary">Unsaved changes</Badge>
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          onClick={() => setDraftContent(syllabusQuery.data?.content ?? "")}
                        >
                          Discard changes
                        </Button>
                      </div>
                    )}
                  </div>
                  <Textarea
                    id="syllabus-content"
                    className="min-h-[520px] font-mono text-sm leading-6"
                    value={draftContent}
                    onChange={(event) => setDraftContent(event.target.value)}
                    placeholder="Generate a subject-wide draft from all course materials, then make any final edits here."
                  />
                </div>
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </TutorLayout>
  );
}

function SyllabusResourceDeleteButton({
  resource,
  lang,
  isDeleting,
  onDelete,
}: {
  resource: CourseResource;
  lang: "en" | "ar";
  isDeleting: boolean;
  onDelete: () => Promise<void>;
}) {
  const [open, setOpen] = useState(false);

  return (
    <AlertDialog open={open} onOpenChange={setOpen}>
      <AlertDialogTrigger asChild>
        <Button
          type="button"
          size="icon"
          variant="ghost"
          className="h-7 w-7 shrink-0 text-destructive hover:text-destructive"
          aria-label={
            lang === "ar" ? `حذف ${resource.file_name}` : `Delete ${resource.file_name}`
          }
        >
          <Trash2 className="h-3.5 w-3.5" />
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Delete this resource?</AlertDialogTitle>
          <AlertDialogDescription>
            {lang === "ar"
              ? `سيؤدي هذا إلى إزالة "${resource.file_name}" من الكورس ومن عمليات توليد الخطة المستقبلية.`
              : `This removes "${resource.file_name}" from the course and from future syllabus generation.`}
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel disabled={isDeleting}>Cancel</AlertDialogCancel>
          <AlertDialogAction
            disabled={isDeleting}
            className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
            onClick={async (event) => {
              event.preventDefault();
              try {
                await onDelete();
                setOpen(false);
              } catch {
                // The page-level alert exposes the delete error.
              }
            }}
          >
            {isDeleting ? "Deleting..." : "Delete Resource"}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
