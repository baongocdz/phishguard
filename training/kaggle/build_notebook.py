"""Sinh 3 notebook Kaggle cho trợ lý chat:
- generate_drafts.ipynb: sinh bản nháp (generate.py)
- judge_drafts.ipynb:    model lớn chấm sơ bộ bản nháp (judge.py) để người duyệt đọc mẫu điểm thấp trước
- finetune.ipynb:        fine-tune QLoRA bằng Unsloth → GGUF (cần data/train|val|test.jsonl từ check.py --split)

Mã nguồn và dữ liệu cần dùng được NHÚNG vào notebook (zip → base64), nên trên Kaggle không cần tải dataset.
Sửa code trong training/chat_data rồi chạy lại:

    python training/kaggle/build_notebook.py
"""
import base64
import hashlib
import io
import json
import zipfile
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "chat_data"
HERE = Path(__file__).resolve().parent


def payload(files: list[str]) -> tuple[str, str]:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in files:
            z.writestr(name, (SRC / name).read_bytes())
    # "bản code" đổi mỗi khi code/dữ liệu đổi: nhìn tiêu đề notebook trên Kaggle là biết đang chạy bản nào.
    return base64.b64encode(buf.getvalue()).decode(), hashlib.sha256(buf.getvalue()).hexdigest()[:8]


def md(cells, text):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(keepends=True)})


def code(cells, text):
    cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
                  "source": text.strip("\n").splitlines(keepends=True)})


def extract_cell(cells, data: str, version: str, resume_file: str) -> None:
    code(cells, f"""
# Ô 2 – Giải nén mã nguồn + dữ liệu (nhúng sẵn, bản {version}) vào /kaggle/working/chat_data
import base64, io, os, shutil, zipfile

WORK = "/kaggle/working/chat_data"
PAYLOAD = "{data}"
zipfile.ZipFile(io.BytesIO(base64.b64decode(PAYLOAD))).extractall(WORK)  # ghi đè code cũ nếu có
for d, _, files in os.walk("/kaggle/input", followlinks=True):  # chạy tiếp: nạp {resume_file} đã tải lên
    if "{resume_file}" in files and not os.path.exists(f"{{WORK}}/data/{resume_file}"):
        shutil.copy(os.path.join(d, "{resume_file}"), f"{{WORK}}/data/{resume_file}")
        print("Chạy tiếp từ", os.path.join(d, "{resume_file}"))
print("Bản code {version}:", sorted(os.listdir(WORK)), os.listdir(f"{{WORK}}/data"))
""")


def vllm_cell(cells) -> None:
    code(cells, """
# Ô 3 – Cài vLLM và bật server kiểu OpenAI (lần đầu mất ~5–10 phút: cài thư viện + tải model)
!pip install -q vllm
# vLLM kéo PyTorch bản CUDA mới, lệch với TorchAudio có sẵn của Kaggle → transformers nạp TorchAudio là lỗi.
# Không cần xử lý âm thanh nên gỡ đi.
!pip uninstall -y -q torchaudio
import torch
print("torch", torch.__version__, "| CUDA", torch.version.cuda, "| GPU dùng được:", torch.cuda.is_available())
assert torch.cuda.is_available(), "PyTorch không thấy GPU (driver Kaggle cũ hơn bản CUDA của PyTorch?) — gửi dòng trên"
import subprocess, time, urllib.request

log = open("/kaggle/working/vllm.log", "w")
server = subprocess.Popen(
    ["python", "-m", "vllm.entrypoints.openai.api_server", "--model", MODEL, "--port", str(PORT),
     "--tensor-parallel-size", str(TP), "--dtype", "half",          # T4 không có bfloat16
     "--max-model-len", "8192", "--gpu-memory-utilization", "0.92"],
    stdout=log, stderr=subprocess.STDOUT)
ready = False
for i in range(180):
    try:
        urllib.request.urlopen(f"http://localhost:{PORT}/v1/models", timeout=5)
        ready = True
        print(f"Server sẵn sàng sau {i * 10} giây"); break
    except Exception:
        if server.poll() is not None:
            break  # vLLM đã dừng: in log bên dưới
        time.sleep(10)
log.flush()
if not ready:
    print("".join(open("/kaggle/working/vllm.log", encoding="utf-8", errors="replace").readlines()[-60:]))
    raise RuntimeError("vLLM không chạy được — gửi 60 dòng log ở trên")
""")


def save(name: str, cells: list, version: str) -> None:
    out = HERE / name
    nb = {"cells": cells, "nbformat": 4, "nbformat_minor": 5,
          "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                       "language_info": {"name": "python"}}}
    out.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"OK {out} (bản code {version}, {out.stat().st_size // 1024} KB)")


