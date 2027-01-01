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

Use the [full installation of textgen](https://github.com/oobabooga/textgen#installation)
with Git and FFmpeg on your PATH. Stop textgen. In its Python environment,
open the directory containing `server.py` and run the following commands.

```bash
git clone https://github.com/zhifu-gao/funasr_stt.git extensions/funasr_stt
python -m pip install -r extensions/funasr_stt/requirements.txt
python server.py --extensions funasr_stt
```

For a one-click installation, run the same clone command, then choose
**Install/update extensions requirements** in textgen’s update wizard.
Start textgen again and enable `funasr_stt` under **Session → Available
extensions**. Click **Apply flags/extensions and restart**.

To update an existing checkout, stop textgen and run
`git -C extensions/funasr_stt pull --ff-only` in place of the clone command.
Refresh the requirements and restart the process after updating.

If `funasr_stt` is missing, check for `extensions/funasr_stt/script.py`
and restart textgen from the directory containing `server.py`. FFmpeg
decodes the browser’s WebM audio. Use a TorchAudio build that matches
PyTorch in the textgen environment.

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
