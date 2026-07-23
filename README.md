# funasr_stt

[![CI](https://github.com/LauraGPT/funasr_stt/actions/workflows/ci.yml/badge.svg)](https://github.com/LauraGPT/funasr_stt/actions/workflows/ci.yml)

Enter chat inputs with your microphone using a local FunASR
`iic/SenseVoiceSmall` model. The model is loaded on the first recording and is
reused until its model path or device changes.

SenseVoiceSmall recognizes Mandarin, Cantonese, English, Japanese, and Korean.
The language setting accepts `auto`, `zh`, `yue`, `en`, `ja`, and `ko`.

## Install

In textgen's **Session** tab, paste this repository URL into **Install or update
an extension**:

```text
https://github.com/LauraGPT/funasr_stt
```

Then install the extension dependencies in the same Python environment as
textgen:

```bash
pip install -r extensions/funasr_stt/requirements.txt
```

FFmpeg must also be available on `PATH` so pydub can decode browser-recorded
WebM audio. The requirements also install TorchAudio, which FunASR imports at
runtime; textgen already provides PyTorch. Then launch textgen with this
extension:

```bash
python server.py --extensions funasr_stt
```

Enable only one microphone STT extension at a time because `funasr_stt` and
`whisper_stt` use the same recording controls.

The first recording downloads the selected model. `auto` chooses CUDA when
PyTorch reports an available GPU and otherwise uses CPU. Selecting `cuda`
explicitly fails instead of silently falling back when CUDA is unavailable.

## Settings

Defaults can be changed in `settings.yaml`:

```yaml
funasr_stt-funasr_language: auto
funasr_stt-funasr_model: iic/SenseVoiceSmall
funasr_stt-funasr_device: auto
funasr_stt-auto_submit: true
```

`funasr_model` may also be a local model directory. A fresh request cache is
used for every recording so streaming state cannot leak between chat inputs.

FunASR source code is MIT licensed. The default
[`iic/SenseVoiceSmall`](https://modelscope.cn/models/iic/SenseVoiceSmall)
ModelScope model is Apache-2.0 licensed. Other model identifiers or local model
directories may use different licenses; check the selected model before use.

The extension source code is available under the [MIT License](LICENSE).
