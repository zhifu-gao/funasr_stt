console.log("FunASR STT script loaded");

let mediaRecorder;
let finishActiveRecording;
let recordingState = "idle";

function setRecordButtonLabel(label) {
  recordButton.innerHTML = label;
  recButton.innerHTML = label;
}

function stopStream(stream) {
  stream.getTracks().forEach(track => track.stop());
}

// Read the completed result after Gradio has rendered the new value. Only
// change the textarea so files and any edits made during recognition survive.
window.applyFunASRTranscript = function(autoSubmit, chat) {
  requestAnimationFrame(() => {
    const input = gradioApp().querySelector("#chat-input textarea");
    const transcript = gradioApp().querySelector("#funasr-transcript textarea")?.value.trim();
    if (!input || !transcript) return;

    const draft = input.value;
    const separator = draft && !draft.endsWith("\n") ? "\n" : "";
    input.value = draft + separator + transcript;
    input.dispatchEvent(new Event("input", { bubbles: true }));

    if (!autoSubmit || draft || chat?.files?.length) return;
    requestAnimationFrame(() => {
      if (input.isConnected && input.value === transcript) {
        document.getElementById("Generate")?.click();
      }
    });
  });
};

window.startStopRecording = function() {
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    console.error("getUserMedia not supported on your browser!");
    return;
  }

  if (recordingState === "starting" || recordingState === "stopping") {
    return;
  }

  if (recordingState === "idle") {
    recordingState = "starting";
    setRecordButtonLabel("Starting...");
    navigator.mediaDevices.getUserMedia({ audio: true })
      .then(stream => {
        let recorder;
        try {
          recorder = new MediaRecorder(stream);
        } catch (error) {
          stopStream(stream);
          recordingState = "idle";
          setRecordButtonLabel("Rec.");
          console.error("Could not start FunASR recording", error);
          return;
        }

        const audioChunks = [];
        let cleanedUp = false;
        let tracksStopped = false;
        const releaseStream = () => {
          if (!tracksStopped) {
            tracksStopped = true;
            stopStream(stream);
          }
        };
        const finishRecording = () => {
          if (cleanedUp) {
            return;
          }

          cleanedUp = true;
          releaseStream();
          if (mediaRecorder === recorder) {
            mediaRecorder = undefined;
          }
          if (finishActiveRecording === finishRecording) {
            finishActiveRecording = undefined;
          }
          recordingState = "idle";
          setRecordButtonLabel("Rec.");
        };

        mediaRecorder = recorder;
        finishActiveRecording = finishRecording;

        recorder.addEventListener("dataavailable", event => {
          if (!cleanedUp && event.data && event.data.size > 0) {
            audioChunks.push(event.data);
          }
        });

        recorder.addEventListener("stop", () => {
          if (cleanedUp) {
            return;
          }

          if (audioChunks.length === 0) {
            console.error("No audio data recorded for FunASR");
            finishRecording();
            return;
          }

          try {
            const audioBlob = new Blob(audioChunks, {
              type: recorder.mimeType || "audio/webm",
            });
            const reader = new FileReader();
            reader.onloadend = function() {
              try {
                const audioBase64Input = document.querySelector("#audio-base64 textarea");
                if (audioBase64Input) {
                  audioBase64Input.value = reader.result;
                  audioBase64Input.dispatchEvent(new Event("input", { bubbles: true }));
                  audioBase64Input.dispatchEvent(new Event("change", { bubbles: true }));
                } else {
                  console.error("Could not find audio-base64 textarea");
                }
              } finally {
                finishRecording();
              }
            };
            reader.readAsDataURL(audioBlob);
            releaseStream();
          } catch (error) {
            console.error("Could not encode FunASR recording", error);
            finishRecording();
          }
        });

        recorder.addEventListener("error", event => {
          console.error("FunASR recording failed", event.error || event);
          finishRecording();
        });

        try {
          recorder.start();
        } catch (error) {
          finishRecording();
          console.error("Could not start FunASR recording", error);
          return;
        }

        recordingState = "recording";
        setRecordButtonLabel("Stop");
      })
      .catch(error => {
        recordingState = "idle";
        setRecordButtonLabel("Rec.");
        console.error("Microphone permission failed", error);
      });
  } else {
    recordingState = "stopping";
    setRecordButtonLabel("Rec.");
    try {
      mediaRecorder.stop();
    } catch (error) {
      finishActiveRecording?.();
      console.error("Could not stop FunASR recording", error);
    }
  }
};

const recordButton = gradioApp().querySelector("#record-button");
recordButton.addEventListener("click", window.startStopRecording);

function gradioApp() {
  const elems = document.getElementsByTagName("gradio-app");
  const gradioShadowRoot = elems.length == 0 ? null : elems[0].shadowRoot;
  return gradioShadowRoot ? gradioShadowRoot : document;
}

const recButton = recordButton.cloneNode(true);
const generateButton = document.getElementById("Generate");
generateButton.insertAdjacentElement("afterend", recButton);

recButton.style.setProperty("margin-left", "-10px");
recButton.innerHTML = "Rec.";

recButton.addEventListener("click", function() {
  recordButton.click();
});
