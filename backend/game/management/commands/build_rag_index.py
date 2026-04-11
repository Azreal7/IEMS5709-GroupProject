from django.core.management.base import BaseCommand

from game.rag import build_index, index_path


class Command(BaseCommand):
    help = "Build a local RAG index for Xiangqi knowledge documents."

    def handle(self, *args, **options):
        payload = build_index()
        self.stdout.write(
            self.style.SUCCESS(
                f"Built RAG index at {index_path()} with {payload['document_count']} documents and {payload['chunk_count']} chunks."
            )
        )