def generate_notebook() -> None:
    data, version = payload(["common.py", "generate.py", "check.py", "seeds.json", "system_prompt.txt",
                             "data/scan_inputs.jsonl"])
    cells = []
    md(cells, f"""
# PhishGuard – Sinh bản nháp dữ liệu chat bằng Qwen3 (Giai đoạn 2) · bản code `{version}`

**Trước khi chạy** (khung bên phải của Kaggle → *Settings*): *Accelerator* **GPU T4 x2**, *Internet* **On**.
Không cần thêm dataset: mã nguồn và dữ liệu đã nhúng sẵn trong ô 2.

Chạy lần lượt từng ô. Ô 4 mặc định `LIMIT = 20` để **thử trước** (rải đều 5 nhóm): xem chất lượng ở ô 5,
ổn rồi đặt `LIMIT = 0` và chạy lại ô 4 (mẫu đã có được giữ, không sinh lại).

Kết quả: `/kaggle/working/drafts.jsonl` → tải về (khung *Output* bên phải), chép vào `training/chat_data/data/`.
Phiên Kaggle tối đa ~12 giờ; nên tải `drafts.jsonl` về định kỳ. **Chạy tiếp** lần sau: *Add Input* → *Upload*
file `drafts.jsonl` đã tải về, ô 2 sẽ tự nạp lại.
""")
    code(cells, """
# Ô 1 – Cấu hình
MODEL = "Qwen/Qwen3-14B-AWQ"  # model sinh nháp. Kiểm tra trên huggingface.co/Qwen: bản Instruct mới nhất có AWQ,
                              # giấy phép Apache 2.0. Hết VRAM thì đổi "Qwen/Qwen3-8B-AWQ".
TP = 2           # số GPU (T4 x2)
WORKERS = 32     # số yêu cầu gửi song song (vLLM tự gộp lại xử lý)
PORT = 8000
""")
    extract_cell(cells, data, version, "drafts.jsonl")
    vllm_cell(cells)
    code(cells, """
# Ô 4 – Sinh bản nháp (LIMIT = 20 để thử; ổn rồi đặt 0 và chạy lại ô này)
LIMIT = 20
ARGS = f"--base-url http://localhost:{PORT}/v1 --model {MODEL} --workers {WORKERS} --no-think --temperature 0.8"
if LIMIT:
    ARGS += f" --limit {LIMIT}"
!cd $WORK && python generate.py $ARGS
!cp $WORK/data/drafts.jsonl /kaggle/working/drafts.jsonl
""")
    code(cells, """
# Ô 5 – Thống kê + xem vài mẫu
!cd $WORK && python check.py data/drafts.jsonl
import json, random
rows = [json.loads(l) for l in open(f"{WORK}/data/drafts.jsonl", encoding="utf-8")]
for r in random.sample(rows, min(3, len(rows))):
    print("=" * 80, "\\n", r["id"], r.get("flags"))
    for m in r["messages"]:
        print(f"--- {m['role']}:\\n{m['content'][:1200]}")
""")
    save("generate_drafts.ipynb", cells, version)


