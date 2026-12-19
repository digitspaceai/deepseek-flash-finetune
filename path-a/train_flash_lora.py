"""Path A, step 2: a LoRA add-on for DeepSeek Flash on one 8-GPU server.

UNTESTED: written against the published model card, not yet run. See
path-a/README.md for what the first run has to confirm.

The base weights stay frozen and are sharded across the 8 GPUs with
DeepSpeed ZeRO-3; only the small LoRA matrices on the attention layers
train. The check set is scored every half epoch, and training stops when
it stops improving.

    accelerate launch --config_file path-a/accelerate.yaml path-a/train_flash_lora.py \
        --train work/splits/train.jsonl --check work/splits/check.jsonl \
        --targets <from inspect_model.py> -o work/acme-flash-lora
"""

from __future__ import annotations

import argparse
from pathlib import Path

from finetune_kit.data import load

HERE = Path(__file__).resolve().parent


def rows(path: str) -> list[dict]:
    def plain(messages):
        return [
            {"role": m["role"], "content": m.get("content") or ""} for m in messages
        ]

    return [
        {"prompt": plain(e.prompt), "completion": plain(e.completion)}
        for e in load(path)
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="deepseek-ai/DeepSeek-V4.1-Flash-1214")
    parser.add_argument("--train", required=True)
    parser.add_argument("--check", required=True)
    parser.add_argument(
        "--targets",
        required=True,
        help="comma-separated module names, from inspect_model.py",
    )
    parser.add_argument("-o", "--out", default="work/acme-flash-lora")
    parser.add_argument("--rank", type=int, default=16)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--epochs", type=float, default=2)
    parser.add_argument("--max-length", type=int, default=4096)
    parser.add_argument("--grad-accum", type=int, default=8)
    args = parser.parse_args()

    import torch
    from datasets import Dataset
    from peft import LoraConfig
    from transformers import EarlyStoppingCallback
    from trl import SFTConfig, SFTTrainer

    trainer = SFTTrainer(
        model=args.model,
        train_dataset=Dataset.from_list(rows(args.train)),
        eval_dataset=Dataset.from_list(rows(args.check)),
        peft_config=LoraConfig(
            r=args.rank,
            lora_alpha=args.rank * 2,
            lora_dropout=0.05,
            target_modules=[t.strip() for t in args.targets.split(",") if t.strip()],
            task_type="CAUSAL_LM",
        ),
        args=SFTConfig(
            output_dir=args.out,
            num_train_epochs=args.epochs,
            learning_rate=args.lr,
            lr_scheduler_type="cosine",
            warmup_ratio=0.05,
            per_device_train_batch_size=1,
            gradient_accumulation_steps=args.grad_accum,
            gradient_checkpointing=True,
            max_length=args.max_length,
            bf16=True,
            eval_strategy="steps",
            eval_steps=0.25,
            save_strategy="steps",
            save_steps=0.25,
            save_total_limit=2,
            load_best_model_at_end=True,
            metric_for_best_model="eval_loss",
            greater_is_better=False,
            logging_steps=5,
            report_to="none",
            deepspeed=str(HERE / "zero3.json"),
            model_init_kwargs={
                "trust_remote_code": True,
                "torch_dtype": torch.bfloat16,
            },
        ),
        callbacks=[EarlyStoppingCallback(early_stopping_patience=2)],
    )
    trainer.train()
    trainer.save_model(args.out)
    print(f"saved the LoRA add-on to {args.out}")


if __name__ == "__main__":
    main()
