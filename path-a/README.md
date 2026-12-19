# Path A: LoRA on DeepSeek Flash

> **Untested.** These files are written against DeepSeek's published model
> card, and haven't been run on the model yet. Treat them as a starting point:
> the first run has to confirm the points below. Issues and pull requests
> from runs are welcome.

## The model

| | |
| --- | --- |
| Repository | [`deepseek-ai/DeepSeek-V4.1-Flash-1214`](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214), the newest release, which ships a chat template |
| Size | 552B parameters (DeepSeek's figure; Hugging Face's metadata says 763B, likely counting extra layers), mixture of experts |
| Active per token | About 8B when reading, 16B when writing |
| Weights | BF16 and FP8 tensors |
| Licence | MIT |
| Context | Up to 1 million tokens |

The `deepseek-flash` model on the DigitSpace API serves V4.1 Flash. Which
Hugging Face revision matches it at a given time isn't published, so the
baseline and the tuned model may not start from exactly the same weights.

## Hardware (estimate)

The frozen base has to fit across the GPUs, with room for activations and
the LoRA matrices:

| Base weights in memory | About | Fits on |
| --- | --- | --- |
| FP8, if training on FP8 weights works | 0.6 to 0.8 TB | One [8× B200 server](https://digitspace.ai/gpu/nvidia-hgx-b200) (1.4 TB) |
| BF16 | 1.1 to 1.5 TB | One [8× B300 server](https://digitspace.ai/gpu/nvidia-hgx-b300) (2.1 TB), or two 8× B200 servers |

These are estimates from the parameter count. Measure on the first run.

## Steps

```bash
pip install -r path-a/requirements.txt
python path-a/inspect_model.py
```

`inspect_model.py` downloads the configuration and code (not the weights),
builds the model with empty weights, and lists its linear layers. Pick the
attention projections as `--targets`. Leave the routed experts alone: there
are hundreds per layer, and adding LoRA to them multiplies memory and time
for little gain on a narrow task like this. It also prints one example with
the chat template; compare it with DeepSeek's reference encoding.

```bash
accelerate launch --config_file path-a/accelerate.yaml path-a/train_flash_lora.py \
    --train work/splits/train.jsonl --check work/splits/check.jsonl \
    --targets <from inspect_model.py> -o work/acme-flash-lora
```

Settings: rank 16, learning rate 1e-4 with a cosine schedule, up to 2 epochs,
the check set scored every quarter of the run, and training stops when it
stops improving.

## What the first run has to confirm

1. **Loading for training.** The model's own code loads with
   `trust_remote_code`. Check that it trains under DeepSpeed ZeRO-3, and
   whether it can train on the FP8 weights or needs them converted to BF16
   first (which doubles memory: see the table).
2. **Targets.** The attention module names from `inspect_model.py`, and that
   LoRA attaches to them without touching the experts.
3. **The chat template.** DeepSeek says its Python `encoding` reference is
   authoritative and the Jinja template is for reference only. If they
   render differently, render the examples with the reference encoding.
4. **Thinking mode.** The examples train a direct JSON answer. Decide
   whether the tuned model should answer with thinking off, and test it the
   same way.
5. **Serving the add-on.** Check that vLLM or SGLang loads LoRA add-ons for
   this architecture (`--enable-lora`). If not, merge the add-on into the
   base weights and serve the merged model.
