import base64
import gc
import io
import threading
from pathlib import Path

import gradio as gr
import numpy as np
from modules import shared

# Parameters can be customized in settings.yaml with the funasr_stt- prefix.
params = {
    'funasr_language': 'auto',
    'funasr_model': 'iic/SenseVoiceSmall',
    'funasr_device': 'auto',
    'auto_submit': True,
}

SUPPORTED_LANGUAGES = ['auto', 'zh', 'yue', 'en', 'ja', 'ko']
SUPPORTED_DEVICES = ['auto', 'cuda', 'cpu']

FUNASR_MODEL = None
FUNASR_MODEL_CONFIG = None
FUNASR_MODEL_LOCK = threading.RLock()


def resolve_device(device):
    if device not in SUPPORTED_DEVICES:
        raise ValueError(f'Unsupported device: {device}')

    if device == 'cpu':
        return device

    import torch

    cuda_available = torch.cuda.is_available()
    if device == 'cuda' and not cuda_available:
        raise RuntimeError('CUDA was selected, but torch.cuda.is_available() is false')

    return 'cuda' if cuda_available else 'cpu'


def unload_funasr_model():
    global FUNASR_MODEL, FUNASR_MODEL_CONFIG
    with FUNASR_MODEL_LOCK:
        FUNASR_MODEL = None
        FUNASR_MODEL_CONFIG = None
        gc.collect()

        try:
            import torch

            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except ImportError:
            pass


def get_funasr_model(model_name, device):
    global FUNASR_MODEL, FUNASR_MODEL_CONFIG
    model_name = model_name.strip()
    if not model_name:
        raise ValueError('FunASR model name cannot be empty')

    resolved_device = resolve_device(device)
    config = (model_name, resolved_device)
    with FUNASR_MODEL_LOCK:
        if FUNASR_MODEL is not None and FUNASR_MODEL_CONFIG == config:
            return FUNASR_MODEL

        unload_funasr_model()
        from funasr import AutoModel

        FUNASR_MODEL = AutoModel(
            model=model_name,
            device=resolved_device,
            disable_update=True,
        )
        FUNASR_MODEL_CONFIG = config
        return FUNASR_MODEL


def decode_audio(audio):
    from pydub import AudioSegment

    decoded = AudioSegment.from_file(io.BytesIO(audio))
    decoded = decoded.set_channels(1)
    decoded = decoded.set_frame_rate(16000)
    decoded = decoded.set_sample_width(2)
    return np.frombuffer(decoded.raw_data, np.int16).astype(np.float32) / 32768.0


def postprocess_text(text):
    from funasr.utils.postprocess_utils import rich_transcription_postprocess

    return rich_transcription_postprocess(text)


def do_stt(audio, language, model_name, device):
    language = language or 'auto'
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(f'Unsupported SenseVoice language: {language}')

    audio_np = decode_audio(audio)
    with FUNASR_MODEL_LOCK:
        model = get_funasr_model(model_name, device)
        result = model.generate(
            input=audio_np,
            cache={},
            language=language,
            use_itn=True,
        )

    if not result or not isinstance(result, list) or 'text' not in result[0]:
        raise RuntimeError('FunASR did not return transcript text')

    return postprocess_text(result[0]['text']).strip()


def auto_transcribe(audio, language, model_name, device, chat_input):
    files = chat_input.get('files', []) if isinstance(chat_input, dict) else []
    if audio is None or audio == '':
        print('FunASR received no audio data')
        return {'text': '', 'files': files}

    try:
        encoded = audio.split(',', 1)[1]
        audio_bytes = base64.b64decode(encoded, validate=True)
    except (IndexError, ValueError) as error:
        raise ValueError('FunASR received invalid base64 audio data') from error

    transcription = do_stt(audio_bytes, language, model_name, device)
    return {'text': transcription, 'files': files}


def update_model_settings(model_name, device):
    if model_name != params['funasr_model'] or device != params['funasr_device']:
        unload_funasr_model()

    params.update({'funasr_model': model_name, 'funasr_device': device})


def ui():
    with gr.Accordion('FunASR STT', open=True):
        with gr.Row():
            audio = gr.Textbox(elem_id='audio-base64', visible=False)
            gr.Button('Rec.', elem_id='record-button', elem_classes='custom-button')
        with gr.Row(), gr.Accordion('Settings', open=False):
            auto_submit = gr.Checkbox(
                label='Submit the transcribed audio automatically',
                value=params['auto_submit'],
            )
            model_name = gr.Textbox(
                label='FunASR model name or local path',
                value=params['funasr_model'],
            )
            device = gr.Dropdown(
                label='Device',
                value=params['funasr_device'],
                choices=SUPPORTED_DEVICES,
            )
            language = gr.Dropdown(
                label='SenseVoice language',
                value=params['funasr_language'],
                choices=SUPPORTED_LANGUAGES,
            )

    audio.change(
        auto_transcribe,
        [audio, language, model_name, device, shared.gradio['textbox']],
        [shared.gradio['textbox']],
    ).then(
        None,
        [auto_submit, shared.gradio['textbox']],
        None,
        _js="(check, value) => window.submitFunASRIfReady(check, value)",
    )

    model_name.change(update_model_settings, [model_name, device], None)
    device.change(update_model_settings, [model_name, device], None)
    language.change(
        lambda value: params.update({'funasr_language': value}), language, None
    )
    auto_submit.change(
        lambda value: params.update({'auto_submit': value}), auto_submit, None
    )


def custom_js():
    with open(Path(__file__).parent.resolve() / 'script.js', 'r') as handle:
        return handle.read()
