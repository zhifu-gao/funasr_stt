import base64
import importlib.util
import sys
import types
from pathlib import Path

import gradio as gr

EXTENSION_DIR = Path(__file__).resolve().parent


def load_extension(monkeypatch):
    modules = types.ModuleType("modules")
    modules.shared = types.SimpleNamespace(gradio={"textbox": object()})
    monkeypatch.setitem(sys.modules, "modules", modules)

    spec = importlib.util.spec_from_file_location(
        "funasr_stt_gradio_contract", EXTENSION_DIR / "script.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_recognizer_does_not_receive_chat_attachments(monkeypatch):
    module = load_extension(monkeypatch)
    monkeypatch.setattr(module, "do_stt", lambda *args: "transcript")
    payload = "data:audio/webm;base64," + base64.b64encode(b"recording").decode()

    value = module.auto_transcribe(
        payload,
        "auto",
        "iic/SenseVoiceSmall",
        "cpu",
    )
    assert value == "transcript"


def test_ui_builds_with_textgen_pinned_gradio(monkeypatch):
    module = load_extension(monkeypatch)

    with gr.Blocks() as demo:
        module.shared.gradio["textbox"] = gr.MultimodalTextbox()
        module.ui()

    config = demo.get_config_file()
    assert any(item["type"] == "multimodaltextbox" for item in config["components"])
    assert len(config["dependencies"]) == 6

    textbox = module.shared.gradio["textbox"]._id
    recognize, deliver = config["dependencies"][:2]
    assert textbox not in recognize["inputs"] + recognize["outputs"]
    assert deliver["trigger_after"] == recognize["id"]
    assert deliver["trigger_only_on_success"] is True
    assert "applyFunASRTranscript" in deliver["js"]
