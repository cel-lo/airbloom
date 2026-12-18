"""Dua "otak" yang bisa ditukar: lokal (Ollama) dan API (Gemini). Dipilih lewat env AIRBLOOM_LLM di server."""
import http.client
import json
import os
import re
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:{method}"


class LLMUnavailable(Exception):
    pass


@contextmanager
def _errors(what: str):
    try:
        yield
    # Pesan error sengaja tidak menyertakan isi respons: bisa memuat API key.
    except urllib.error.HTTPError as e:
        raise LLMUnavailable(f"{what} menolak permintaan (HTTP {e.code}).") from None
    except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException, ValueError):
        raise LLMUnavailable(f"{what} tidak bisa dihubungi.") from None


def _open(url: str, body: dict, headers: dict, timeout: float):
    req = urllib.request.Request(url, json.dumps(body).encode("utf-8"),
                                 {"Content-Type": "application/json", **headers}, method="POST")
    return urllib.request.urlopen(req, timeout=timeout)


def _post(url: str, body: dict, headers: dict, timeout: float, what: str) -> dict:
    with _errors(what), _open(url, body, headers, timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _lines(url: str, body: dict, headers: dict, timeout: float, what: str):
    """Baris-baris respons yang dikirim sedikit demi sedikit (NDJSON Ollama, SSE Gemini)."""
    with _errors(what), _open(url, body, headers, timeout) as r:
        for raw in r:
            line = raw.decode("utf-8").strip()
            if line:
                yield line


def _nonempty(text: str, what: str) -> str:
    if not text.strip():
        raise LLMUnavailable(f"{what} mengirim jawaban kosong.")
    return text.strip()


def _turns(history) -> list[tuple[str, str]]:
    """history: pasangan (pertanyaan, jawaban) sebelumnya, dari yang terlama."""
    return [(q, a) for q, a in history if q and a]


class OllamaLLM:
    def __init__(self, model: str = "qwen2.5:7b", url: str = "http://localhost:11434", timeout: float = 120,
                 keep_alive: str = "30m"):
        self.model, self.url, self.timeout, self.keep_alive = model, url.rstrip("/"), timeout, keep_alive
        self.name = f"ollama:{model}"

    def _body(self, system, prompt, history, stream: bool) -> dict:
        msgs = [{"role": "system", "content": system}]
        for q, a in _turns(history):
            msgs += [{"role": "user", "content": q}, {"role": "assistant", "content": a}]
        # keep_alive: model tetap di RAM, jadi pertanyaan berikutnya tidak menunggu model dimuat ulang
        return {"model": self.model, "stream": stream, "keep_alive": self.keep_alive, "options": {"temperature": 0.2},
                "messages": msgs + [{"role": "user", "content": prompt}]}

    def generate(self, system: str, prompt: str, history=()) -> str:
        data = _post(f"{self.url}/api/chat", self._body(system, prompt, history, False), {}, self.timeout, "Ollama")
        try:
            return _nonempty(data["message"]["content"], "Ollama")
        except (KeyError, TypeError, AttributeError):
            raise LLMUnavailable("Ollama mengirim jawaban yang tidak lengkap.") from None

    def stream(self, system: str, prompt: str, history=()):
        got = False
        for line in _lines(f"{self.url}/api/chat", self._body(system, prompt, history, True), {}, self.timeout, "Ollama"):
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                raise LLMUnavailable("Ollama mengirim jawaban yang tidak bisa dibaca.") from None
            if data.get("error"):
                raise LLMUnavailable("Ollama menolak permintaan.")
            piece = (data.get("message") or {}).get("content", "")
            if piece:
                got = True
                yield piece
        if not got:
            raise LLMUnavailable("Ollama mengirim jawaban kosong.")

    def warm(self) -> None:
        """Muat model ke RAM tanpa bertanya apa pun (pesan kosong), supaya pertanyaan pertama tidak lama."""
        _post(f"{self.url}/api/chat", {"model": self.model, "messages": [], "keep_alive": self.keep_alive},
              {}, self.timeout, "Ollama")


class GeminiLLM:
    def __init__(self, api_key: str, model: str = "gemini-flash-latest", timeout: float = 60):
        self._key, self.model, self.timeout = api_key, model, timeout
        self.name = f"gemini:{model}"

    def __repr__(self):  # jangan pernah menampilkan key
        return f"GeminiLLM({self.model!r})"

    def _body(self, system, prompt, history) -> dict:
        contents = []
        for q, a in _turns(history):
            contents += [{"role": "user", "parts": [{"text": q}]}, {"role": "model", "parts": [{"text": a}]}]
        return {"systemInstruction": {"parts": [{"text": system}]},
                "contents": contents + [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.2}}

    @staticmethod
    def _text(data) -> str:
        try:
            return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        except (KeyError, IndexError, TypeError, AttributeError):
            raise LLMUnavailable("Gemini tidak mengirim jawaban (mungkin diblokir atau kuota habis).") from None

    def generate(self, system: str, prompt: str, history=()) -> str:
        data = _post(GEMINI_URL.format(model=self.model, method="generateContent"),
                     self._body(system, prompt, history), {"x-goog-api-key": self._key}, self.timeout, "Gemini")
        return _nonempty(self._text(data), "Gemini")

    def stream(self, system: str, prompt: str, history=()):
        got = False
        url = GEMINI_URL.format(model=self.model, method="streamGenerateContent") + "?alt=sse"
        # batas per potongan, bukan total: Gemini yang sibuk dan diam lekas diganti Ollama
        for line in _lines(url, self._body(system, prompt, history), {"x-goog-api-key": self._key},
                           min(self.timeout, 20), "Gemini"):
            if not line.startswith("data:"):
                continue
            try:
                piece = self._text(json.loads(line[5:]))
            except json.JSONDecodeError:
                raise LLMUnavailable("Gemini mengirim jawaban yang tidak bisa dibaca.") from None
            if piece:
                got = True
                yield piece
        if not got:
            raise LLMUnavailable("Gemini mengirim jawaban kosong.")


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
        return OllamaLLM(env.get("OLLAMA_MODEL", "qwen2.5:7b"), env.get("OLLAMA_URL", "http://localhost:11434"),
                         keep_alive=env.get("OLLAMA_KEEP_ALIVE", "30m"))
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
