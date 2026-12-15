"""Учебный бенчмарк. Флаг --cloud добавляет вызовы через локальный Codex-сервер."""

import argparse
from contextlib import closing
import csv
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from importlib.metadata import version
import json
from math import ceil
import os
from pathlib import Path
import platform
import random
from statistics import median
import subprocess
import sys
from time import perf_counter

from ollama import Client

from evals import Ticket, evaluate


PROMPT = (
    'Верните только JSON с полями category, order_id, summary. '
    'category: delivery для доставки, payment для оплаты, other для остального. '
    'Определите основную проблему, учитывайте отрицания. '
    'order_id: точный номер заказа из текста либо null, если его нет. '
    'summary: кратко по-русски, 1–160 символов. Не добавляйте другие поля. '
    'Не используйте Markdown. Текст обращения: '
)
PROBE = "Здравствуйте! Хочу сменить язык интерфейса. Заказа нет."
LOCAL_MODELS = ["qwen3.5:0.8b", "qwen3.5:2b", "qwen3.5:4b"]
CLOUD_MODEL = "gpt-6-luna"
DEFAULT_OPENAI_API_BASE = "http://127.0.0.1:18080/v1"


@dataclass
class Result:
    model: str
    provider: str
    text: str = ""
    ttft_s: float | None = None
    total_s: float = 0.0
    input_tokens: int | None = None
    output_tokens: int | None = None
    cache_read: int = 0
    cache_write: int = 0
    engine_s: float | None = None
    stop_reason: str | None = None
    error: str | None = None
    model_cost_usd: float | None = None


def measure_local(
    client, model: str, prompt: str, clock=perf_counter, *, schema: dict | None = None,
) -> Result:
    result = Result(model, "ollama")
    start = clock()
    finished = False
    try:
        with closing(client.chat(
            model=model, messages=[{"role": "user", "content": prompt}],
            format=schema,
            stream=True, think=False, keep_alive="5m",
            options={"temperature": 0, "num_ctx": 4096, "num_predict": 512},
        )) as stream:
            for chunk in stream:
                text = chunk.message.content or ""
                if text and result.ttft_s is None:
                    result.ttft_s = clock() - start
                result.text += text
                if chunk.done:
                    finished = True
                    result.input_tokens = chunk.prompt_eval_count
                    result.output_tokens = chunk.eval_count
                    result.stop_reason = chunk.done_reason
                    duration = chunk.eval_duration
                    result.engine_s = duration / 1e9 if duration else None
        if not finished:
            raise RuntimeError("stream ended without final statistics")
    except Exception as exc:
        result.error = f"{type(exc).__name__}: {exc}"
    finally:
        result.total_s = clock() - start
    return result


def measure_cloud(
    client, model: str, prompt: str, clock=perf_counter, *, schema: dict | None = None,
) -> Result:
    result = Result(model, "openai")
    response_options = {}
    if schema is not None:
        response_options["text"] = {
            "format": {"type": "json_schema", "name": "ticket", "schema": schema, "strict": True},
        }
    start = clock()
    try:
        with client.responses.create(
            model=model, input=prompt, stream=True, store=False,
            reasoning={"effort": "none"}, max_output_tokens=512,
            **response_options,
        ) as stream:
            for event in stream:
                if event.type == "response.output_text.delta":
                    if event.delta and result.ttft_s is None:
                        result.ttft_s = clock() - start
                    result.text += event.delta
                elif event.type in {"response.completed", "response.incomplete", "response.failed"}:
                    result.stop_reason = event.type.removeprefix("response.")
                    usage = event.response.usage
                    if usage is not None:
                        result.input_tokens = usage.input_tokens
                        result.output_tokens = usage.output_tokens
                        result.cache_read = usage.input_tokens_details.cached_tokens
                    break
                elif event.type == "error":
                    raise RuntimeError(event.message)
        if result.stop_reason is None:
            raise RuntimeError("stream ended without a final response event")
    except Exception as exc:
        result.error = f"{type(exc).__name__}: {exc}"
    finally:
        result.total_s = clock() - start
    return result


def make_row(result: Result, phase: str, task_id: str, trial: int,
             expected: dict | None = None) -> dict:
    row = asdict(result)
    normal_stop = "stop" if result.provider == "ollama" else "completed"
    row["completed"] = (not result.error and result.stop_reason == normal_stop
                        and bool(result.text))
    row.update(phase=phase, task_id=task_id, trial=trial)
    checks = evaluate(result.text, expected) if expected is not None else {}
    row.update(checks)
    row["passed"] = bool(row["completed"] and checks.get("fields_correct"))
    return row


def p95(values: list[float]) -> float | None:
    return sorted(values)[ceil(0.95 * len(values)) - 1] if values else None


