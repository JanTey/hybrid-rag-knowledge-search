"""Проверки учебных сценариев без обращений к Hub и загрузки весов."""

import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import torch

import embeddings
import generation
import hub_lab
import pipeline_tasks
import remote
import search
from models import BART, NER, QA, QWEN, REVISIONS, SENTIMENT


def test_hub(monkeypatch, capsys):
    api = Mock()
    api.list_models.return_value = [SimpleNamespace(id="a/b", downloads=3, likes=1)]
    api.model_info.return_value = SimpleNamespace(
        id="Qwen/Qwen3-1.7B", author="Qwen", sha="abcd", card_data=None, tags=None
    )
    monkeypatch.setattr(hub_lab, "HfApi", lambda: api)
    hub_lab.main()
    api.list_models.assert_called_once_with(
        pipeline_tag="text-generation", sort="downloads", limit=5
    )
    api.model_info.assert_called_once_with("Qwen/Qwen3-1.7B")
    assert "Нет карточки" in capsys.readouterr().out


@pytest.mark.parametrize(
    "action,task,name,result,expected",
    [
        (
            "sentiment",
            "sentiment-analysis",
            SENTIMENT,
            [{"label": "positive", "score": 0.99}],
            "positive 0.99",
        ),
        (
            "ner",
            "ner",
            NER,
            [{"word": "Москве", "entity_group": "LOC", "score": 0.98}],
            "Москве LOC",
        ),
        (
            "qa",
            "question-answering",
            QA,
            {"answer": "Starlette и Pydantic", "score": 0.97},
            "Starlette и Pydantic",
        ),
        ("summary", "summarization", BART, [{"summary_text": "Fish"}], "Fish"),
        (
            "chat",
            "text-generation",
            QWEN,
            [{"generated_text": [{"content": "Вопрос"}, {"content": "Ответ"}]}],
            "Ответ",
        ),
    ],
)
def test_pipeline(monkeypatch, capsys, action, task, name, result, expected):
    pipe = Mock(return_value=result)
    factory = Mock(return_value=pipe)
    monkeypatch.setattr(pipeline_tasks, "pipeline", factory)
    pipeline_tasks.TASKS[action]()
    args, kwargs = factory.call_args
    assert args == (task,)
    assert kwargs["model"] == name and kwargs["revision"] == REVISIONS[name]
    if action == "sentiment":
        assert kwargs["function_to_apply"] == "sigmoid"
        assert pipe.call_args.kwargs["batch_size"] == 3
        assert len(pipe.call_args.args[0]) == 3
    if action == "ner":
        assert kwargs["aggregation_strategy"] == "simple"
    if action == "qa":
        assert expected in pipe.call_args.kwargs["context"]
    out = capsys.readouterr().out
    assert expected in out and "Вопрос" not in out


@pytest.mark.parametrize("latest", [True, False])
def test_generation_slices_prompt(monkeypatch, latest):
    api = Mock()
    api.model_info.return_value.sha = "new"
    monkeypatch.setattr(generation, "HfApi", lambda: api)
    tok = Mock()
    tok.apply_chat_template.return_value.to.return_value = {
        "input_ids": torch.tensor([[5, 6]])
    }
    model = Mock()
    model.generate.return_value = torch.tensor([[5, 6, 7, 8, 9]])
    for name, obj in [("AutoTokenizer", tok), ("AutoModelForCausalLM", model)]:
        monkeypatch.setattr(
            generation, name, Mock(from_pretrained=Mock(return_value=obj))
        )
    generation.generate(latest)
    for cls in [generation.AutoTokenizer, generation.AutoModelForCausalLM]:
        cls.from_pretrained.assert_called_once_with(
            QWEN, revision="new" if latest else REVISIONS[QWEN]
        )
    assert api.model_info.call_count == int(latest)
    assert tok.decode.call_args.args[0].tolist() == [7, 8, 9]
    assert tok.decode.call_args.kwargs["skip_special_tokens"]
    assert model.generate.call_args.kwargs["max_new_tokens"] == 150


def test_six_pairs(monkeypatch, capsys):
    encoder = Mock()
    encoder.encode.return_value = torch.eye(4)
    monkeypatch.setattr(embeddings, "SentenceTransformer", Mock(return_value=encoder))
    embeddings.main()
    assert len(capsys.readouterr().out.splitlines()) == 7


def test_search_ranking_and_miss():
    encoder = Mock()
    vectors = torch.eye(4)
    encoder.encode.side_effect = [
        vectors[3],
        vectors,
        vectors[0],
        torch.tensor([0.0, 1.0, 2.0, 3.0]),
    ]
    docs = ["A one", "B two", "C three", "D four"]
    assert search.search(encoder, docs, vectors, "q", top_k=1) == [("D four", 1.0)]
    assert search.evaluate(encoder, docs, ["a", "b"], ["A", "A"]) == 1
    with pytest.raises(ValueError):
        search.search(encoder, docs, vectors, "q", top_k=0)


def test_only_one_document_changes(monkeypatch):
    check = Mock()
    monkeypatch.setattr(search, "load_model", Mock())
    monkeypatch.setattr(search, "evaluate", check)
    search.main()
    short, full, revised = [call.args for call in check.call_args_list]
    assert len(short[1]) == 3 and len(full[1]) == 10
    assert full[2][-1:] == revised[2]
    assert revised[3] == ["Ollama"]
    assert [b for a, b in zip(full[1], revised[1], strict=True) if a != b] == [
        search.REVISED
    ]


def test_remote_metadata_only(monkeypatch):
    api = Mock()
    api.model_info.return_value.inference_provider_mapping = [
        SimpleNamespace(
            task="sentence-similarity", provider="hf-inference", status="live"
        ),
        SimpleNamespace(task="feature-extraction", provider="other", status="staging"),
    ]
    monkeypatch.setattr(remote, "HfApi", Mock(return_value=api))
    assert remote.providers("a/b", "feature-extraction") == ["hf-inference"]
    assert remote.providers("a/b", "conversational") == []
    client = Mock()
    monkeypatch.setattr(remote, "InferenceClient", client)
    monkeypatch.setattr(sys, "argv", ["remote.py", "vectors"])
    remote.main()
    client.assert_not_called()
    monkeypatch.setattr(sys, "argv", ["remote.py", "chat", "--send"])
    with pytest.raises(SystemExit):
        remote.main()
    client.assert_not_called()


def test_remote_results(capsys):
    client = Mock()
    client.chat_completion.return_value.choices = [
        SimpleNamespace(message=SimpleNamespace(content="Ответ"))
    ]
    client.text_classification.return_value = [
        SimpleNamespace(label="positive", score=0.9)
    ]
    client.feature_extraction.return_value.shape = (384,)
    for action, (model, _) in remote.TASKS.items():
        remote.request(client, action, model)
    assert capsys.readouterr().out.splitlines() == ["Ответ", "positive 0.9", "(384,)"]
