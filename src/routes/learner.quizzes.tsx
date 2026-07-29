import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createFileRoute, Link } from "@tanstack/react-router";
import { useEffect, useState } from "react";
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
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Textarea } from "@/components/ui/textarea";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  deleteQuiz,
  getQuiz,
  getQuizAttempt,
  listEnrolledCourses,
  listQuizzes,
  submitQuizAttempt,
  type QuizAttemptResult,
  type QuizDetail,
} from "@/lib/api";
import { CheckCircle2, Eye, Loader2, Play, RotateCcw, Trash2, XCircle } from "lucide-react";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useEduLang } from "@/lib/edumindUi";

export const Route = createFileRoute("/learner/quizzes")({
  head: () => ({ meta: [{ title: "Quizzes - AI Tutor" }] }),
  component: LearnerQuizzes,
});

function learnerFriendlyFeedback(value: string) {
  return value
    .replace(/^the student correctly identified that\s+/i, "You got this right: ")
    .replace(/^the student correctly (explained|stated|noted)\s+/i, "You $1 ")
    .replace(/\bthe student's\b/gi, "your")
    .replace(/\bthe student\b/gi, "you")
    .replace(/,?\s+but (missed|did not mention)\s+/i, "; just add ");
}

function LearnerQuizzes() {
  const queryClient = useQueryClient();
  const { lang } = useEduLang();
  const [activeQuizId, setActiveQuizId] = useState<number | null>(null);
  const [previousAttemptId, setPreviousAttemptId] = useState<number | null>(null);
  const [selectedCourseId, setSelectedCourseId] = useState("all");
  const [quizToDelete, setQuizToDelete] = useState<{ id: number; title: string } | null>(null);
  const [answers, setAnswers] = useState<Record<number, string>>({});
  const [result, setResult] = useState<QuizAttemptResult | null>(null);

  const coursesQuery = useQuery({
    queryKey: ["learner-enrolled-courses"],
    queryFn: listEnrolledCourses,
  });

  const quizzesQuery = useQuery({
    queryKey: ["learner-quizzes"],
    queryFn: listQuizzes,
  });

  const quizDetailQuery = useQuery({
    queryKey: ["learner-quiz-detail", activeQuizId],
    queryFn: () => getQuiz(activeQuizId ?? 0),
    enabled: Boolean(activeQuizId),
  });

  const previousAttemptQuery = useQuery({
    queryKey: ["quiz-attempt", previousAttemptId],
    queryFn: () => getQuizAttempt(previousAttemptId ?? 0),
    enabled: previousAttemptId !== null,
  });

  const submitMutation = useMutation({
    mutationFn: (quiz: QuizDetail) =>
      submitQuizAttempt(
        quiz.id,
        quiz.questions.map((question) => {
          const response = answers[question.id] ?? "";
          return question.question_type === "free_text"
            ? {
                question_id: question.id,
                written_answer: response,
              }
            : {
                question_id: question.id,
                selected_option: response,
              };
        }),
        lang,
      ),
    onSuccess: async (attempt) => {
      setResult(attempt);
      await queryClient.invalidateQueries({ queryKey: ["learner-quizzes"] });
    },
  });

  const deleteQuizMutation = useMutation({
    mutationFn: deleteQuiz,
    onSuccess: async (_result, quizId) => {
      setQuizToDelete(null);
      if (activeQuizId === quizId) setActiveQuizId(null);
      setPreviousAttemptId(null);
      await queryClient.invalidateQueries({ queryKey: ["learner-quizzes"] });
      await queryClient.invalidateQueries({ queryKey: ["analytics", "learner"] });
    },
    onError: async () => {
      await queryClient.invalidateQueries({ queryKey: ["learner-quizzes"] });
    },
  });

  useEffect(() => {
    setAnswers({});
    setResult(null);
  }, [activeQuizId]);

  const activeQuiz = quizDetailQuery.data;
  const answeredCount = activeQuiz?.questions.filter((question) => answers[question.id]).length ?? 0;
  const canSubmit = Boolean(activeQuiz) && answeredCount === activeQuiz!.questions.length;
  const filteredQuizzes =
    quizzesQuery.data?.filter(
      (quiz) => selectedCourseId === "all" || quiz.course_id === Number(selectedCourseId),
    ) ?? [];

  return (
    <LearnerLayout
      title="Quizzes"
      subtitle="Take practice quizzes generated from your enrolled course PDFs."
      actions={
        <Button asChild variant="outline">
          <Link to="/learner/courses">Generate from a Course</Link>
        </Button>
      }
    >
      {(quizzesQuery.data?.length ?? 0) > 0 && (
        <div className="flex justify-end mb-5">
          <Select value={selectedCourseId} onValueChange={setSelectedCourseId}>
            <SelectTrigger className="w-full sm:w-[280px]">
              <SelectValue placeholder="Filter by course" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All enrolled courses</SelectItem>
              {coursesQuery.data?.map((course) => (
                <SelectItem key={course.id} value={String(course.id)}>
                  {course.title}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      )}

      {quizzesQuery.isPending && (
        <Card className="border-dashed p-8 text-center text-sm text-muted-foreground">
          Loading quizzes...
        </Card>
      )}

      {quizzesQuery.error && (
        <Alert variant="destructive">
          <AlertDescription>{quizzesQuery.error.message}</AlertDescription>
        </Alert>
      )}
      {quizzesQuery.data?.length === 0 && (
        <Card className="border-dashed p-10 text-center shadow-soft">
          <h3 className="font-semibold">No quizzes yet</h3>
          <p className="mt-1 text-sm text-muted-foreground">
            Open an enrolled course and generate a quiz from its processed resources.
          </p>
          <Button asChild className="mt-4 gradient-ai text-white">
            <Link to="/learner/courses">Open Courses</Link>
          </Button>
        </Card>
      )}

      {(quizzesQuery.data?.length ?? 0) > 0 && filteredQuizzes.length === 0 && (
        <Card className="border-dashed p-8 text-center text-sm text-muted-foreground">
          No quizzes match this course filter.
        </Card>
      )}

      {filteredQuizzes.length > 0 && (
        <Card className="shadow-soft">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Quiz</TableHead>
                <TableHead>Course</TableHead>
                <TableHead className="text-right">Questions</TableHead>
                <TableHead className="text-right">Best Score</TableHead>
                <TableHead className="text-right">Attempts</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {filteredQuizzes.map((quiz) => {
                const completed = quiz.attempt_count > 0;

                return (
                  <TableRow key={quiz.id}>
                    <TableCell className="font-semibold">{quiz.title}</TableCell>
                    <TableCell className="text-muted-foreground">{quiz.course_title}</TableCell>
                    <TableCell className="text-right">{quiz.question_count}</TableCell>
                    <TableCell className="text-right">
                      {quiz.best_score !== null ? `${quiz.best_score}%` : "-"}
                    </TableCell>
                    <TableCell className="text-right">{quiz.attempt_count}</TableCell>
                    <TableCell>
                      <Badge
                        variant="secondary"
                        className={
                          completed
                            ? "bg-emerald-500/10 text-emerald-600"
                            : "bg-blue-500/10 text-blue-600"
                        }
                      >
                        {completed ? "Completed" : "Ready"}
                      </Badge>
                    </TableCell>
                    <TableCell className="text-right">
                      <div className="flex flex-wrap justify-end gap-2">
                        {quiz.latest_attempt_id !== null && (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => setPreviousAttemptId(quiz.latest_attempt_id)}
                          >
                            <Eye className="h-3.5 w-3.5" /> View Previous
                          </Button>
                        )}
                        <Button
                          size="sm"
                          className="gradient-ai text-white shadow-glow"
                          onClick={() => setActiveQuizId(quiz.id)}
                        >
                          {completed ? (
                            <RotateCcw className="h-3.5 w-3.5" />
                          ) : (
                            <Play className="h-3.5 w-3.5" />
                          )}
                          {completed ? "Retake" : "Start"}
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          className="text-destructive hover:text-destructive"
                          disabled={deleteQuizMutation.isPending}
                          onClick={() => {
                            deleteQuizMutation.reset();
                            setQuizToDelete({ id: quiz.id, title: quiz.title });
                          }}
                        >
                          <Trash2 className="h-3.5 w-3.5" /> Delete
                        </Button>
                      </div>
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </Card>
      )}

      <AlertDialog
        open={quizToDelete !== null}
        onOpenChange={(open) => {
          if (!open && !deleteQuizMutation.isPending) {
            setQuizToDelete(null);
            deleteQuizMutation.reset();
          }
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete this quiz?</AlertDialogTitle>
            <AlertDialogDescription>
              {quizToDelete
                ? lang === "ar"
                  ? `هل تريد حذف "${quizToDelete.title}" وكل محاولاته التدريبية؟`
                  : `Delete "${quizToDelete.title}" and all of its practice attempts?`
                : ""}
            </AlertDialogDescription>
          </AlertDialogHeader>
          {deleteQuizMutation.error && (
            <Alert variant="destructive">
              <AlertDescription>We could not delete this quiz. Please try again.</AlertDescription>
            </Alert>
          )}
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deleteQuizMutation.isPending}>Cancel</AlertDialogCancel>
            <AlertDialogAction
              disabled={deleteQuizMutation.isPending || quizToDelete === null}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
              onClick={async (event) => {
                event.preventDefault();
                if (!quizToDelete) return;
                try {
                  await deleteQuizMutation.mutateAsync(quizToDelete.id);
                } catch {
                  // Keep the dialog open and show the friendly error above.
                }
              }}
            >
              {deleteQuizMutation.isPending ? "Deleting..." : "Delete Quiz"}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <Dialog
        open={Boolean(activeQuizId)}
        onOpenChange={(open) => {
          if (!open) setActiveQuizId(null);
        }}
      >
        <DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto">
          <DialogHeader>
            <DialogTitle>{activeQuiz?.title ?? "Quiz"}</DialogTitle>
          </DialogHeader>

          {quizDetailQuery.isPending && (
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" /> Loading questions...
            </div>
          )}

          {quizDetailQuery.error && (
            <Alert variant="destructive">
              <AlertDescription>{quizDetailQuery.error.message}</AlertDescription>
            </Alert>
          )}

          {submitMutation.error && (
            <Alert variant="destructive">
              <AlertDescription>{submitMutation.error.message}</AlertDescription>
            </Alert>
          )}

          {activeQuiz && !result && (
            <div className="space-y-5">
              <div className="text-sm text-muted-foreground">
                {lang === "ar"
                  ? `تمت الإجابة عن ${answeredCount} من ${activeQuiz.questions.length}`
                  : `${answeredCount} of ${activeQuiz.questions.length} answered`}
              </div>

              {activeQuiz.questions.map((question, index) => (
                <div key={question.id} className="rounded-xl border p-4">
                  <div className="text-xs font-semibold text-muted-foreground">
                    Question {index + 1}
                  </div>
                  <div className="mt-1 font-semibold">{question.question_text}</div>
                  {question.question_type === "free_text" ? (
                    <div className="mt-4 space-y-2">
                      <Label htmlFor={`q-${question.id}`} className="text-sm font-medium">
                        Write your answer
                      </Label>
                      <Textarea
                        id={`q-${question.id}`}
                        value={answers[question.id] ?? ""}
                        onChange={(event) =>
                          setAnswers((current) => ({ ...current, [question.id]: event.target.value }))
                        }
                        placeholder="Type your answer here..."
                        className="min-h-32"
                      />
                    </div>
                  ) : (
                    <RadioGroup
                      value={answers[question.id]}
                      onValueChange={(value) =>
                        setAnswers((current) => ({ ...current, [question.id]: value }))
                      }
                      className="mt-4 space-y-2"
                    >
                      {question.options.map((option) => {
                        const id = `q-${question.id}-${option.key}`;

                        return (
                          <div key={option.key} className="flex items-center gap-2">
                            <RadioGroupItem value={option.key} id={id} />
                            <Label htmlFor={id} className="text-sm leading-relaxed">
                              <span className="font-semibold">{option.key}.</span> {option.text}
                            </Label>
                          </div>
                        );
                      })}
                    </RadioGroup>
                  )}
                </div>
              ))}
            </div>
          )}

          {result && (
            <div className="space-y-5">
              <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-5">
                <div className="text-sm font-semibold text-emerald-700">Quiz submitted</div>
                <div className="mt-1 text-3xl font-bold text-emerald-700">{result.score}%</div>
              </div>

              {result.answers.map((answer, index) => (
                <div key={answer.question.id} className="rounded-xl border p-4">
                  <div className="flex items-start gap-2">
                    {answer.question.question_type === "free_text" ? (
                      <Badge variant="secondary" className="mt-0.5">
                        {answer.score ?? 0}%
                      </Badge>
                    ) : answer.is_correct ? (
                      <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
                    ) : (
                      <XCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
                    )}
                    <div>
                      <div className="text-xs font-semibold text-muted-foreground">
                        Question {index + 1}
                      </div>
                      <div className="mt-1 font-semibold">{answer.question.question_text}</div>
                      {answer.question.question_type === "free_text" ? (
                        <div className="mt-3 space-y-2">
                          <div className="text-sm">
                            Your answer:{" "}
                            <span className="font-semibold">
                              {answer.written_answer || "No answer"}
                            </span>
                          </div>
                          <div className="text-sm">
                            AI score:{" "}
                            <span className="font-semibold">
                              {answer.ai_score !== null ? `${answer.ai_score}%` : "-"}
                            </span>
                          </div>
                          <div className="text-sm">
                            Teacher score:{" "}
                            <span className="font-semibold">
                              {answer.teacher_score !== null ? `${answer.teacher_score}%` : "-"}
                            </span>
                          </div>
                          {answer.teacher_feedback ? (
                            <p className="text-sm text-muted-foreground">{answer.teacher_feedback}</p>
                          ) : answer.ai_feedback ? (
                            <p className="text-sm text-muted-foreground">
                              {learnerFriendlyFeedback(answer.ai_feedback)}
                            </p>
                          ) : null}
                          {answer.question.expected_answer && (
                            <details className="rounded-lg bg-muted/40 px-3 py-2 text-sm">
                              <summary className="cursor-pointer font-medium">
                                See a sample answer
                              </summary>
                              <p className="mt-2 text-muted-foreground">
                                {answer.question.expected_answer}
                              </p>
                            </details>
                          )}
                        </div>
                      ) : (
                        <>
                          <div className="mt-3 text-sm">
                            Your answer:{" "}
                            <span className="font-semibold">
                              {answer.selected_option || "No answer"}
                            </span>
                          </div>
                          <div className="text-sm">
                            Correct answer:{" "}
                            <span className="font-semibold">{answer.question.correct_option}</span>
                          </div>
                          <p className="mt-2 text-sm text-muted-foreground">
                            {answer.question.explanation}
                          </p>
                        </>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}

          <DialogFooter>
            <Button variant="outline" onClick={() => setActiveQuizId(null)}>
              Close
            </Button>
            {activeQuiz && !result && (
              <Button
                disabled={!canSubmit || submitMutation.isPending}
                className="gradient-ai text-white"
                onClick={() => submitMutation.mutate(activeQuiz)}
              >
                {submitMutation.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                Submit Quiz
              </Button>
            )}
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog
        open={previousAttemptId !== null}
        onOpenChange={(open) => {
          if (!open) setPreviousAttemptId(null);
        }}
      >
        <DialogContent className="max-h-[90vh] max-w-3xl overflow-y-auto">
          <DialogHeader>
            <DialogTitle>Previous Attempt</DialogTitle>
          </DialogHeader>

          {previousAttemptQuery.isPending && (
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" /> Loading attempt...
            </div>
          )}

          {previousAttemptQuery.error && (
            <Alert variant="destructive">
              <AlertDescription>{previousAttemptQuery.error.message}</AlertDescription>
            </Alert>
          )}

          {previousAttemptQuery.data && (
            <div className="space-y-5">
              <div className="rounded-xl border bg-muted/30 p-5">
                <div className="text-sm font-semibold">{previousAttemptQuery.data.quiz_title}</div>
                <div className="mt-1 text-xs text-muted-foreground">
                  {previousAttemptQuery.data.course_title}
                </div>
                <div className="mt-3 text-3xl font-bold">{previousAttemptQuery.data.score}%</div>
              </div>

              {previousAttemptQuery.data.answers.map((answer, index) => {
                const selectedChoice = answer.question.options.find(
                  (option) => option.key === answer.selected_option,
                );
                const correctChoice = answer.question.options.find(
                  (option) => option.key === answer.question.correct_option,
                );

                return (
                  <div key={answer.question.id} className="rounded-xl border p-4">
                    <div className="flex items-start gap-2">
                      {answer.question.question_type === "free_text" ? (
                        <Badge variant="secondary" className="mt-0.5">
                          {answer.score ?? 0}%
                        </Badge>
                      ) : answer.is_correct ? (
                        <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
                      ) : (
                        <XCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
                      )}
                      <div className="min-w-0 flex-1">
                        <div className="text-xs font-semibold text-muted-foreground">
                          Question {index + 1}
                        </div>
                        <div className="mt-1 font-semibold">{answer.question.question_text}</div>
                        {answer.question.question_type === "free_text" ? (
                          <div className="mt-3 space-y-3">
                            <AnswerBox
                              label="Your answer"
                              value={answer.written_answer || "No answer"}
                            />
                            <div className="grid gap-3 sm:grid-cols-2">
                              <AnswerBox
                                label="AI score"
                                value={answer.ai_score !== null ? `${answer.ai_score}%` : "-"}
                              />
                              <AnswerBox
                                label="Teacher score"
                                value={
                                  answer.teacher_score !== null ? `${answer.teacher_score}%` : "-"
                                }
                              />
                            </div>
                            {answer.teacher_feedback || answer.ai_feedback ? (
                              <p className="text-sm text-muted-foreground">
                                {answer.teacher_feedback ||
                                  learnerFriendlyFeedback(answer.ai_feedback)}
                              </p>
                            ) : null}
                          </div>
                        ) : (
                          <>
                            <div className="mt-3 grid gap-3 sm:grid-cols-2">
                              <AnswerBox
                                label="Your answer"
                                value={
                                  answer.selected_option
                                    ? `${answer.selected_option} - ${selectedChoice?.text ?? ""}`
                                    : "No answer"
                                }
                              />
                              <AnswerBox
                                label="Correct answer"
                                value={`${answer.question.correct_option} - ${
                                  correctChoice?.text ?? ""
                                }`}
                              />
                            </div>
                            <p className="mt-3 text-sm text-muted-foreground">
                              {answer.question.explanation}
                            </p>
                          </>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          <DialogFooter>
            <Button variant="outline" onClick={() => setPreviousAttemptId(null)}>
              Close
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </LearnerLayout>
  );
}

function AnswerBox({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg bg-muted/40 p-3">
      <div className="text-xs font-semibold text-muted-foreground">{label}</div>
      <div className="mt-1 text-sm font-medium">{value}</div>
    </div>
  );
}
