"""Tencent HAI GPU mode. Inference is offline on the instance, never a paid API fallback."""
from functools import lru_cache
from pathlib import Path
import json
from .settings import ROOT, setting

MODEL = "Hunyuan-4B-Instruct"
REPO = "Tencent-Hunyuan/" + MODEL


def model_dir():
    return Path(setting("HAI_MODEL_DIR", str(ROOT / "weights" / MODEL))).expanduser()


def configured():
    directory = model_dir()
    try:
        config = json.loads((directory / "config.json").read_text(encoding="utf-8"))
        if (config.get("model_type"), config.get("hidden_size"), config.get("num_hidden_layers")) != ("hunyuan_v1_dense", 3072, 36):
            return False
        if not all((directory / filename).is_file() for filename in ("tokenizer_config.json", "tokenizer.json")):
            return False
        index = directory / "model.safetensors.index.json"
        shards = set(json.loads(index.read_text(encoding="utf-8"))["weight_map"].values()) if index.exists() else {"model.safetensors"}
        return bool(shards) and all((directory / name).is_file() for name in shards)
    except (OSError, KeyError, ValueError, AttributeError, TypeError):
        return False


@lru_cache(maxsize=1)
def load_model(directory):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    if not torch.cuda.is_available():
        raise RuntimeError("需要启用 CUDA 的 PyTorch 环境。")
    # A Tesla T4 advertises emulated BF16 in PyTorch 2.6. Prefer its native FP16.
    dtype = torch.bfloat16 if torch.cuda.get_device_capability(0)[0] >= 8 else torch.float16
    options = dict(local_files_only=True, trust_remote_code=False)
    tokenizer = AutoTokenizer.from_pretrained(directory, **options)
    model = AutoModelForCausalLM.from_pretrained(
        directory, dtype=dtype, use_safetensors=True, **options
    ).to("cuda:0").eval()
    return torch, tokenizer, model


def generate(messages, max_tokens):
    torch, tokenizer, model = load_model(model_dir())
    with torch.inference_mode():
        ids = tokenizer.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True, return_tensors="pt",
            enable_thinking=False
        ).to(model.device)
        if ids.shape[1] > 8192:
            raise ValueError("输入超长")
        output = model.generate(ids, attention_mask=torch.ones_like(ids), max_new_tokens=max_tokens,
                                do_sample=False, temperature=None, top_p=None, top_k=None, max_time=90)
        content = tokenizer.decode(output[0, ids.shape[1]:], skip_special_tokens=True)
        return content, int(output.shape[1]), torch.cuda.get_device_name(0)
