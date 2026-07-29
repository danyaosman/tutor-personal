from django.core.management.base import BaseCommand, CommandError

from ai_tutor.services.embedding_service import EmbeddingService, EmbeddingUnavailableError


class Command(BaseCommand):
    help = "Verify that the configured embedding model is available before serving uploads."

    def handle(self, *args, **options):
        try:
            EmbeddingService.get_model()
        except EmbeddingUnavailableError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS("Embedding model is available."))
