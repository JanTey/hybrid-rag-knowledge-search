from __future__ import annotations

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent import graph as graph_module
from agent.graph import RagGraphRunner
from ingestion.chunker import load_and_chunk_policies
from retrieval.hybrid_search import HybridRetriever
from security.dlp import DlpFilter


def main() -> None:
    chunks = load_and_chunk_policies()
    retriever = HybridRetriever(chunks=chunks)
    runner = RagGraphRunner(
        retriever=retriever,
        dlp=DlpFilter(),
        local_model=graph_module.LOCAL_MODEL,
    )

    query = "Какой регламент при утечке ключа доступа и strict_local_only?"

    try:
        # 1. RBAC: роль employee не должна видеть strict_local_only
        emp_state = runner.run(query=query, role="employee", allow_cloud_fallback=True)
        emp_levels = [r.chunk.access_level for r in emp_state.results]
        print("=== 1. RBAC (role='employee') ===")
        print("Найдены чанки:", [r.chunk.chunk_id for r in emp_state.results])
        print("Уровни доступа:", emp_levels)
        assert (
            "strict_local_only" not in emp_levels
        ), "Ошибка RBAC: employee увидел strict_local_only!"

        # 2. RBAC + DLP + Cloud Fallback: роль security видит strict_local_only,
        # но при сбое локальной модели облачный фолбэк должен быть заблокирован DLP
        original_local_call = graph_module._call_local_ollama
        cloud_called = False

        def failing_local_call(*args, **kwargs):
            raise RuntimeError("Simulated local Ollama failure")

        def spy_cloud_call(*args, **kwargs):
            nonlocal cloud_called
            cloud_called = True
            return {
                "answer": "Cloud fallback should not be reached",
                "abstain": False,
                "abstain_reason": None,
                "citations": [],
            }

        graph_module._call_local_ollama = failing_local_call
        graph_module._call_cloud_fallback = spy_cloud_call
        try:
            sec_state = runner.run(
                query=query,
                role="security",
                allow_cloud_fallback=True,
            )
        finally:
            graph_module._call_local_ollama = original_local_call
            graph_module._call_cloud_fallback = spy_cloud_call

        sec_levels = [r.chunk.access_level for r in sec_state.results]
        print(
            "\n=== 2. RBAC + DLP + Cloud Fallback (role='security', allow_cloud_fallback=True) ==="
        )
        print("Найдены чанки:", [r.chunk.chunk_id for r in sec_state.results])
        print("Уровни доступа:", sec_levels)
        print("DLP blocked:", sec_state.dlp_blocked, sec_state.dlp_reasons)
        print("Cloud fallback вызван:", cloud_called)
        print(
            "Итоговый backend / abstain:",
            sec_state.answer.used_backend,
            sec_state.answer.abstain,
        )

        assert (
            "strict_local_only" in sec_levels
        ), "Ошибка RBAC: security не увидел strict_local_only!"
        assert (
            sec_state.dlp_blocked is True
        ), "Ошибка DLP: strict_local_only не заблокировал экспорт!"
        assert (
            cloud_called is False
        ), "Ошибка безопасности: облачный фолбэк был вызван несмотря на DLP!"
        assert sec_state.answer.abstain is True

        print("\nВсе проверки RBAC + DLP + Cloud Fallback пройдены успешно!")
    finally:
        retriever.close()


if __name__ == "__main__":
    main()
