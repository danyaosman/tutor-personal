import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createFileRoute, Link } from "@tanstack/react-router";
import { BarChart3, BookOpen, FileText, HelpCircle, MessageSquare, Search, Users } from "lucide-react";
import { TutorLayout } from "@/components/tutor/TutorLayout";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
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
  getQuizAttempt,
  getTutorAnalyticsOverview,
  getTutorQuizAttempts,
  getWeaknessReport,
  listSubjects,
  reviewQuizAttempt,
  type QuizAttemptResult,
  type WeaknessReport,
} from "@/lib/api";

type TutorAnalyticsSearch = {
  attemptId?: number;
};

export const Route = createFileRoute("/tutor/analytics")({
  validateSearch: (search: Record<string, unknown>): TutorAnalyticsSearch => {
    const rawAttemptId = search.attemptId;
    const attemptId =
      typeof rawAttemptId === "number"
        ? rawAttemptId
        : typeof rawAttemptId === "string"
          ? Number(rawAttemptId)
          : undefined;
    return { attemptId: Number.isFinite(attemptId) ? attemptId : undefined };
  },
  head: () => ({ meta: [{ title: "Analytics - AI Tutor" }] }),
  component: TutorAnalyticsPage,
});

function formatScore(value: number | null) {
  return value === null ? "No attempts" : `${value}%`;
}

