from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    doc_title: str
    section: str
    clause_id: str
    access_level: str
    updated_at: str
    text: str

    def to_dict(self) -> dict:
        return asdict(self)

    def format_for_context(self) -> str:
        return (
            f"[Источник: {self.doc_title}, п. {self.clause_id} | {self.section}]\n"
            f"{self.text.strip()}"
        )


def _parse_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    """Извлекает простой YAML-блок между --- в начале файла."""
    pattern = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.DOTALL)
    match = pattern.match(raw.strip())
    if not match:
        return {}, raw.strip()

    meta: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    return meta, match.group(2).strip()


def _estimate_tokens(text: str) -> int:
    """Грубая оценка токенов для русского/смешанного текста (~3 символа на токен)."""
    return max(1, (len(text) + 2) // 3)


def _split_long_clause(
    base_meta: dict[str, str],
    section: str,
    clause_id: str,
    clause_text: str,
    max_tokens: int = 350,
    overlap_tokens: int = 45,
) -> list[Chunk]:
    """Если пункт длинный, режет его по предложениям с перекрытием."""
    if _estimate_tokens(clause_text) <= max_tokens:
        return [
            Chunk(
                chunk_id=f"{base_meta['doc_id']}:{clause_id}:0",
                doc_id=base_meta["doc_id"],
                doc_title=base_meta["doc_title"],
                section=section,
                clause_id=clause_id,
                access_level=base_meta["access_level"],
                updated_at=base_meta["updated_at"],
                text=clause_text.strip(),
            )
        ]

    sentences = re.split(r"(?<=[.!?])\s+", clause_text.strip())
    chunks: list[Chunk] = []
    current: list[str] = []
    part_idx = 0

    for sent in sentences:
        candidate = " ".join(current + [sent]).strip()
        if current and _estimate_tokens(candidate) > max_tokens:
            chunks.append(
                Chunk(
                    chunk_id=f"{base_meta['doc_id']}:{clause_id}:{part_idx}",
                    doc_id=base_meta["doc_id"],
                    doc_title=base_meta["doc_title"],
                    section=section,
                    clause_id=clause_id,
                    access_level=base_meta["access_level"],
                    updated_at=base_meta["updated_at"],
                    text=" ".join(current).strip(),
                )
            )
            part_idx += 1

            # Оставляем перекрытие с конца предыдущего фрагмента
            overlap_buffer: list[str] = []
            acc = 0
            for prev_sent in reversed(current):
                prev_tokens = _estimate_tokens(prev_sent)
                if acc + prev_tokens > overlap_tokens and overlap_buffer:
                    break
                overlap_buffer.insert(0, prev_sent)
                acc += prev_tokens
            current = overlap_buffer + [sent]
        else:
            current.append(sent)

    if current:
        chunks.append(
            Chunk(
                chunk_id=f"{base_meta['doc_id']}:{clause_id}:{part_idx}",
                doc_id=base_meta["doc_id"],
                doc_title=base_meta["doc_title"],
                section=section,
                clause_id=clause_id,
                access_level=base_meta["access_level"],
                updated_at=base_meta["updated_at"],
                text=" ".join(current).strip(),
            )
        )

    return chunks


def chunk_markdown_file(
    file_path: Path,
    max_tokens: int = 350,
    overlap_tokens: int = 45,
) -> list[Chunk]:
    """Разбивает один Markdown-регламент на чанки по разделам и пунктам."""
    raw = file_path.read_text(encoding="utf-8")
    meta, body = _parse_frontmatter(raw)

    base_meta = {
        "doc_id": meta.get("doc_id", file_path.stem),
        "doc_title": meta.get("doc_title", file_path.stem),
        "access_level": meta.get("access_level", "public_internal"),
        "updated_at": meta.get("updated_at", "unknown"),
    }

    current_section = "Общие положения"
    current_clause_id = "general"
    current_lines: list[str] = []
    chunks: list[Chunk] = []

    section_re = re.compile(r"^#{1,3}\s+(.+)$")
    clause_re = re.compile(r"^(\d+(?:\.\d+)+)\.\s+(.*)$")

    def flush_clause() -> None:
        text = "\n".join(current_lines).strip()
        if text:
            chunks.extend(
                _split_long_clause(
                    base_meta=base_meta,
                    section=current_section,
                    clause_id=current_clause_id,
                    clause_text=text,
                    max_tokens=max_tokens,
                    overlap_tokens=overlap_tokens,
                )
            )

    for line in body.splitlines():
        stripped = line.strip()
        if not stripped:
            continue

        sec_match = section_re.match(stripped)
        if sec_match:
            flush_clause()
            current_lines = []
            current_section = sec_match.group(1).strip()
            current_clause_id = "section"
            continue

        clause_match = clause_re.match(stripped)
        if clause_match:
            flush_clause()
            current_lines = []
            current_clause_id = clause_match.group(1).strip()
            rest = clause_match.group(2).strip()
            if rest:
                current_lines.append(rest)
            continue

        current_lines.append(stripped)

    flush_clause()
    return chunks


def load_and_chunk_policies(
    policies_dir: str | Path = "data/policies",
    max_tokens: int = 350,
    overlap_tokens: int = 45,
) -> list[Chunk]:
    """Загружает все .md-файлы из каталога регламентов и возвращает список чанков."""
    directory = Path(policies_dir)
    if not directory.exists():
        raise FileNotFoundError(f"Каталог с регламентами не найден: {directory}")

    all_chunks: list[Chunk] = []
    for md_file in sorted(directory.glob("*.md")):
        all_chunks.extend(
            chunk_markdown_file(
                md_file,
                max_tokens=max_tokens,
                overlap_tokens=overlap_tokens,
            )
        )
    return all_chunks


if __name__ == "__main__":
    chunks = load_and_chunk_policies()
    print(f"Всего чанков: {len(chunks)}")
    total_est_tokens = 0
    for ch in chunks:
        est = _estimate_tokens(ch.text)
        total_est_tokens += est
        print(
            f"- [{ch.chunk_id}] ({ch.access_level}, ~{est} tok) "
            f"{ch.doc_title} / {ch.section}: {ch.text[:70]}..."
        )
    print(f"Суммарный объём всех чанков: ~{total_est_tokens} токенов")
