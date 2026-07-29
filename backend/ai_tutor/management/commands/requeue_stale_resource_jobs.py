from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from ai_tutor.tasks import dispatch_resource_job
from courses.models import ResourceProcessingJob


class Command(BaseCommand):
    help = "Requeue resource jobs left processing after an interrupted worker."

    def add_arguments(self, parser):
        parser.add_argument("--minutes", type=int, default=60)
        parser.add_argument(
            "--include-queued",
            action="store_true",
            help="Also dispatch jobs still marked queued. Intended for single-worker startup.",
        )

    def handle(self, *args, **options):
        # Zero is useful during single-worker MVP startup: no worker is active
        # yet, so every "processing" row was left behind by an interrupted run.
        cutoff = timezone.now() - timedelta(minutes=max(0, options["minutes"]))
        job_ids = list(
            ResourceProcessingJob.objects.filter(
                status="processing",
                updated_at__lt=cutoff,
            ).values_list("id", flat=True)
        )
        if options["include_queued"]:
            job_ids.extend(
                ResourceProcessingJob.objects.filter(status="queued").values_list(
                    "id",
                    flat=True,
                )
            )
        job_ids = list(dict.fromkeys(job_ids))

        for job_id in job_ids:
            with transaction.atomic():
                job = ResourceProcessingJob.objects.select_for_update().get(pk=job_id)
                if job.status == "processing":
                    job.status = "queued"
                    job.progress_percent = 0
                    job.current_step = "Recovered after interrupted worker"
                    job.error_message = ""
                    job.resource.processing_status = "uploaded"
                    job.resource.save(update_fields=["processing_status"])
                    job.save(
                        update_fields=[
                            "status",
                            "progress_percent",
                            "current_step",
                            "error_message",
                            "updated_at",
                        ]
                    )
                transaction.on_commit(lambda queued_id=job_id: dispatch_resource_job(queued_id))
        self.stdout.write(self.style.SUCCESS(f"Dispatched {len(job_ids)} recoverable job(s)."))