def judge_notebook() -> None:
    data, version = payload(["common.py", "generate.py", "judge.py", "system_prompt.txt", "data/to_review.jsonl"])
    cells = []
    md(cells, f"""
# PhishGuard – Model lớn chấm sơ bộ bản nháp (Giai đoạn 2) · bản code `{version}`

Model chấm (mặc định **Qwen3-32B**, lớn hơn model đã sinh nháp) cho mỗi mẫu điểm 1–5 + lỗi + gợi ý sửa.
Người duyệt đọc kỹ mẫu điểm thấp trước (`review.html`); model chấm **không thay** người duyệt.

**Trước khi chạy**: *Accelerator* **GPU T4 x2**, *Internet* **On**. Không cần dataset (dữ liệu nhúng trong ô 2).
Ô 4 mặc định `LIMIT = 30` để **thử trước**; ổn rồi đặt `LIMIT = 0` và chạy lại ô 4.

Kết quả: `/kaggle/working/judged.jsonl` → tải về, chép vào `training/chat_data/data/`. **Chạy tiếp** sau khi bị
ngắt: *Add Input* → *Upload* file `judged.jsonl` đã tải về, ô 2 tự nạp lại.
""")
    code(cells, """
# Ô 1 – Cấu hình
MODEL = "Qwen/Qwen3-32B-AWQ"  # model chấm: nên LỚN HƠN model sinh nháp (Qwen3-14B) để bắt được lỗi của nó.
                              # vLLM báo thiếu bộ nhớ thì đổi "Qwen/Qwen3-14B-AWQ" (yếu hơn nhưng vẫn có ích).
TP = 2
WORKERS = 32
PORT = 8000
""")
    extract_cell(cells, data, version, "judged.jsonl")
    vllm_cell(cells)
    code(cells, """
# Ô 4 – Chấm (LIMIT = 30 để thử, rải đều cả file; ổn rồi đặt 0 và chạy lại ô này)
LIMIT = 30
ARGS = f"--base-url http://localhost:{PORT}/v1 --model {MODEL} --workers {WORKERS} --no-think"
if LIMIT:
    ARGS += f" --limit {LIMIT}"
!cd $WORK && python judge.py $ARGS
!cp $WORK/data/judged.jsonl /kaggle/working/judged.jsonl
""")
    code(cells, """
# Ô 5 – Phân bố điểm theo nhóm + xem vài mẫu điểm thấp
import json, collections, random
rows = [json.loads(l) for l in open(f"{WORK}/data/judged.jsonl", encoding="utf-8")]
by = collections.defaultdict(collections.Counter)
for r in rows:
    by[r["category"]][r["judge"]["score"]] += 1
for c, cnt in by.items():
    print(f"{c:14}", {s: cnt[s] for s in range(1, 6)})
low = [r for r in rows if r["judge"]["score"] <= 3]
for r in random.sample(low, min(3, len(low))):
    print("=" * 80, "\\n", r["id"], "→", r["judge"])
    for m in r["messages"]:
        print(f"--- {m['role']}:\\n{m['content'][:800]}")
""")
    save("judge_drafts.ipynb", cells, version)


