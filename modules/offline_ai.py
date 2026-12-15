"""Offline local LLM runtime. No network calls are made by this module."""
from pathlib import Path
import os

MODEL_FILENAME = "Qwen3-4B-Q4_K_M.gguf"


def application_root():
    import sys
    return Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent


def model_path():
    root = application_root()
    candidates = [root / "models" / MODEL_FILENAME, root / "_internal" / "models" / MODEL_FILENAME]
    return next((p for p in candidates if p.is_file()), candidates[0])


class OfflineAI:
    def __init__(self, model_file=None, n_ctx=8192, n_threads=None):
        self.model_file = Path(model_file) if model_file else model_path()
        if not self.model_file.is_file():
            raise FileNotFoundError(
                f"Offline AI model not found: {self.model_file}. Extract the complete portable package, including its models folder."
            )
        try:
            from llama_cpp import Llama
        except ImportError as exc:
            raise RuntimeError("The offline AI runtime is missing. Rebuild or reinstall the complete portable package.") from exc
        self.llm = Llama(
            model_path=str(self.model_file),
            n_ctx=n_ctx,
            n_threads=n_threads or max(2, min(8, (os.cpu_count() or 4) - 1)),
            n_gpu_layers=0,
            verbose=False,
        )

    def run(self, instruction, source_text, max_tokens=1800):
        prompt = (
            "You are an experienced IT documentation analyst. Work only from the supplied source. "
            "Do not invent systems, owners, approvals, IP addresses, credentials, or process steps. "
            "Mark missing information as 'Not specified'. Preserve important distinctions and identify assumptions. "
            "Do not reproduce passwords, API keys, tokens, private keys, or other secret values; replace them with [SENSITIVE VALUE OMITTED]. "
            "Return clear, structured Markdown.\n\n"
            f"TASK:\n{instruction.strip()}\n\n"
            f"SOURCE DOCUMENTATION:\n{source_text}\n\n"
            "Provide the requested deliverable now. /no_think"
        )
        result = self.llm.create_chat_completion(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=max_tokens,
        )
        return result["choices"][0]["message"]["content"].strip()
