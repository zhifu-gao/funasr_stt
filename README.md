# funasr_stt

[![CI](https://github.com/zhifu-gao/funasr_stt/actions/workflows/ci.yml/badge.svg)](https://github.com/zhifu-gao/funasr_stt/actions/workflows/ci.yml)

Enter chat inputs with your microphone using a local FunASR
`iic/SenseVoiceSmall` model. The model is loaded on the first recording and is
reused until its model path or device changes.

SenseVoiceSmall recognizes Mandarin, Cantonese, English, Japanese, and Korean.
The language setting accepts `auto`, `zh`, `yue`, `en`, `ja`, and `ko`.

## Dictate a message

Click **Rec.**, speak, then click **Stop**. In an empty chat, the transcript is
sent automatically by default. To review every transcript first, turn off
**Send automatically when the chat box is empty** in the extension settings.

If you already typed a draft or attached a file, the recording stays in the
composer for review. New speech starts on a new line after existing text,
including edits made during recognition. Silence or a failed recording leaves
the draft alone.

## Install

In textgen's **Session** tab, paste this repository URL into **Install or update
an extension**:

```text
https://github.com/zhifu-gao/funasr_stt
```

Then install the extension dependencies in the same Python environment as
textgen:

```bash
python -m pip install -r extensions/funasr_stt/requirements.txt
```

FFmpeg must also be available on `PATH` so pydub can decode browser-recorded
WebM audio. Use a TorchAudio build that matches the PyTorch installation in
your textgen environment. Launch textgen with the extension enabled.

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

## License

The extension source code is available under the [MIT License](LICENSE).
Model weights have separate terms: check the notices for the exact checkpoint,
conversion, or local model directory you select.

The [official SenseVoiceSmall model license](https://github.com/QwenAudio/SenseVoice/blob/main/MODEL_LICENSE.md)
permits commercial use of the official weights under its terms. See the
[maintainers’ clarification](https://github.com/QwenAudio/SenseVoice/issues/334#issuecomment-8039487008)
and the notices for any third-party assets you distribute.
