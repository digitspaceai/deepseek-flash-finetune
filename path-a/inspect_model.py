"""Path A, step 1: look inside DeepSeek Flash before training it. No GPU needed.

Downloads only the model's configuration, code and tokenizer (not the
weights), builds the model with empty weights, and prints:

- the linear layers, grouped by name, with how many there are, so you can
  choose LoRA targets: the attention projections, and not the hundreds of
  routed experts;
- one training example rendered with the model's chat template, to compare
  with DeepSeek's reference encoding before you spend GPU hours.

    pip install -r path-a/requirements.txt
    python path-a/inspect_model.py
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="deepseek-ai/DeepSeek-V4.1-Flash-1214")
    parser.add_argument("--example", default=str(ROOT / "data" / "tickets.jsonl"))
    args = parser.parse_args()

    import torch
    from accelerate import init_empty_weights
    from transformers import AutoConfig, AutoModelForCausalLM, AutoTokenizer

    config = AutoConfig.from_pretrained(args.model, trust_remote_code=True)
    print("architecture:", getattr(config, "architectures", None))
    for name in (
        "hidden_size",
        "num_hidden_layers",
        "n_routed_experts",
        "num_experts_per_tok",
        "n_shared_experts",
    ):
        if hasattr(config, name):
            print(f"{name}: {getattr(config, name)}")

    with init_empty_weights():
        model = AutoModelForCausalLM.from_config(config, trust_remote_code=True)

    groups: Counter[str] = Counter()
    for name, module in model.named_modules():
        if isinstance(module, torch.nn.Linear):
            # model.layers.3.mlp.experts.17.down_proj -> layers.*.mlp.experts.*.down_proj
            groups[re.sub(r"\.\d+(?=\.|$)", ".*", name)] += 1

    print("\nlinear layers (pattern, count):")
    for pattern, count in sorted(groups.items()):
        print(f"  {count:>6}  {pattern}")

    attention = sorted(
        {p.rsplit(".", 1)[-1] for p in groups if "attn" in p or "attention" in p}
    )
    print(
        "\nsuggested LoRA targets (attention projections only):",
        ",".join(attention) or "none found: read the list",
    )
    print("Pass them to train_flash_lora.py with --targets.")

    tokenizer = AutoTokenizer.from_pretrained(args.model, trust_remote_code=True)
    with open(args.example, encoding="utf-8") as handle:
        example = json.loads(handle.readline())
    if tokenizer.chat_template:
        rendered = tokenizer.apply_chat_template(
            example["prompt"] + example["completion"], tokenize=False
        )
        print("\none example with the chat template:\n" + rendered)
        print(
            "Compare this with DeepSeek's reference encoding (the model card's encoding folder) before training."
        )
    else:
        print(
            "\nThis revision has no chat template. Use a revision that ships chat_template.jinja, such as -1214."
        )


if __name__ == "__main__":
    main()