def finetune_notebook() -> None:
    files = ["data/train.jsonl", "data/val.jsonl", "data/test.jsonl"]
    if not all((SRC / f).exists() for f in files):
        print("Bỏ qua finetune.ipynb: chưa có train/val/test (chạy check.py data/final.jsonl --split).")
        return
    data, version = payload(["system_prompt.txt", *files])
    cells = []
    md(cells, f"""
# PhishGuard – Fine-tune trợ lý chat (Giai đoạn 3) · bản code `{version}`

QLoRA 4-bit bằng Unsloth trên **Qwen3-4B-Instruct-2507** (Apache 2.0) → file GGUF Q4_K_M chạy bằng LM Studio.

**Trước khi chạy**: *Accelerator* **GPU T4 x2** (chỉ dùng 1 GPU), *Internet* **On**. Không cần dataset.
Nên chạy bằng **Save Version → Save & Run All**: tự chạy một mạch trên máy chủ, tắt máy vẫn được và file được giữ lại.
(Chạy từng ô thì phải tải file về ngay: Kaggle tắt phiên khi để yên và xóa `/kaggle/working`.)
Kết quả nằm trong `/kaggle/working/ketqua/`.
""")
    code(cells, f"""
# Ô 1 – Cấu hình + dữ liệu (nhúng sẵn, bản {version})
import os
os.environ["CUDA_VISIBLE_DEVICES"] = "0"   # Unsloth chạy 1 GPU; phải đặt trước khi nạp torch
import base64, io, json, zipfile

MODEL = "unsloth/Qwen3-4B-Instruct-2507"
EPOCHS, LR, RANK, BATCH, GRAD_ACCUM, MAX_LEN, SEED = 2, 2e-4, 16, 2, 4, 2048, 3407
WORK, OUT, TMP = "/kaggle/working/chat_data", "/kaggle/working/ketqua", "/kaggle/temp"  # TMP: chỗ chứa file tạm lớn
for d in (WORK, OUT, TMP):
    os.makedirs(d, exist_ok=True)
PAYLOAD = "{data}"
zipfile.ZipFile(io.BytesIO(base64.b64decode(PAYLOAD))).extractall(WORK)
load = lambda n: [json.loads(l) for l in open(f"{{WORK}}/data/{{n}}.jsonl", encoding="utf-8")]
train, val, test = load("train"), load("val"), load("test")
SYSTEM = open(f"{{WORK}}/system_prompt.txt", encoding="utf-8").read().strip()
print("Bản code {version}:", len(train), "train |", len(val), "val |", len(test), "test")
""")
    code(cells, """
# Ô 2 – Cài thư viện (theo notebook chính thức của Unsloth, giữ PyTorch có sẵn của Kaggle). Phải hiện "KIỂM TRA OK"
!pip install -q unsloth
!pip install -q --no-deps --upgrade "torchao>=0.16.0"
!pip install -q transformers==4.57.6
!pip install -q --no-deps trl==0.22.2
# Kaggle dùng PyTorch CUDA 13; mslk/xformers bản CUDA 12 làm hỏng lúc nạp torchao. Cả hai đều không bắt buộc → gỡ.
!pip uninstall -y -q mslk xformers
!python -c "import unsloth, torch, bitsandbytes, trl; print('KIỂM TRA OK | torch', torch.__version__, '| GPU:', torch.cuda.is_available())" 2>&1 | tail -n 5
""")
    code(cells, """
# Ô 3 – Nạp model + gắn LoRA + chuẩn bị dữ liệu
from unsloth import FastLanguageModel
from unsloth.chat_templates import get_chat_template
import torch
from datasets import Dataset

model, tokenizer = FastLanguageModel.from_pretrained(model_name=MODEL, max_seq_length=MAX_LEN, load_in_4bit=True)
model = FastLanguageModel.get_peft_model(
    model, r=RANK, lora_alpha=RANK, lora_dropout=0, bias="none", random_state=SEED,
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    use_gradient_checkpointing="unsloth")
tokenizer = get_chat_template(tokenizer, chat_template="qwen3-instruct")

to_text = lambda rows: Dataset.from_list(
    [{"text": tokenizer.apply_chat_template(r["messages"], tokenize=False, add_generation_prompt=False)} for r in rows])
train_ds, val_ds = to_text(train), to_text(val)
print("Mẫu dài nhất:", max(len(tokenizer(t)["input_ids"]) for t in train_ds["text"]), "token (giới hạn", MAX_LEN, ")")
print(train_ds[0]["text"][-700:])

# Kaggle vẫn để lộ 2 GPU dù đã đặt CUDA_VISIBLE_DEVICES; khóa còn 1 để Trainer không tự chia model ra 2 GPU.
torch.cuda.device_count = lambda: 1
from trl import SFTConfig
n_gpu = SFTConfig(output_dir=f"{TMP}/thu", report_to="none").n_gpu
devices = {str(p.device) for p in model.parameters()}
print("Số GPU dùng để train:", n_gpu, "| Model nằm ở:", devices)
assert n_gpu == 1 and devices == {"cuda:0"}, "Phải train trên đúng 1 GPU"
""")
    code(cells, """
# Ô 4 – Model GỐC trả lời tập test (để so sánh trước/sau). LoRA chưa học nên model lúc này y như bản gốc.
import time

def answer_all(rows, batch=8):
    FastLanguageModel.for_inference(model)
    tokenizer.padding_side = "left"
    out, t0 = [], time.time()
    for i in range(0, len(rows), batch):
        prompts = [tokenizer.apply_chat_template([{"role": "system", "content": SYSTEM}] + r["messages"][:-1],
                                                 tokenize=False, add_generation_prompt=True) for r in rows[i:i + batch]]
        enc = tokenizer(prompts, return_tensors="pt", padding=True).to("cuda")
        with torch.no_grad():
            gen = model.generate(**enc, max_new_tokens=512, do_sample=False, use_cache=True)
        out += [t.strip() for t in tokenizer.batch_decode(gen[:, enc["input_ids"].shape[1]:], skip_special_tokens=True)]
        print(f"{len(out)}/{len(rows)} ({time.time() - t0:.0f} giây)", flush=True)
    tokenizer.padding_side = "right"
    return out

base_answers = answer_all(test)
json.dump(base_answers, open(f"{OUT}/base_answers.json", "w", encoding="utf-8"), ensure_ascii=False)
print(test[0]["messages"][-2]["content"][:500], "\\n→", base_answers[0])
""")
    code(cells, """
# Ô 5 – Fine-tune (ô lâu nhất)
from trl import SFTConfig, SFTTrainer
from unsloth.chat_templates import train_on_responses_only

FastLanguageModel.for_training(model)
trainer = SFTTrainer(
    model=model, tokenizer=tokenizer, train_dataset=train_ds, eval_dataset=val_ds,
    args=SFTConfig(
        dataset_text_field="text", output_dir=f"{TMP}/ckpt", num_train_epochs=EPOCHS, learning_rate=LR,
        per_device_train_batch_size=BATCH, gradient_accumulation_steps=GRAD_ACCUM, warmup_steps=10,
        lr_scheduler_type="linear", optim="adamw_8bit", weight_decay=0.001, logging_steps=10,
        per_device_eval_batch_size=2, eval_strategy="steps", eval_steps=100, fp16_full_eval=True,
        eval_accumulation_steps=4, prediction_loss_only=True, save_strategy="epoch", seed=SEED, report_to="none"))
# Chỉ tính loss trên lời trợ lý, không học lời người dùng và system prompt.
trainer = train_on_responses_only(trainer, instruction_part="<|im_start|>user\\n", response_part="<|im_start|>assistant\\n")
labels = [x for x in trainer.train_dataset[0]["labels"] if x != -100]
print("Phần được học của mẫu đầu:", tokenizer.decode(labels)[:300])
assert labels, "Không tìm thấy lời trợ lý trong mẫu"

before = trainer.evaluate()["eval_loss"]   # chạy trước khi train: có lỗi/hết bộ nhớ thì biết ngay
print("Loss trên tập val trước khi train:", round(before, 3))
t0 = time.time()
trainer.train()
minutes = (time.time() - t0) / 60
model.save_pretrained(f"{OUT}/lora"); tokenizer.save_pretrained(f"{OUT}/lora")

after = trainer.evaluate()["eval_loss"]
log = trainer.state.log_history
info = dict(model=MODEL, epochs=EPOCHS, lr=LR, lora_rank=RANK, batch=trainer.args.per_device_train_batch_size,
            grad_accum=trainer.args.gradient_accumulation_steps, max_len=MAX_LEN, seed=SEED,
            n_train=len(train), n_val=len(val), n_test=len(test), steps=trainer.state.global_step, minutes=round(minutes, 1),
            gpu=torch.cuda.get_device_name(0), vram_gb=round(torch.cuda.max_memory_reserved() / 1e9, 1),
            val_loss_before=before, val_loss_after=after)
json.dump({"info": info, "log": log}, open(f"{OUT}/train_log.json", "w"), indent=1)
import matplotlib.pyplot as plt
tr, ev = [x for x in log if "loss" in x], [x for x in log if "eval_loss" in x]
plt.plot([x["step"] for x in tr], [x["loss"] for x in tr], label="train")
plt.plot([x["step"] for x in ev], [x["eval_loss"] for x in ev], "o-", label="val")
plt.xlabel("step"); plt.ylabel("loss"); plt.legend(); plt.savefig(f"{OUT}/loss.png", dpi=150); plt.show()
print(info)
print("Val loss theo step:", [(x["step"], round(x["eval_loss"], 3)) for x in ev])
""")
    code(cells, """
# Ô 6 – Model ĐÃ fine-tune trả lời tập test + xem 5 mẫu (mỗi nhóm 1 mẫu)
new_answers = answer_all(test)
with open(f"{OUT}/test_answers.jsonl", "w", encoding="utf-8") as f:
    for r, b, n in zip(test, base_answers, new_answers):
        f.write(json.dumps({"id": r["id"], "category": r["category"], "messages": r["messages"], "base": b, "finetuned": n},
                           ensure_ascii=False) + "\\n")
seen = set()
for r, b, n in zip(test, base_answers, new_answers):
    if r["category"] not in seen:
        seen.add(r["category"])
        print("=" * 80, f"\\n[{r['id']}] HỎI: {r['messages'][-2]['content'][:700]}\\n--- GỐC: {b[:700]}\\n--- FINE-TUNE: {n[:700]}")
""")
    code(cells, """
# Ô 7 – Xuất GGUF Q4_K_M (gộp LoRA, chuyển đổi, nén). File tạm nằm ở TMP, chỉ chép bản cuối ra OUT.
import builtins, shutil, traceback
from pathlib import Path
shutil.make_archive("/kaggle/working/lora", "zip", OUT, "lora")  # bản LoRA dự phòng, làm trước
builtins.input = lambda *a, **k: ""   # Save & Run All không có bàn phím: nếu thư viện hỏi "nhấn Enter" thì tự trả lời
os.chdir(TMP)
try:
    model.save_pretrained_gguf(f"{TMP}/phishguard", tokenizer, quantization_method="q4_k_m")
    found = sorted((p for p in Path(TMP).rglob("*.gguf") if "q4_k_m" in p.name.lower()), key=lambda p: p.stat().st_mtime)
    assert found, f"Không thấy file GGUF: {[str(p) for p in Path(TMP).rglob('*.gguf')][:10]}"
    dst = f"{OUT}/phishguard-qwen3-4b-Q4_K_M.gguf"
    shutil.copy(found[-1], dst)
    print("XONG:", dst, round(os.path.getsize(dst) / 1e9, 2), "GB")
except Exception:   # không để lỗi ở bước cuối làm hỏng cả lần chạy: LoRA và test_answers vẫn được giữ
    traceback.print_exc()
    print("LỖI XUẤT GGUF – lora.zip vẫn còn, không phải train lại")
""")
    save("finetune.ipynb", cells, version)


if __name__ == "__main__":
    generate_notebook()
    judge_notebook()
    finetune_notebook()
