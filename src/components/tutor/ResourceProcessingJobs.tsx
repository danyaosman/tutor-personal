import { useEffect, useRef } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LoaderCircle, RefreshCw, Trash2 } from "lucide-react";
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
import {
  deleteCourseResourceJob,
  listCourseResourceJobs,
  retryCourseResourceJob,
  type ResourceProcessingJob,
} from "@/lib/api";

export function ResourceProcessingJobs({ courseId }: { courseId: number | null }) {
  const queryClient = useQueryClient();
  const previousJobIds = useRef<number[]>([]);
  const jobsQuery = useQuery({
    queryKey: ["courses", courseId, "resource-jobs"],
    queryFn: () => listCourseResourceJobs(courseId ?? 0),
    enabled: courseId !== null,
    refetchInterval: (query) => {
      const jobs = query.state.data;
      return jobs?.some((job) => job.status === "queued" || job.status === "processing")
        ? 2_000
        : false;
    },
  });
  const retryMutation = useMutation({
    mutationFn: (jobId: number) => retryCourseResourceJob(courseId ?? 0, jobId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: ["courses", courseId, "resource-jobs"],
      });
    },
  });
  const deleteMutation = useMutation({
    mutationFn: (jobId: number) => deleteCourseResourceJob(courseId ?? 0, jobId),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: ["courses", courseId, "resource-jobs"],
        }),
        queryClient.invalidateQueries({
          queryKey: ["courses", courseId, "resources"],
        }),
        queryClient.invalidateQueries({ queryKey: ["courses"] }),
      ]);
    },
  });

  useEffect(() => {
    const currentIds = jobsQuery.data?.map((job) => job.id) ?? [];
    const completedJobDisappeared = previousJobIds.current.some(
      (jobId) => !currentIds.includes(jobId),
    );
    previousJobIds.current = currentIds;
    if (!completedJobDisappeared || courseId === null) return;
    void Promise.all([
      queryClient.invalidateQueries({
        queryKey: ["courses", courseId, "resources"],
      }),
      queryClient.invalidateQueries({ queryKey: ["courses"] }),
    ]);
  }, [courseId, jobsQuery.data, queryClient]);

  if (courseId === null) return null;

  const mutationError = retryMutation.error ?? deleteMutation.error;
  const jobs = jobsQuery.data ?? [];

  return (
    <div className="space-y-3">
      {(jobsQuery.error || mutationError) && (
        <Alert variant="destructive">
          <AlertDescription>{jobsQuery.error?.message ?? mutationError?.message}</AlertDescription>
        </Alert>
      )}
      {jobs.map((job) => (
        <ResourceJobRow
          key={job.id}
          job={job}
          isRetrying={retryMutation.isPending && retryMutation.variables === job.id}
          isDeleting={deleteMutation.isPending && deleteMutation.variables === job.id}
          onRetry={() => retryMutation.mutate(job.id)}
          onDelete={() => deleteMutation.mutateAsync(job.id)}
        />
      ))}
    </div>
  );
}

function ResourceJobRow({
  job,
  isRetrying,
  isDeleting,
  onRetry,
  onDelete,
}: {
  job: ResourceProcessingJob;
  isRetrying: boolean;
  isDeleting: boolean;
  onRetry: () => void;
  onDelete: () => Promise<void>;
}) {
  const active = job.status === "queued" || job.status === "processing";
  const statusLabel =
    job.status === "failed"
      ? "Needs attention"
      : job.status === "queued"
        ? "Waiting"
        : "Processing";

  return (
    <div
      className={[
        "rounded-lg border p-3",
        job.status === "failed" ? "border-destructive/40 bg-destructive/5" : "bg-muted/20",
      ].join(" ")}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            {active && <LoaderCircle className="h-4 w-4 animate-spin text-primary" />}
            <p className="truncate text-sm font-semibold">{job.file_name}</p>
            <Badge variant={job.status === "failed" ? "destructive" : "secondary"}>
              {statusLabel}
            </Badge>
          </div>
          {job.status !== "failed" && (
            <p className="mt-1 text-xs text-muted-foreground">{job.current_step}</p>
          )}
          {job.error_message && (
            <div className="mt-2 text-sm text-destructive">
              <p className="font-medium">We couldn’t add “{job.file_name}”.</p>
              <p className="mt-1">{friendlyResourceFailure(job.error_message)}</p>
            </div>
          )}
        </div>
        {job.status === "failed" && (
          <div className="flex gap-2">
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={isRetrying || isDeleting}
              onClick={onRetry}
            >
              <RefreshCw className={["h-4 w-4", isRetrying ? "animate-spin" : ""].join(" ")} />
              Retry
            </Button>
            <AlertDialog>
              <AlertDialogTrigger asChild>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  className="text-destructive hover:text-destructive"
                  disabled={isRetrying || isDeleting}
                >
                  <Trash2 className="h-4 w-4" /> Remove
                </Button>
              </AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>Remove this failed upload?</AlertDialogTitle>
                  <AlertDialogDescription>
                    “{job.file_name}” and its stored file will be permanently deleted.
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>Cancel</AlertDialogCancel>
                  <AlertDialogAction
                    onClick={() => {
                      void onDelete();
                    }}
                  >
                    Remove upload
                  </AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          </div>
        )}
      </div>
      {active && (
        <div className="mt-3">
          <div className="h-2 overflow-hidden rounded-full bg-muted">
            <div
              className="h-full rounded-full bg-primary transition-all"
              style={{ width: `${Math.max(3, job.progress_percent)}%` }}
            />
          </div>
          <p className="mt-1 text-right text-xs text-muted-foreground">
            {job.progress_percent}%
          </p>
        </div>
      )}
    </div>
  );
}

function friendlyResourceFailure(message: string) {
  const normalizedMessage = message.toLowerCase();

  if (
    normalizedMessage.includes("no readable text") ||
    normalizedMessage.includes("image-only") ||
    normalizedMessage.includes("could not be read or indexed")
  ) {
    return "We couldn’t find readable text in this file. If it’s a scanned PDF, upload a searchable PDF or a TXT version instead.";
  }
  if (
    normalizedMessage.includes("queue service") ||
    normalizedMessage.includes("worker could not be reached") ||
    normalizedMessage.includes("couldn't start")
  ) {
    return "Processing couldn’t start. Please try again in a moment.";
  }
  if (
    normalizedMessage.includes("model is unavailable") ||
    normalizedMessage.includes("unexpected processing error")
  ) {
    return "We couldn’t prepare this resource right now. Please try again.";
  }
  return message;
}
