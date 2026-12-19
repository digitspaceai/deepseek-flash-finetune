# Fine-tuning DeepSeek Flash on company data

A worked example: teach [DeepSeek Flash](https://digitspace.ai/models/deepseek-flash)
one company's after-sales rules, and check whether it's really better than
giving the untuned model the handbook in every prompt. The write-up is on our
blog: [Fine-tuning DeepSeek Flash on company data](https://digitspace.ai/blog/fine-tune-deepseek-flash-on-company-data).

![The plan: made-up company data, a locked test split by customer, three setups (the untuned baseline, Path A tuning DeepSeek Flash itself, Path B teaching a small model), and a four-pile comparison a person signs](assets/two-paths.svg)

The company is **Acme Pack Machines**, and it's **made up**, as are its
customers, machines, serial numbers and tickets. Acme sells packing-line
machines across Singapore, Malaysia, Indonesia, Thailand and Vietnam. Field
engineers send a ticket (a fault code, a machine, a few words, often in Malay
or Indonesian), and the assistant must answer in the format Acme's ticket
system reads:

```json
{"procedure": "R4-7.1", "parts": ["PN-4490"], "warranty": "expired", "escalate": null,
 "reply": "Servo drive fault. Follow procedure R4-7.1: Power down, wait 5 minutes, then swap the servo module. Part PN-4490 (servo module) ships from Singapore. Warranty has expired; the part is chargeable."}
```

Getting that right takes the handbook's judgement: which part a code needs,
whether it's a wear part, whether the machine is registered and still under
its 24-month warranty, and when to stop and call the safety desk.

## Why fine-tune at all?

The untuned model can do this if the handbook is in the prompt: about
**1,200 tokens** before every question. A tuned model gets a **100-token**
prompt and has the rules in its weights. At 100,000 tickets a month that's
110 million fewer input tokens.

![Tokens sent before every ticket: about 1,200 with the handbook, about 100 tuned](assets/prompt-size.svg)
 Tuning should also make the format and the
judgement more consistent.

"Should" isn't enough. This repo measures it: the untuned model with the
handbook is the number to beat, on about 120 locked test tickets nobody
trains on.

## Two ways to tune

DeepSeek Flash (V4.1) is a 552-billion-parameter mixture-of-experts model,
with open weights under the MIT licence. Tuning it takes a large server, so
there are two paths:

| | **Path A: tune DeepSeek Flash itself** | **Path B: teach a small model, with DeepSeek Flash's help** |
| --- | --- | --- |
| What you end up with | A LoRA add-on for DeepSeek Flash | A LoRA add-on for a small open model (Qwen3-8B here) |
| Hardware to train | One 8-GPU server (estimate below) | One GPU with 40 GB or more, or 24 GB with `--qlora` |
| DeepSeek Flash's part | The model being tuned | Drafts answers for 200 unanswered tickets, which a person approves |
| Cost to run it after | DeepSeek Flash's serving cost, with a short prompt | A small model on one GPU |
| Status here | **Untested**: a starting point, see below | The scripts run; training follows [finetune-kit](https://github.com/digitspaceai/finetune-kit) |

Both are compared with the same baseline on the same locked test.

## What's in here

| | |
| --- | --- |
| [`company/handbook/`](company/handbook) | Acme's fault codes, spare parts, warranty rules and escalation rules |
| [`company/machines.csv`](company/machines.csv) | 78 machines: serial, model, customer, country, installation date, registered or not |
| [`data/tickets.jsonl`](data/tickets.jsonl) | 360 tickets with the expert's answer: training and test material |
| [`data/tickets-unanswered.jsonl`](data/tickets-unanswered.jsonl) | 200 tickets nobody has answered, for Path B |
| [`prompts/`](prompts) | The short prompt the tuned models get, and the baseline's prompt with the whole handbook |
| [`path-a/`](path-a) | LoRA on DeepSeek Flash: inspect the model, DeepSpeed settings, training script |
| [`path-b/`](path-b) | DeepSeek Flash drafts answers; a person approves; approved ones become training data |
| [`tools/make_company_data.py`](tools/make_company_data.py) | How the made-up data was built, from the handbook's rules |

## 1. Set up

```bash
git clone https://github.com/digitspaceai/deepseek-flash-finetune && cd deepseek-flash-finetune
pip install "finetune-kit @ git+https://github.com/digitspaceai/finetune-kit"
export DIGITSPACE_API_KEY="your-key"      # for the baseline and Path B's drafts
```

The baseline and the drafts call DeepSeek Flash through the
[DigitSpace API](https://digitspace.ai/docs) (`model: deepseek-flash`). Any
OpenAI-compatible API that serves it works: change `--base-url`.

## 2. Check, clean and lock the test

```bash
ftk check data/tickets.jsonl --label meta.language
ftk clean data/tickets.jsonl -o work/clean.jsonl
ftk split work/clean.jsonl --test 120 --group meta.customer -o work/splits
```

`--group meta.customer` keeps each customer's tickets on one side, so the
test can't be passed by remembering a customer's machines. Don't open
`work/splits/test.jsonl` again until step 5.

## 3. The number to beat

DeepSeek Flash, untuned, with the whole handbook in the prompt:

```bash
ftk answer work/splits/test.jsonl --base-url https://api.digitspace.ai/v1 --model deepseek-flash \
    --system prompts/with-handbook.txt --max-tokens 4096 -o work/answers-baseline.jsonl
```

If it's already right on nearly every test ticket, stop here: a good prompt
is cheaper than tuning.

## 4a. Path A: LoRA on DeepSeek Flash

See [`path-a/README.md`](path-a/README.md) for the hardware and what the
first run has to confirm. In short:

```bash
pip install -r path-a/requirements.txt
python path-a/inspect_model.py                     # no GPU: lists the layers to target
accelerate launch --config_file path-a/accelerate.yaml path-a/train_flash_lora.py \
    --train work/splits/train.jsonl --check work/splits/check.jsonl \
    --targets <from inspect_model.py> -o work/acme-flash-lora
```

Then serve the base with the add-on and answer the test with the short prompt
(the examples carry it):

```bash
ftk answer work/splits/test.jsonl --base-url http://localhost:8000/v1 --no-key \
    --model acme --max-tokens 4096 -o work/answers-flash-tuned.jsonl
```

## 4b. Path B: a small model taught with DeepSeek Flash's help

Once the test is locked away, about 230 answered tickets are left to train
on. DeepSeek Flash drafts answers for 200 more, and a person checks them:

```bash
python path-b/draft.py data/tickets-unanswered.jsonl -o work/drafts.csv
# open work/drafts.csv: fix what's wrong, put yes or no in "approve" on every row
python path-b/accept.py work/drafts.csv data/tickets-unanswered.jsonl \
    --exclude work/splits/test.jsonl -o work/approved.jsonl
cat work/splits/train.jsonl work/approved.jsonl > work/train-plus.jsonl
```

`draft.py` flags drafts that break the format. `accept.py` keeps only rows
marked yes, checks them again, and leaves out tickets from customers in the
locked test set. Then train and answer on one GPU:

```bash
pip install -r path-b/requirements.txt
ftk train --train work/train-plus.jsonl --check work/splits/check.jsonl \
    --base Qwen/Qwen3-8B -o work/acme-qwen3-8b
vllm serve Qwen/Qwen3-8B --enable-lora --lora-modules acme-small=work/acme-qwen3-8b
ftk answer work/splits/test.jsonl --base-url http://localhost:8000/v1 --no-key \
    --model acme-small -o work/answers-small-tuned.jsonl
```

Before training on a model's answers, read the terms of the model and of the
API that served it. DeepSeek's weights are MIT-licensed; the service you
called may have its own terms.

## 5. Compare, and decide

Score on what the ticket system uses, and count by language so a weak one
can't hide in the average:

```bash
ftk compare work/splits/test.jsonl work/answers-baseline.jsonl work/answers-flash-tuned.jsonl \
    --scorer json --fields procedure,parts,warranty,escalate --group meta.language \
    --names "Flash + handbook,Flash tuned" -o work/report-path-a.md

ftk compare work/splits/test.jsonl work/answers-baseline.jsonl work/answers-small-tuned.jsonl \
    --scorer json --fields procedure,parts,warranty,escalate --group meta.language \
    --names "Flash + handbook,Small tuned" -o work/report-path-b.md
```

Each report shows the four piles: both right, newly fixed, newly broken, both
wrong. **Read every newly broken ticket.** One that answers a smoke-in-the-
cabinet ticket with a procedure instead of `escalate: safety` outweighs a
dozen fixed ones. A person signs the decision, and the old setup stays ready.

The method in full: [Is the tuned model really better?](https://digitspace.ai/learn/test-a-fine-tuned-model)

## Using your own data

Replace `company/` and `data/` with yours, in the same shape: one JSON line
per ticket, the question in `prompt`, the expert's answer in `completion`,
and a `meta` object with what you want to group by. Real data needs a person
to read it for names and anything else that shouldn't be learned.
[Preparing data for fine-tuning](https://digitspace.ai/learn/fine-tuning-data)
covers what makes a good example and how many you need.

## Have it done

DigitSpace runs both paths as [SuperModel](https://digitspace.ai/products/super-model):
on your data, on [our GPUs](https://digitspace.ai/gpu/nvidia-hgx-b300) in
Malaysia or on your own hardware, with the comparison and the sign-off.
Write to hello@digitspace.ai.

## Licence

The code and the made-up data: [Apache 2.0](LICENSE). DeepSeek Flash's weights
are MIT-licensed by DeepSeek; Qwen3's are Apache 2.0 by Alibaba's Qwen team.
Check each model card before you use them.
