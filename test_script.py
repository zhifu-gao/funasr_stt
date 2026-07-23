import base64
import importlib.util
import sys
import types
from pathlib import Path

import numpy as np
import pytest

EXTENSION_DIR = Path(__file__).resolve().parent


def load_extension(monkeypatch):
    gradio = types.ModuleType("gradio")
    modules = types.ModuleType("modules")
    modules.shared = types.SimpleNamespace(gradio={"textbox": object()})
    monkeypatch.setitem(sys.modules, "gradio", gradio)
    monkeypatch.setitem(sys.modules, "modules", modules)

    script_path = EXTENSION_DIR / "script.py"
    spec = importlib.util.spec_from_file_location("funasr_stt_script", script_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_do_stt_passes_audio_language_and_isolated_cache(monkeypatch):
    module = load_extension(monkeypatch)
    audio = np.array([0.25, -0.25], dtype=np.float32)
    calls = []

    class FakeModel:
        def generate(self, **kwargs):
            calls.append(kwargs)
            return [{"text": "<|yue|><|NEUTRAL|><|Speech|><|woitn|>你好"}]

    monkeypatch.setattr(module, "get_funasr_model", lambda model_name, device: FakeModel())
    monkeypatch.setattr(module, "decode_audio", lambda value: audio)
    monkeypatch.setattr(module, "postprocess_text", lambda value: f"clean:{value}")

    text = module.do_stt(
        b"encoded audio",
        language="yue",
        model_name="iic/SenseVoiceSmall",
        device="cpu",
    )

    assert text == "clean:<|yue|><|NEUTRAL|><|Speech|><|woitn|>你好"
    assert np.array_equal(calls[0]["input"], audio)
    assert calls[0]["language"] == "yue"
    assert calls[0]["cache"] == {}
    assert calls[0]["use_itn"] is True


@pytest.mark.parametrize("result", [[], [{}], None])
def test_do_stt_rejects_missing_text(monkeypatch, result):
    module = load_extension(monkeypatch)

    class FakeModel:
        def generate(self, **kwargs):
            return result

    monkeypatch.setattr(module, "get_funasr_model", lambda model_name, device: FakeModel())
    monkeypatch.setattr(
        module, "decode_audio", lambda value: np.array([0.0], dtype=np.float32)
    )

    with pytest.raises(RuntimeError, match="did not return transcript text"):
        module.do_stt(b"audio", "auto", "iic/SenseVoiceSmall", "cpu")


def test_decode_audio_converts_wav_to_mono_16khz_float32(monkeypatch):
    module = load_extension(monkeypatch)
    calls = []

    class FakeAudio:
        raw_data = np.array([-16384, 16384], dtype=np.int16).tobytes()

        def set_channels(self, value):
            calls.append(("channels", value))
            return self

        def set_frame_rate(self, value):
            calls.append(("frame_rate", value))
            return self

        def set_sample_width(self, value):
            calls.append(("sample_width", value))
            return self

    pydub = types.ModuleType("pydub")
    pydub.AudioSegment = types.SimpleNamespace(
        from_file=lambda value: calls.append(("from_file", value.read()))
        or FakeAudio()
    )
    monkeypatch.setitem(sys.modules, "pydub", pydub)

    decoded = module.decode_audio(b"encoded audio")

    assert decoded.dtype == np.float32
    assert decoded.tolist() == [-0.5, 0.5]
    assert calls == [
        ("from_file", b"encoded audio"),
        ("channels", 1),
        ("frame_rate", 16000),
        ("sample_width", 2),
    ]


def test_model_loading_is_lazy_and_reuses_only_matching_configuration(monkeypatch):
    module = load_extension(monkeypatch)
    created = []

    class FakeAutoModel:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            created.append(self)

    funasr = types.ModuleType("funasr")
    funasr.AutoModel = FakeAutoModel
    monkeypatch.setitem(sys.modules, "funasr", funasr)
    torch = types.ModuleType("torch")
    torch.cuda = types.SimpleNamespace(
        is_available=lambda: False,
        empty_cache=lambda: None,
    )
    monkeypatch.setitem(sys.modules, "torch", torch)

    first = module.get_funasr_model("iic/SenseVoiceSmall", "cpu")
    second = module.get_funasr_model("iic/SenseVoiceSmall", "cpu")
    changed = module.get_funasr_model("local/model", "cpu")

    assert first is second
    assert changed is not first
    assert len(created) == 2
    assert created[0].kwargs == {
        "model": "iic/SenseVoiceSmall",
        "device": "cpu",
        "disable_update": True,
    }


def test_auto_transcribe_returns_multimodal_value_without_process_global_state(
    monkeypatch,
):
    module = load_extension(monkeypatch)
    calls = []
    monkeypatch.setattr(
        module,
        "do_stt",
        lambda audio, language, model_name, device: calls.append(
            (audio, language, model_name, device)
        )
        or "transcript",
    )
    payload = "data:audio/webm;base64," + base64.b64encode(b"recording").decode()

    chat_input = {"text": "old draft", "files": ["attachment.txt"]}

    assert module.auto_transcribe(
        payload, "zh", "iic/SenseVoiceSmall", "cpu", chat_input
    ) == {"text": "transcript", "files": ["attachment.txt"]}
    assert not hasattr(module, "input_hijack")
    assert not hasattr(module, "chat_input_modifier")
    assert calls[-1] == (b"recording", "zh", "iic/SenseVoiceSmall", "cpu")


def test_auto_transcribe_handles_empty_audio(monkeypatch):
    module = load_extension(monkeypatch)

    assert module.auto_transcribe(
        None,
        "auto",
        "iic/SenseVoiceSmall",
        "cpu",
        {"text": "draft", "files": ["attachment.txt"]},
    ) == {"text": "", "files": ["attachment.txt"]}


def test_extension_metadata_documents_runtime_contract():
    requirements = (EXTENSION_DIR / "requirements.txt").read_text(encoding="utf-8")
    readme = (EXTENSION_DIR / "README.md").read_text(encoding="utf-8")

    assert "funasr>=1.3.27" in requirements
    assert "pydub" in requirements
    assert "torchaudio" in requirements
    assert "--extensions funasr_stt" in readme
    assert "auto`, `zh`, `yue`, `en`, `ja`, and `ko" in readme
    assert "FFmpeg" in readme
    assert "Apache-2.0" in readme