def summarize(rows: list[dict]) -> list[dict]:
    summaries = []
    models = sorted({row["model"] for row in rows if row["phase"] == "steady"})
    for model in models:
        runs = [r for r in rows if r["model"] == model and r["phase"] == "steady"]
        completed = [r for r in runs if r["completed"]]
        timings = [r["total_s"] for r in completed]
        first = [r["ttft_s"] for r in completed if r["ttft_s"] is not None]
        known = [r for r in runs if r["model_cost_usd"] is not None]
        engine = [r for r in completed if r["engine_s"] and r["output_tokens"] is not None]
        effective = [r for r in completed if r["total_s"] > 0 and r["output_tokens"] is not None]
        summaries.append({
            "model": model, "attempts": len(runs), "completed": len(completed),
            "passed": sum(r["passed"] for r in runs),
            "quality": sum(r["passed"] for r in runs) / len(runs),
            "completion_rate": len(completed) / len(runs),
            "median_ttft_s": median(first) if first else None,
            "median_total_s": median(timings) if timings else None,
            "p95_total_s": p95(timings),
            "effective_output_tok_s": (
                sum(r["output_tokens"] for r in effective)
                / sum(r["total_s"] for r in effective) if effective else None),
            "engine_output_tok_s": (
                sum(r["output_tokens"] for r in engine)
                / sum(r["engine_s"] for r in engine) if engine else None),
            "known_model_cost_usd": sum(r["model_cost_usd"] for r in known) if known else None,
            "cost_coverage": f"{len(known)}/{len(runs)}",
        })
    return summaries


def load_tasks(path: Path) -> list[dict]:
    tasks = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
             if line.strip()]
    if not tasks or len({t["id"] for t in tasks}) != len(tasks):
        raise ValueError("task IDs must be unique; dataset must not be empty")
    for task in tasks:
        if not isinstance(task["text"], str) or not task["text"].strip():
            raise ValueError("task text must be non-empty")
        Ticket.model_validate({**task["expected"], "summary": "Проверка эталона"})
    return tasks


def create_output_dir(base: Path) -> Path:
    """Выделяет отдельную папку для запуска, сохраняя предыдущие отчёты."""
    if not base.name:
        base = base / "benchmark-results"
    candidate = base
    suffix = 2
    while True:
        try:
            candidate.mkdir(parents=True)
        except FileExistsError:
            candidate = base.with_name(f"{base.name}-{suffix}")
            suffix += 1
        else:
            return candidate


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", type=Path, default=Path(__file__).with_name("tasks.jsonl"))
    parser.add_argument("--models", nargs="+", default=LOCAL_MODELS)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--cloud", action="store_true", help="Добавить вызовы GPT-6 Luna через локальный Codex-сервер")
    parser.add_argument(
        "--prompt-only", action="store_true",
        help="Запрашивать JSON только в промпте, как в исходном замере лекции",
    )
    parser.add_argument(
        "--out", type=Path, default=Path("benchmark-results"),
        help="Путь для отчёта. Если занят, добавляется числовой суффикс",
    )
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    tasks = load_tasks(args.tasks)
    schema = None if args.prompt_only else Ticket.model_json_schema()
    rng = random.Random(args.seed)
    specs = [("ollama", model) for model in dict.fromkeys(args.models)]
    if args.cloud:
        specs.append(("openai", CLOUD_MODEL))
    rng.shuffle(specs)
    out_dir = create_output_dir(args.out)
    print(f"Каталог отчёта: {out_dir}", file=sys.stderr)
    local = Client(host="http://127.0.0.1:11434", timeout=120)
    cloud = None
    if args.cloud:
        from openai import OpenAI
        cloud = OpenAI(
            base_url=os.environ.get("OPENAI_API_BASE", DEFAULT_OPENAI_API_BASE),
            api_key=os.environ.get("OPENAI_API_KEY") or "local",
            timeout=120, max_retries=0,
        )
    meta = {
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(), "platform": platform.platform(),
        "packages": {p: version(p) for p in ("ollama", "pydantic")},
        "models": specs, "runs": args.runs, "seed": args.seed,
        "tasks": tasks, "prompt": PROMPT, "num_ctx_local": 4096, "max_output": 512,
        "response_schema": schema,
        "thinking": "disabled", "temperature": "local=0; cloud omitted",
        "protocol": "sequential model blocks; probe and warmup excluded from steady summary",
    }
    if args.cloud:
        meta["packages"]["openai"] = version("openai")
    try:
        meta["ollama_models"] = local.list().model_dump(mode="json")
        check = subprocess.run(["ollama", "--version"], capture_output=True,
                               text=True, timeout=10)
        meta["ollama_version"] = (check.stdout + check.stderr).strip()
    except Exception as exc:
        meta["local_metadata_error"] = str(exc)
    (out_dir / "metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    rows = []
    try:
        with (out_dir / "raw.jsonl").open("w", encoding="utf-8") as output:
            def save(row):
                rows.append(row)
                output.write(json.dumps(row, ensure_ascii=False) + "\n")
                output.flush()
            for provider, model in specs:
                client = local if provider == "ollama" else cloud
                measure = measure_local if provider == "ollama" else measure_cloud
                # probe фиксирует первый вызов, но не доказывает холодный запуск удалённой модели.
                for phase in ("probe", "warmup"):
                    result = measure(client, model, PROMPT + PROBE, schema=schema)
                    save(make_row(result, phase, "__probe__", 0))
                for trial in range(1, args.runs + 1):
                    ordered = rng.sample(tasks, k=len(tasks))
                    for task in ordered:
                        result = measure(client, model, PROMPT + task["text"], schema=schema)
                        save(make_row(result, "steady", task["id"], trial, task["expected"]))
                if provider == "ollama":
                    try:
                        local.generate(model=model, keep_alive=0)
                    except Exception as exc:
                        print(f"Unload {model}: {type(exc).__name__}")
    finally:
        summary = summarize(rows)
        (out_dir / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        if summary:
            with (out_dir / "table.csv").open("w", encoding="utf-8", newline="") as output:
                writer = csv.DictWriter(output, fieldnames=list(summary[0]))
                writer.writeheader()
                writer.writerows(summary)
        print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
