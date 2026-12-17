import io
import json
import urllib.error

import pytest

from airbloom.rag import llm as L

KEY = "AIzaRAHASIA123"


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.fixture
def captured(monkeypatch):
    calls = []

    def install(payload=None, exc=None):
        def fake_urlopen(req, timeout=None):
            calls.append(req)
            if exc:
                raise exc
            return FakeResp(json.dumps(payload).encode("utf-8"))
        monkeypatch.setattr(L.urllib.request, "urlopen", fake_urlopen)
        return calls
    return install


def test_ollama_request_shape_and_parse(captured):
    calls = captured({"message": {"role": "assistant", "content": "Siram pagi hari [1]."}})
    out = L.OllamaLLM("qwen2.5:3b").generate("aturan", "pertanyaan")
    assert out == "Siram pagi hari [1]."
    body = json.loads(calls[0].data)
    assert calls[0].full_url == "http://localhost:11434/api/chat"
    assert body["model"] == "qwen2.5:3b" and body["stream"] is False
    assert [m["role"] for m in body["messages"]] == ["system", "user"]


def test_gemini_request_uses_header_not_url(captured):
    calls = captured({"candidates": [{"content": {"parts": [{"text": "Jawaban"}]}}]})
    assert L.GeminiLLM(KEY, "gemini-flash-latest").generate("aturan", "tanya") == "Jawaban"
    req = calls[0]
    assert KEY not in req.full_url
    assert req.get_header("X-goog-api-key") == KEY
    body = json.loads(req.data)
    assert body["systemInstruction"]["parts"][0]["text"] == "aturan"
    assert body["contents"][0]["parts"][0]["text"] == "tanya"


def test_gemini_error_hides_key(captured):
    err = urllib.error.HTTPError("https://x", 400, f"bad key {KEY}", {}, io.BytesIO(f"API key {KEY} invalid".encode()))
    captured(exc=err)
    with pytest.raises(L.LLMUnavailable) as e:
        L.GeminiLLM(KEY).generate("a", "b")
    assert KEY not in str(e.value)


def test_connection_refused_raises_unavailable(captured):
    captured(exc=urllib.error.URLError(ConnectionRefusedError(10061, "refused")))
    with pytest.raises(L.LLMUnavailable):
        L.OllamaLLM().generate("a", "b")


def test_bad_json_raises_unavailable(captured):
    captured({"tidak": "sesuai"})
    with pytest.raises(L.LLMUnavailable):
        L.OllamaLLM().generate("a", "b")


def test_get_llm_reads_env_and_dotenv(tmp_path, monkeypatch):
    for k in ("AIRBLOOM_LLM", "GEMINI_API_KEY", "GEMINI_MODEL", "OLLAMA_MODEL"):
        monkeypatch.delenv(k, raising=False)
    env = tmp_path / ".env"
    env.write_text(f"# komentar\nGEMINI_API_KEY={KEY}\nAIRBLOOM_LLM=gemini\n", encoding="utf-8")
    llm = L.get_llm(env_path=env)
    assert isinstance(llm, L.GeminiLLM) and llm.name == "gemini:gemini-flash-latest"
    monkeypatch.setenv("AIRBLOOM_LLM", "none")  # env yang sudah ada menang atas .env
    assert L.get_llm(env_path=env) is None
    assert isinstance(L.get_llm("ollama", env_path=env), L.OllamaLLM)


def test_chain_order_primary_then_backup(tmp_path, monkeypatch):
    for k in ("AIRBLOOM_LLM", "GEMINI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    env = tmp_path / ".env"
    env.write_text(f"GEMINI_API_KEY={KEY}\n", encoding="utf-8")
    assert [x.name.split(":")[0] for x in L.get_llm_chain(env_path=env)] == ["ollama", "gemini"]
    assert [x.name.split(":")[0] for x in L.get_llm_chain(env_path=tmp_path / "tidak-ada")] == ["ollama"]
    monkeypatch.setenv("AIRBLOOM_LLM", "none")
    assert L.get_llm_chain(env_path=env) == []


def test_empty_reply_raises_unavailable(captured):
    captured({"candidates": [{"content": {"parts": []}}]})
    with pytest.raises(L.LLMUnavailable):
        L.GeminiLLM(KEY).generate("a", "b")
    captured({"message": {"content": "  "}})
    with pytest.raises(L.LLMUnavailable):
        L.OllamaLLM().generate("a", "b")


def test_bad_url_raises_unavailable():
    with pytest.raises(L.LLMUnavailable):
        L.OllamaLLM(url="localhost:11434").generate("a", "b")


def test_dotenv_bom_and_inline_comment(tmp_path, monkeypatch):
    for k in ("GEMINI_API_KEY", "AIRBLOOM_LLM"):
        monkeypatch.delenv(k, raising=False)
    env = tmp_path / ".env"
    env.write_text(f"GEMINI_API_KEY={KEY}  # kunci server\nAIRBLOOM_LLM=gemini\n", encoding="utf-8-sig")
    assert L.load_env(env)["GEMINI_API_KEY"] == KEY
    monkeypatch.setenv("AIRBLOOM_LLM", "")  # env kosong tidak boleh menimpa .env
    assert L.load_env(env)["AIRBLOOM_LLM"] == "gemini"


def test_backup_can_be_disabled(tmp_path, monkeypatch):
    for k in ("AIRBLOOM_LLM", "GEMINI_API_KEY", "AIRBLOOM_LLM_BACKUP"):
        monkeypatch.delenv(k, raising=False)
    env = tmp_path / ".env"
    env.write_text(f"GEMINI_API_KEY={KEY}\nAIRBLOOM_LLM_BACKUP=none\n", encoding="utf-8")
    assert [x.name.split(":")[0] for x in L.get_llm_chain(env_path=env)] == ["ollama"]


def test_default_local_brain_is_7b(tmp_path, monkeypatch):
    for k in ("AIRBLOOM_LLM", "OLLAMA_MODEL"):
        monkeypatch.delenv(k, raising=False)
    assert L.get_llm("ollama", env_path=tmp_path / "tidak-ada").name == "ollama:qwen2.5:7b"
    assert L.OllamaLLM().name == "ollama:qwen2.5:7b"
