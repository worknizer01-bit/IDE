"""Offline local LLM runtime with strict context-window budgeting."""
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
        self.n_ctx = int(n_ctx)
        if not self.model_file.is_file():
            raise FileNotFoundError(
                f"Offline AI model not found: {self.model_file}. Extract the complete portable package, including its models folder."
            )
        try:
            from llama_cpp import Llama
        except ImportError as exc:
            raise RuntimeError("The offline AI runtime is missing. Rebuild or reinstall the complete portable package.") from exc
        try:
            self.llm = Llama(
                model_path=str(self.model_file),
                n_ctx=self.n_ctx,
                n_threads=n_threads or max(2, min(8, (os.cpu_count() or 4) - 1)),
                n_gpu_layers=0,
                verbose=False,
            )
        except OSError as exc:
            if getattr(exc, "winerror", None) == 0xC000001D or "0xc000001d" in str(exc).lower():
                raise RuntimeError(
                    "The bundled AI runtime uses CPU instructions unsupported by this processor "
                    "(Windows error 0xC000001D). Install a build made with the generic x86-64 CPU "
                    "backend; do not use an AVX/AVX2-only runtime."
                ) from exc
            raise

    def _prompt(self, instruction, source_text):
        return (
            "You are an experienced IT documentation analyst. Work only from the supplied source. "
            "Do not invent systems, owners, approvals, IP addresses, credentials, or process steps. "
            "Mark missing information as 'Not specified'. Preserve important distinctions and identify assumptions. "
            "Do not reproduce passwords, API keys, tokens, private keys, or other secret values; replace them with [SENSITIVE VALUE OMITTED]. "
            "Return clear, structured Markdown.\n\n"
            f"TASK:\n{instruction.strip()}\n\n"
            f"SOURCE DOCUMENTATION:\n{source_text}\n\n"
            "Provide the requested deliverable now. /no_think"
        )

    def run(self, instruction, source_text, max_tokens=1200, on_token=None):
        """Run within the actual model context; optionally stream generated text chunks."""
        source = str(source_text or "")
        max_tokens = max(128, min(int(max_tokens), self.n_ctx - 1024))
        reserve = 384  # chat-template and tokenizer-boundary safety margin
        while True:
            prompt = self._prompt(instruction, source)
            token_count = len(self.llm.tokenize(prompt.encode("utf-8"), add_bos=True))
            available = self.n_ctx - max_tokens - reserve
            if token_count <= available:
                break
            if not source:
                raise ValueError(
                    f"Prompt needs {token_count + max_tokens + reserve} tokens but model context is {self.n_ctx}. "
                    "Shorten the task instructions or use a model with a larger context window."
                )
            ratio = max(0.1, min(0.8, available / max(token_count, 1) * 0.88))
            new_length = int(len(source) * ratio)
            if new_length >= len(source):
                new_length = len(source) - 1
            source = source[:max(0, new_length)]

        kwargs = dict(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=max_tokens,
        )
        if on_token is None:
            result = self.llm.create_chat_completion(**kwargs)
            return result["choices"][0]["message"]["content"].strip()

        pieces = []
        for chunk in self.llm.create_chat_completion(**kwargs, stream=True):
            choices = chunk.get("choices") or []
            if not choices:
                continue
            delta = choices[0].get("delta") or {}
            piece = delta.get("content") or ""
            if piece:
                pieces.append(piece)
                on_token(piece)
        return "".join(pieces).strip()
