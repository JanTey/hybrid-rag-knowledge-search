from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class DlpScanResult:
    sanitized_text: str
    redacted_counts: dict[str, int] = field(default_factory=dict)
    blocked_for_cloud: bool = False
    block_reasons: list[str] = field(default_factory=list)

    @property
    def has_redactions(self) -> bool:
        return any(count > 0 for count in self.redacted_counts.values())


class DlpFilter:
    """Базовый DLP-фильтр для маскировки ПДн/секретов и контроля экспорта в облако."""

    PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
        (
            "secret_key",
            re.compile(
                r"\b(?:sk-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{20,}|Bearer\s+[A-Za-z0-9._-]{12,})\b"
            ),
            "[REDACTED_SECRET]",
        ),
        (
            "email",
            re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
            "[REDACTED_EMAIL]",
        ),
        (
            "phone",
            re.compile(r"(?:\+?\d[\d\s\-()]{8,}\d)"),
            "[REDACTED_PHONE]",
        ),
        (
            "employee_id",
            re.compile(r"\b(?:tab|emp|таб)[-_#:\s]*\d{3,8}\b", re.IGNORECASE),
            "[REDACTED_EMP_ID]",
        ),
    ]

    FORBIDDEN_CLOUD_LEVELS = {"strict_local_only"}

    def sanitize_text(self, text: str) -> tuple[str, dict[str, int]]:
        sanitized = text
        counts: dict[str, int] = {}

        for label, pattern, placeholder in self.PATTERNS:
            sanitized, n = pattern.subn(placeholder, sanitized)
            if n > 0:
                counts[label] = n

        return sanitized, counts

    def evaluate_for_cloud(
        self,
        text: str,
        access_levels: list[str] | None = None,
    ) -> DlpScanResult:
        """Готовит текст для внешнего контура и блокирует выгрузку при запрещённых метках."""
        sanitized, counts = self.sanitize_text(text)
        reasons: list[str] = []

        levels = set(access_levels or [])
        forbidden_found = sorted(levels & self.FORBIDDEN_CLOUD_LEVELS)
        if forbidden_found:
            reasons.append(
                f"Запрещённый access_level для облака: {', '.join(forbidden_found)}"
            )

        if "strict_local_only" in text:
            reasons.append("В тексте найдена пометка strict_local_only")

        return DlpScanResult(
            sanitized_text=sanitized,
            redacted_counts=counts,
            blocked_for_cloud=bool(reasons),
            block_reasons=reasons,
        )


if __name__ == "__main__":
    dlp = DlpFilter()
    sample = (
        "Сотрудник ivan.petrov@corp.ru, тел. +371 2000-1122, таб 40912, "
        "ключ sk-demo1234567890abcdef. Режим: strict_local_only."
    )
    res = dlp.evaluate_for_cloud(sample, access_levels=["strict_local_only"])
    print("Маскированный текст:", res.sanitized_text)
    print("Замены:", res.redacted_counts)
    print("Заблокировано для облака:", res.blocked_for_cloud, res.block_reasons)
