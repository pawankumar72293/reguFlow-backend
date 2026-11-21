
class ChunkingService:

    def __init__(
        self,
        chunk_size: int = 1200,
        chunk_overlap: int = 200,
    ):
        if chunk_size <= 0:
            raise ValueError("Chunk size must be positive")

        if chunk_overlap < 0 or chunk_overlap >= chunk_size:
            raise ValueError("Invalid chunk overlap")

        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def split_text(self, text: str) -> list[str]:

        text = text.strip()

        if not text:
            return []

        chunks = []
        start = 0
        text_length = len(text)

        while start < text_length:

            end = min(
                start + self.chunk_size,
                text_length,
            )

            if end < text_length:
                boundary = text.rfind(
                    "\n",
                    start + self.chunk_size // 2,
                    end,
                )

                if boundary == -1:
                    boundary = text.rfind(
                        " ",
                        start + self.chunk_size // 2,
                        end,
                    )

                if boundary > start:
                    end = boundary

            chunk = text[start:end].strip()

            if chunk:
                chunks.append(chunk)

            if end >= text_length:
                break

            next_start = max(
                start + 1,
                end - self.chunk_overlap,
            )

            start = next_start

        return chunks