function formatDateTime(value: string) {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function TutorAnalyticsPage() {
  const search = Route.useSearch();
  const [selectedAttemptId, setSelectedAttemptId] = useState<number | null>(
    search.attemptId ?? null,
  );
  const [selectedReportId, setSelectedReportId] = useState<number | null>(null);
  const [subjectFilter, setSubjectFilter] = useState<string>("all");
  const [attemptSearchInput, setAttemptSearchInput] = useState("");
  const [attemptSearch, setAttemptSearch] = useState("");
  const [attemptPage, setAttemptPage] = useState(1);
  const subjectsQuery = useQuery({
    queryKey: ["subjects"],
    queryFn: listSubjects,
  });
  const analyticsQuery = useQuery({
    queryKey: ["analytics", "tutor", "overview", subjectFilter],
    queryFn: () =>
      getTutorAnalyticsOverview(subjectFilter === "all" ? undefined : Number(subjectFilter)),
  });
  const attemptQuery = useQuery({
    queryKey: ["quiz-attempt", selectedAttemptId],
    queryFn: () => getQuizAttempt(selectedAttemptId ?? 0),
    enabled: selectedAttemptId !== null,
  });
  const attemptQueueQuery = useQuery({
    queryKey: ["analytics", "tutor", "attempts", subjectFilter, attemptSearch, attemptPage],
    queryFn: () =>
      getTutorQuizAttempts({
        subjectId: subjectFilter === "all" ? undefined : Number(subjectFilter),
        search: attemptSearch,
        page: attemptPage,
      }),
  });
  const reportQuery = useQuery({
    queryKey: ["weakness-report", selectedReportId],
    queryFn: () => getWeaknessReport(selectedReportId ?? 0),
    enabled: selectedReportId !== null,
  });
  const data = analyticsQuery.data;
  const recentAttempts = attemptQueueQuery.data?.results ?? [];
  const recentReports = data?.recent_reports.slice(0, 3) ?? [];

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      setAttemptSearch(attemptSearchInput);
      setAttemptPage(1);
    }, 300);
    return () => window.clearTimeout(timeoutId);
  }, [attemptSearchInput]);

  useEffect(() => {
    setAttemptPage(1);
  }, [subjectFilter]);

  useEffect(() => {
    if (search.attemptId) setSelectedAttemptId(search.attemptId);
  }, [search.attemptId]);

  return (
    <TutorLayout
      title="Analytics"
      subtitle="A live overview of your courses, learner activity, and generated weakness reports."
    >
      <Card className="shadow-soft mb-4">
        <CardContent className="flex flex-col gap-4 p-5 md:flex-row md:items-end md:justify-between">
          <div className="space-y-1.5">
            <div className="text-sm font-semibold text-muted-foreground">Subject filter</div>
            <p className="text-sm text-muted-foreground">
              Choose one subject to show only its course analytics, or keep the full teacher view.
            </p>
          </div>
          <div className="w-full md:w-72">
            <Label className="sr-only" htmlFor="analytics-subject-filter">
              Subject filter
            </Label>
            <Select value={subjectFilter} onValueChange={setSubjectFilter}>
              <SelectTrigger id="analytics-subject-filter">
                <SelectValue placeholder="All subjects" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All subjects</SelectItem>
                {subjectsQuery.data?.map((subject) => (
                  <SelectItem key={subject.id} value={String(subject.id)}>
                    Grade {subject.grade_level} - {subject.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </CardContent>
      </Card>

      {subjectsQuery.error && (
        <Alert variant="destructive">
          <AlertDescription>{subjectsQuery.error.message}</AlertDescription>
        </Alert>
      )}

      {analyticsQuery.isPending && (
        <Card className="border-dashed p-8 text-center text-sm text-muted-foreground">
          Loading analytics...
        </Card>
      )}

      {analyticsQuery.error && (
        <Alert variant="destructive">
          <AlertDescription>{analyticsQuery.error.message}</AlertDescription>
        </Alert>
      )}

      {attemptQueueQuery.error && (
        <Alert variant="destructive">
          <AlertDescription>{attemptQueueQuery.error.message}</AlertDescription>
        </Alert>
      )}

      {data && (
        <div className="space-y-5">
          {data.subject && (
            <Card className="border-primary/20 bg-primary/5 shadow-soft">
              <CardContent className="flex flex-col gap-2 p-5 md:flex-row md:items-center md:justify-between">
                <div>
                  <div className="text-xs font-semibold uppercase tracking-wide text-primary">
                    Subject scope
                  </div>
                  <h3 className="text-lg font-bold">
                    Grade {data.subject.grade_level} - {data.subject.name}
                  </h3>
                </div>
                <Badge variant="secondary" className="w-fit bg-primary/10 text-primary">
                  Filtered analytics
                </Badge>
              </CardContent>
            </Card>
          )}

          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <MetricCard icon={BookOpen} label="Courses" value={String(data.summary.course_count)} />
            <MetricCard icon={Users} label="Students" value={String(data.summary.student_count)} />
            <MetricCard
              icon={HelpCircle}
              label="Quiz Attempts"
              value={String(data.summary.quiz_attempt_count)}
            />
            <MetricCard
              icon={BarChart3}
              label="Average Score"
              value={formatScore(data.summary.average_score)}
            />
            <MetricCard
              icon={FileText}
              label="Weak Topics"
              value={String(data.summary.weak_topic_count)}
            />
            <MetricCard
              icon={MessageSquare}
              label="Student Messages"
              value={String(data.summary.student_chat_message_count)}
            />
            <MetricCard label="Resources" value={String(data.summary.resource_count)} />
            <MetricCard label="Flashcard Sets" value={String(data.summary.flashcard_set_count)} />
            <MetricCard
              icon={FileText}
              label="Free Text Answers"
              value={String(data.summary.free_text_answer_count)}
            />
            <MetricCard
              icon={HelpCircle}
              label="Teacher Reviews"
              value={String(data.summary.teacher_review_count)}
            />
          </div>

          <Card className="shadow-soft">
            <CardHeader>
              <CardTitle>Course Activity</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {data.course_activity.length === 0 && (
                <div className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground">
                  Create a course to start collecting analytics.
                </div>
              )}
              {data.course_activity.map((course) => (
                <div
                  key={course.id}
                  className="grid gap-3 rounded-lg border p-4 md:grid-cols-[minmax(0,1fr)_repeat(4,120px)_auto] md:items-center"
                >
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="truncate text-sm font-semibold">{course.title}</h3>
                      <Badge variant="secondary">{course.status}</Badge>
                    </div>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {course.student_count} students enrolled
                    </p>
                  </div>
                  <MiniStat label="Quizzes" value={String(course.quiz_count)} />
                  <MiniStat label="Attempts" value={String(course.attempt_count)} />
                  <MiniStat label="Average" value={formatScore(course.average_score)} />
                  <MiniStat label="Weak Topics" value={String(course.weak_topic_count)} />
                  <Button asChild size="sm" variant="outline">
                    <Link to="/tutor/courses/$courseId" params={{ courseId: String(course.id) }}>
                      Open
                    </Link>
                  </Button>
                </div>
              ))}
            </CardContent>
          </Card>

          <div className="grid gap-5 xl:grid-cols-2">
            <Card className="shadow-soft">
              <CardHeader>
                <CardTitle>Latest Attempt Review Queue</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="relative">
                  <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                  <Input
                    value={attemptSearchInput}
                    onChange={(event) => setAttemptSearchInput(event.target.value)}
                    placeholder="Search student, email, course, or quiz"
                    className="pl-9"
                  />
                </div>
                {attemptQueueQuery.isPending && (
                  <p className="text-sm text-muted-foreground">Loading attempts...</p>
                )}
                {!attemptQueueQuery.isPending && recentAttempts.length === 0 && (
                  <p className="text-sm text-muted-foreground">No quiz attempts yet.</p>
                )}
                {recentAttempts.map((attempt) => (
                  <button
                    key={attempt.id}
                    type="button"
                    onClick={() => setSelectedAttemptId(attempt.id)}
                    className="w-full rounded-lg border p-3 text-left transition hover:border-primary/50 hover:bg-accent"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold">{attempt.student_name}</p>
                        <p className="text-xs text-muted-foreground">
                          {attempt.course_title} - {attempt.quiz_title}
                        </p>
                      </div>
                      <Badge variant="secondary">{attempt.score}%</Badge>
                    </div>
                    <p className="mt-2 text-xs text-muted-foreground">
                      {attempt.student_email || "No email"} · {formatDateTime(attempt.attempted_at)}
                    </p>
                  </button>
                ))}
                {(attemptQueueQuery.data?.count ?? 0) > 0 && (
                  <div className="flex items-center justify-between gap-3 pt-2">
                    <p className="text-xs text-muted-foreground">
                      Page {attemptPage} · {attemptQueueQuery.data?.count ?? 0} latest attempts
                    </p>
                    <div className="flex gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        disabled={!attemptQueueQuery.data?.previous}
                        onClick={() => setAttemptPage((page) => Math.max(1, page - 1))}
                      >
                        Previous
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        disabled={!attemptQueueQuery.data?.next}
                        onClick={() => setAttemptPage((page) => page + 1)}
                      >
                        Next
                      </Button>
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>

            <Card className="shadow-soft">
              <CardHeader>
                <CardTitle>Recent Weakness Reports</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {recentReports.length === 0 && (
                  <p className="text-sm text-muted-foreground">
                    No weakness reports generated yet.
                  </p>
                )}
                {recentReports.map((report) => (
                  <button
                    key={report.id}
                    type="button"
                    onClick={() => setSelectedReportId(report.id)}
                    className="w-full rounded-lg border p-3 text-left transition hover:border-primary/50 hover:bg-accent"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold">{report.student_name}</p>
                        <p className="text-xs text-muted-foreground">{report.course_title}</p>
                      </div>
                      <Badge variant="secondary">{report.weak_topic_count} weak topics</Badge>
                    </div>
                    <p className="mt-2 text-xs text-muted-foreground">
                      {formatDateTime(report.generated_at)}
                    </p>
                  </button>
                ))}
              </CardContent>
            </Card>
          </div>

          <QuizAttemptDialog
            open={selectedAttemptId !== null}
            onOpenChange={(open) => {
              if (!open) setSelectedAttemptId(null);
            }}
            attempt={attemptQuery.data}
            isLoading={attemptQuery.isPending}
            error={attemptQuery.error}
          />
          <WeaknessReportDialog
            open={selectedReportId !== null}
            onOpenChange={(open) => {
              if (!open) setSelectedReportId(null);
            }}
            report={reportQuery.data}
            isLoading={reportQuery.isPending}
            error={reportQuery.error}
          />
        </div>
      )}
    </TutorLayout>
  );
}

function MetricCard({
  icon: Icon,
  label,
  value,
}: {
  icon?: typeof BookOpen;
  label: string;
  value: string;
}) {
  return (
    <Card className="shadow-soft">
      <CardContent className="flex items-center gap-3 p-4">
        {Icon && (
          <div className="grid h-10 w-10 place-items-center rounded-lg bg-primary/10 text-primary">
            <Icon className="h-5 w-5" />
          </div>
        )}
        <div>
          <div className="text-xs text-muted-foreground">{label}</div>
          <div className="text-xl font-bold">{value}</div>
        </div>
      </CardContent>
    </Card>
  );
}

function MiniStat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div className="text-xs text-muted-foreground">{label}</div>
      <div className="text-sm font-semibold">{value}</div>
    </div>
  );
}

function QuizAttemptDialog({
  open,
  onOpenChange,
  attempt,
  isLoading,
  error,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  attempt?: QuizAttemptResult;
  isLoading: boolean;
  error: Error | null;
}) {
  const queryClient = useQueryClient();
  const [drafts, setDrafts] = useState<
    Record<number, { teacher_score: string; teacher_feedback: string }>
  >({});

  useEffect(() => {
    if (!attempt) {
      setDrafts({});
      return;
    }

    const nextDrafts: Record<number, { teacher_score: string; teacher_feedback: string }> = {};
    attempt.answers.forEach((answer) => {
      nextDrafts[answer.id] = {
        teacher_score:
          answer.teacher_score !== null
            ? String(answer.teacher_score)
            : answer.ai_score !== null
              ? String(answer.ai_score)
              : "",
        teacher_feedback: answer.teacher_feedback || answer.ai_feedback || "",
      };
    });
    setDrafts(nextDrafts);
  }, [attempt]);

  const reviewMutation = useMutation({
    mutationFn: () => {
      if (!attempt) {
        throw new Error("No attempt selected.");
      }

      return reviewQuizAttempt(attempt.id, {
        answers: attempt.answers
          .filter((answer) => answer.question.question_type === "free_text")
          .map((answer) => {
            const draft = drafts[answer.id] ?? { teacher_score: "", teacher_feedback: "" };
            return {
              answer_id: answer.id,
              teacher_score: draft.teacher_score.trim() === "" ? null : Number(draft.teacher_score),
              teacher_feedback: draft.teacher_feedback,
            };
          }),
      });
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["analytics", "tutor", "overview"] });
      await queryClient.invalidateQueries({ queryKey: ["analytics", "tutor", "attempts"] });
      if (attempt) {
        await queryClient.invalidateQueries({ queryKey: ["quiz-attempt", attempt.id] });
      }
    },
  });
  const isLatestAttempt = attempt?.is_latest_attempt ?? false;

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[88vh] max-w-4xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Quiz Attempt</DialogTitle>
        </DialogHeader>

        {isLoading && <p className="text-sm text-muted-foreground">Loading attempt...</p>}
        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error.message}</AlertDescription>
          </Alert>
        )}

        {attempt && (
          <div className="space-y-4">
            <div className="rounded-lg border bg-muted/30 p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="text-sm font-semibold">{attempt.student_name}</p>
                  <p className="text-xs text-muted-foreground">
                    {attempt.course_title} - {attempt.quiz_title} -{" "}
                    {formatDateTime(attempt.attempted_at)}
                  </p>
                </div>
                <Badge variant="secondary">{attempt.score}%</Badge>
              </div>
            </div>

            {!isLatestAttempt && (
              <Alert>
                <AlertDescription>
                  This is not the latest attempt for this student and quiz. Phase 3 review is only
                  allowed on the latest attempt.
                </AlertDescription>
              </Alert>
            )}

            {attempt.answers.map((answer, index) => {
              const selectedChoice = answer.question.options.find(
                (option) => option.key === answer.selected_option,
              );
              const correctChoice = answer.question.options.find(
                (option) => option.key === answer.question.correct_option,
              );
              const draft = drafts[answer.id] ?? {
                teacher_score: "",
                teacher_feedback: "",
              };

              return (
                <div key={answer.question.id} className="rounded-lg border p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <h3 className="text-sm font-semibold">
                      {index + 1}. {answer.question.question_text}
                    </h3>
                    {answer.question.question_type === "free_text" ? (
                      <Badge variant="secondary">
                        {answer.score !== null ? `${answer.score}%` : "Not graded"}
                      </Badge>
                    ) : (
                      <Badge variant={answer.is_correct ? "secondary" : "destructive"}>
                        {answer.is_correct ? "Correct" : "Incorrect"}
                      </Badge>
                    )}
                  </div>
                  {answer.question.question_type === "free_text" ? (
                    <div className="mt-3 space-y-3">
                      <ChoiceBox
                        label="Student answer"
                        value={answer.written_answer || "Not answered"}
                      />
                      <div className="grid gap-3 sm:grid-cols-2">
                        <ChoiceBox
                          label="AI score"
                          value={answer.ai_score !== null ? `${answer.ai_score}%` : "-"}
                        />
                        <ChoiceBox
                          label="Teacher score"
                          value={answer.teacher_score !== null ? `${answer.teacher_score}%` : "-"}
                        />
                      </div>
                      <div className="grid gap-3 sm:grid-cols-2">
                        <div>
                          <div className="mb-1 text-xs font-semibold text-muted-foreground">
                            Review score
                          </div>
                          <Input
                            type="number"
                            min={0}
                            max={100}
                            value={draft.teacher_score}
                            onChange={(event) =>
                              setDrafts((current) => ({
                                ...current,
                                [answer.id]: {
                                  ...current[answer.id],
                                  teacher_score: event.target.value,
                                  teacher_feedback: current[answer.id]?.teacher_feedback ?? "",
                                },
                              }))
                            }
                          />
                        </div>
                        <div>
                          <div className="mb-1 text-xs font-semibold text-muted-foreground">
                            Review feedback
                          </div>
                          <Textarea
                            value={draft.teacher_feedback}
                            onChange={(event) =>
                              setDrafts((current) => ({
                                ...current,
                                [answer.id]: {
                                  ...current[answer.id],
                                  teacher_score: current[answer.id]?.teacher_score ?? "",
                                  teacher_feedback: event.target.value,
                                },
                              }))
                            }
                            className="min-h-24"
                            placeholder="Add teacher feedback..."
                          />
                        </div>
                      </div>
                      {answer.teacher_feedback || answer.ai_feedback ? (
                        <p className="text-sm text-muted-foreground">
                          {answer.teacher_feedback || answer.ai_feedback}
                        </p>
                      ) : null}
                    </div>
                  ) : (
                    <>
                      <div className="mt-3 grid gap-3 sm:grid-cols-2">
                        <ChoiceBox
                          label="Selected Choice"
                          value={
                            answer.selected_option
                              ? `${answer.selected_option} - ${selectedChoice?.text ?? ""}`
                              : "Not answered"
                          }
                        />
                        <ChoiceBox
                          label="Correct Choice"
                          value={`${answer.question.correct_option} - ${correctChoice?.text ?? ""}`}
                        />
                      </div>
                      {answer.question.explanation && (
                        <p className="mt-3 text-sm text-muted-foreground">
                          {answer.question.explanation}
                        </p>
                      )}
                    </>
                  )}
                </div>
              );
            })}

            {attempt.answers.some((answer) => answer.question.question_type === "free_text") && (
              <div className="space-y-3">
                {reviewMutation.error && (
                  <Alert variant="destructive">
                    <AlertDescription>{reviewMutation.error.message}</AlertDescription>
                  </Alert>
                )}
                <div className="flex justify-end">
                  <Button
                    onClick={() => reviewMutation.mutate()}
                    disabled={!isLatestAttempt || reviewMutation.isPending}
                    className="gradient-ai text-white"
                  >
                    {reviewMutation.isPending ? "Saving..." : "Save Review"}
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

function ChoiceBox({
  label,
  value,
  tone = "neutral",
}: {
  label: string;
  value: string;
  tone?: "neutral" | "wrong" | "correct";
}) {
  const toneClasses = {
    neutral: "border-transparent bg-muted/40 text-foreground",
    wrong: "border-red-200 bg-red-50 text-red-950",
    correct: "border-emerald-200 bg-emerald-50 text-emerald-950",
  };
  const labelClasses = {
    neutral: "text-muted-foreground",
    wrong: "text-red-700",
    correct: "text-emerald-700",
  };

  return (
    <div className={`rounded-lg border p-3 ${toneClasses[tone]}`}>
      <div className={`text-xs font-semibold ${labelClasses[tone]}`}>{label}</div>
      <div className="mt-1 text-sm font-medium">{value}</div>
    </div>
  );
}

function WeaknessReportDialog({
  open,
  onOpenChange,
  report,
  isLoading,
  error,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  report?: WeaknessReport;
  isLoading: boolean;
  error: Error | null;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[88vh] max-w-4xl overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Weakness Report</DialogTitle>
        </DialogHeader>

        {isLoading && <p className="text-sm text-muted-foreground">Loading report...</p>}
        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error.message}</AlertDescription>
          </Alert>
        )}

        {report && (
          <div className="space-y-4">
            <div className="rounded-lg border bg-muted/30 p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="text-sm font-semibold">{report.student_name}</p>
                  <p className="text-xs text-muted-foreground">
                    {report.course_title} - {formatDateTime(report.generated_at)}
                  </p>
                </div>
                <Badge variant="secondary">
                  {report.weak_topics.length} weak topic
                  {report.weak_topics.length === 1 ? "" : "s"}
                </Badge>
              </div>
              <p className="mt-3 text-sm leading-6">{report.weakness_summary}</p>
            </div>

            {report.weak_topics.length === 0 && (
              <div className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground">
                No weak questions were detected for this report.
              </div>
            )}

            {report.weak_topics.map((topic) => {
              const selectedChoices =
                topic.selected_choices.length > 0
                  ? topic.selected_choices
                  : topic.selected_options.map((option) => ({ key: option, text: "" }));

              return (
                <div key={topic.question_id} className="rounded-lg border p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Badge variant="secondary">{topic.quiz_title}</Badge>
                    <span className="text-xs font-medium text-muted-foreground">
                      Missed {topic.miss_count} time{topic.miss_count === 1 ? "" : "s"}
                    </span>
                  </div>
                  <h3 className="mt-3 text-sm font-semibold">{topic.topic}</h3>
                  <div className="mt-3 grid gap-3 sm:grid-cols-2">
                    <ChoiceBox
                      label="Selected Choice"
                      value={
                        selectedChoices.length > 0
                          ? selectedChoices
                              .map((choice) =>
                                choice.text ? `${choice.key} - ${choice.text}` : choice.key,
                              )
                              .join(", ")
                          : "Not answered"
                      }
                      tone="wrong"
                    />
                    <ChoiceBox
                      label="Correct Choice"
                      value={`${topic.correct_option}${
                        topic.correct_choice ? ` - ${topic.correct_choice}` : ""
                      }`}
                      tone="correct"
                    />
                  </div>
                  {topic.explanation && (
                    <p className="mt-3 text-sm text-muted-foreground">{topic.explanation}</p>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
