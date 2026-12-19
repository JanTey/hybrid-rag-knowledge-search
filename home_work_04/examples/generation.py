"""Диалог Qwen через Auto-классы. Вход и продолжение считаем отдельно."""

import argparse

import torch
from huggingface_hub import HfApi
from transformers import AutoModelForCausalLM, AutoTokenizer

from models import QWEN, REVISIONS


def generate(latest: bool = False) -> None:
    name = QWEN
    rev = HfApi().model_info(name).sha if latest else REVISIONS[name]
    if not rev:
        raise ValueError("Hub не вернул идентификатор коммита")
    tokenizer = AutoTokenizer.from_pretrained(name, revision=rev)
    model = AutoModelForCausalLM.from_pretrained(name, revision=rev)
    model.eval()
    print("Ревизия", rev)

    messages = [
        {"role": "system", "content": "Отвечай кратко."},
        {"role": "user", "content": "Что такое Docker?"},
    ]
    inputs = tokenizer.apply_chat_template(
        messages,
        add_generation_prompt=True,
        enable_thinking=False,
        tokenize=True,
        return_tensors="pt",
        return_dict=True,
    ).to(model.device)
    print("Токенов на входе", inputs["input_ids"].shape[-1])

    with torch.inference_mode():
        output = model.generate(
            **inputs,
            max_new_tokens=150,
            do_sample=True,
            temperature=0.7,
            top_p=0.9,
            repetition_penalty=1.2,
        )
    start = inputs["input_ids"].shape[-1]
    reply = output[0, start:]
    print(
        "Новых токенов", len(reply), tokenizer.decode(reply, skip_special_tokens=True)
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--latest", action="store_true", help="Получить текущий SHA из Hub"
    )
    generate(parser.parse_args().latest)
