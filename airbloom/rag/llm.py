"""Dua "otak" yang bisa ditukar: lokal (Ollama) dan API (Gemini). Dipilih lewat env AIRBLOOM_LLM di server."""
import http.client
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class LLMUnavailable(Exception):
    pass


def _post(url: str, body: dict, headers: dict, timeout: float, what: str) -> dict:
    try:
        req = urllib.request.Request(url, json.dumps(body).encode("utf-8"),
                                     {"Content-Type": "application/json", **headers}, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    # Pesan error sengaja tidak menyertakan isi respons: bisa memuat API key.
    except urllib.error.HTTPError as e:
        raise LLMUnavailable(f"{what} menolak permintaan (HTTP {e.code}).") from None
    except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException, ValueError):
        raise LLMUnavailable(f"{what} tidak bisa dihubungi.") from None
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise LLMUnavailable(f"{what} mengirim jawaban yang tidak bisa dibaca.") from None


def _nonempty(text: str, what: str) -> str:
    if not text.strip():
        raise LLMUnavailable(f"{what} mengirim jawaban kosong.")
    return text.strip()


class OllamaLLM:
    def __init__(self, model: str = "qwen2.5:7b", url: str = "http://localhost:11434", timeout: float = 120):
        self.model, self.url, self.timeout = model, url.rstrip("/"), timeout
        self.name = f"ollama:{model}"

    def generate(self, system: str, prompt: str) -> str:
        body = {"model": self.model, "stream": False, "options": {"temperature": 0.2},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
        data = _post(f"{self.url}/api/chat", body, {}, self.timeout, "Ollama")
        try:
            return _nonempty(data["message"]["content"], "Ollama")
        except (KeyError, TypeError, AttributeError):
            raise LLMUnavailable("Ollama mengirim jawaban yang tidak lengkap.") from None


class GeminiLLM:
    def __init__(self, api_key: str, model: str = "gemini-flash-latest", timeout: float = 60):
        self._key, self.model, self.timeout = api_key, model, timeout
        self.name = f"gemini:{model}"

    def __repr__(self):  # jangan pernah menampilkan key
        return f"GeminiLLM({self.model!r})"

    def generate(self, system: str, prompt: str) -> str:
        body = {"systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.2}}
        data = _post(GEMINI_URL.format(model=self.model), body, {"x-goog-api-key": self._key}, self.timeout, "Gemini")
        try:
            text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        except (KeyError, IndexError, TypeError, AttributeError):
            raise LLMUnavailable("Gemini tidak mengirim jawaban (mungkin diblokir atau kuota habis).") from None
        return _nonempty(text, "Gemini")


def load_env(path: Path | None = None) -> dict:
    """Isi .env (KEY=VALUE) lalu ditimpa env proses yang sudah ada. os.environ tidak diubah."""
    path = Path(path) if path else ROOT / ".env"
    values = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():  # -sig: .env dari Notepad ber-BOM
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                v = re.split(r"\s+#", v, maxsplit=1)[0]  # komentar di ujung baris
                values[k.strip()] = v.strip().strip('"').strip("'")
    return values | {k: v for k, v in os.environ.items()
                     if v and (k in values or k.startswith(("AIRBLOOM_", "GEMINI_", "OLLAMA_")))}


def _make(choice: str, env: dict):
    if choice == "ollama":
        return OllamaLLM(env.get("OLLAMA_MODEL", "qwen2.5:7b"), env.get("OLLAMA_URL", "http://localhost:11434"))
    if choice == "gemini" and env.get("GEMINI_API_KEY"):
        return GeminiLLM(env["GEMINI_API_KEY"], env.get("GEMINI_MODEL", "gemini-flash-latest"))
    return None


def get_llm(choice: str | None = None, env_path: Path | None = None):
    env = load_env(env_path)
    return _make((choice or env.get("AIRBLOOM_LLM", "ollama")).lower(), env)


def get_llm_chain(env_path: Path | None = None) -> list:
    """Otak utama lalu cadangan yang tersedia. AIRBLOOM_LLM=none → [] (hanya potongan panduan)."""
    env = load_env(env_path)
    primary = env.get("AIRBLOOM_LLM", "ollama").lower()
    if primary == "none":
        return []
    # AIRBLOOM_LLM_BACKUP=none: jangan pernah pindah ke otak lain (mis. agar data tidak keluar komputer)
    backups = [] if env.get("AIRBLOOM_LLM_BACKUP", "").lower() == "none" else ["ollama", "gemini"]
    order = [primary] + [c for c in backups if c != primary]
    return [x for x in (_make(c, env) for c in order) if x is not None]
