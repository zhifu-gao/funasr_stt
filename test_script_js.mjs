import assert from "node:assert/strict";
import fs from "node:fs";
import test from "node:test";
import vm from "node:vm";


function deferred() {
  let resolve;
  const promise = new Promise((done) => {
    resolve = done;
  });
  return { promise, resolve };
}


function loadExtension(getUserMedia) {
  class FakeButton {
    constructor() {
      this.innerHTML = "Rec.";
      this.listeners = {};
      this.style = { setProperty() {} };
    }

    addEventListener(name, handler) {
      this.listeners[name] = handler;
    }

    cloneNode() {
      return new FakeButton();
    }

    click() {
      this.listeners.click?.();
    }

    insertAdjacentElement() {}
  }

  class FakeMediaRecorder {
    static instances = [];

    constructor(stream) {
      this.stream = stream;
      this.listeners = {};
      this.stopCalls = 0;
      FakeMediaRecorder.instances.push(this);
    }

    addEventListener(name, handler) {
      this.listeners[name] = handler;
    }

    start() {}

    stop() {
      this.stopCalls += 1;
    }

    emit(name, event = {}) {
      this.listeners[name]?.(event);
    }
  }

  class FakeFileReader {
    static instances = [];

    constructor() {
      FakeFileReader.instances.push(this);
    }

    readAsDataURL(blob) {
      this.blob = blob;
    }

    finish(result = "data:audio/webm;base64,dGVzdA==") {
      this.result = result;
      this.onloadend?.();
    }
  }

  const recordButton = new FakeButton();
  const generateButton = new FakeButton();
  const context = {
    Blob,
    console: { error() {}, log() {} },
    document: {
      getElementById(id) {
        return id === "Generate" ? generateButton : null;
      },
      getElementsByTagName() {
        return [];
      },
      querySelector(selector) {
        return selector === "#record-button" ? recordButton : null;
      },
    },
    FileReader: FakeFileReader,
    MediaRecorder: FakeMediaRecorder,
    navigator: { mediaDevices: { getUserMedia } },
    setTimeout,
  };
  context.window = context;
  vm.runInNewContext(fs.readFileSync(new URL("./script.js", import.meta.url), "utf8"), context);
  return {
    context,
    FakeFileReader,
    FakeMediaRecorder,
    generateButton,
    recordButton,
  };
}


test("a pending permission request cannot start a second recorder", async () => {
  const permission = deferred();
  let calls = 0;
  const { context, FakeMediaRecorder } = loadExtension(() => {
    calls += 1;
    return permission.promise;
  });

  context.window.startStopRecording();
  context.window.startStopRecording();
  assert.equal(calls, 1);

  permission.resolve({ getTracks: () => [] });
  await permission.promise;
  await Promise.resolve();
  assert.equal(FakeMediaRecorder.instances.length, 1);
});


test("stopping a recording releases every media track", async () => {
  let stopped = 0;
  const stream = {
    getTracks: () => [
      { stop: () => { stopped += 1; } },
      { stop: () => { stopped += 1; } },
    ],
  };
  const { context, FakeMediaRecorder } = loadExtension(async () => stream);

  context.window.startStopRecording();
  await Promise.resolve();
  const recorder = FakeMediaRecorder.instances[0];
  context.window.startStopRecording();
  assert.equal(recorder.stopCalls, 1);

  recorder.emit("stop");
  assert.equal(stopped, 2);
});


test("a recorder start failure releases the media stream", async () => {
  let stopped = 0;
  const stream = { getTracks: () => [{ stop: () => { stopped += 1; } }] };
  const { context, FakeMediaRecorder } = loadExtension(async () => stream);
  FakeMediaRecorder.prototype.start = function() {
    throw new Error("start failed");
  };

  context.window.startStopRecording();
  await Promise.resolve();
  await Promise.resolve();
  assert.equal(stopped, 1);
});


test("a recorder stop failure releases the media stream", async () => {
  let stopped = 0;
  const stream = { getTracks: () => [{ stop: () => { stopped += 1; } }] };
  const { context, FakeMediaRecorder } = loadExtension(async () => stream);
  FakeMediaRecorder.prototype.stop = function() {
    throw new Error("stop failed");
  };

  context.window.startStopRecording();
  await Promise.resolve();
  context.window.startStopRecording();
  assert.equal(stopped, 1);
});


test("a new recording waits until the previous audio has been encoded", async () => {
  let calls = 0;
  const stream = { getTracks: () => [{ stop() {} }] };
  const { context, FakeFileReader, FakeMediaRecorder } = loadExtension(async () => {
    calls += 1;
    return stream;
  });

  context.window.startStopRecording();
  await Promise.resolve();
  const recorder = FakeMediaRecorder.instances[0];
  recorder.emit("dataavailable", { data: new Blob(["audio"]) });
  context.window.startStopRecording();
  recorder.emit("stop");

  context.window.startStopRecording();
  assert.equal(calls, 1);

  FakeFileReader.instances[0].finish();
  context.window.startStopRecording();
  assert.equal(calls, 2);
});


test("a failed recorder cannot submit trailing audio events", async () => {
  let stopped = 0;
  const stream = { getTracks: () => [{ stop: () => { stopped += 1; } }] };
  const { context, FakeFileReader, FakeMediaRecorder } = loadExtension(
    async () => stream,
  );

  context.window.startStopRecording();
  await Promise.resolve();
  const recorder = FakeMediaRecorder.instances[0];
  recorder.emit("error", { error: new Error("recording failed") });
  recorder.emit("dataavailable", { data: new Blob(["partial audio"]) });
  recorder.emit("stop");

  assert.equal(stopped, 1);
  assert.equal(FakeFileReader.instances.length, 0);
});


function chatBox(text = "", transcript = "hello") {
  const { context, generateButton } = loadExtension();
  const frames = [];
  const sent = [];
  const edits = [];
  const input = {
    value: text,
    isConnected: true,
    dispatchEvent(event) { edits.push([event.type, this.value]); },
  };
  context.Event = Event;
  context.requestAnimationFrame = callback => frames.push(callback);
  context.document.querySelector = selector => ({
    "#chat-input textarea": input,
    "#funasr-transcript textarea": { value: transcript },
  })[selector];
  generateButton.listeners.click = () => sent.push(input.value);
  return { apply: context.window.applyFunASRTranscript, sent, edits, input,
    flush() { while (frames.length) frames.shift()(); },
    tick() { frames.shift()(); },
  };
}

test("send only a fresh transcript into an empty chat", () => {
  for (const [enabled, files, count] of [[true, [], 1], [false, [], 0], [true, ["a.pdf"], 0]]) {
    const box = chatBox();
    box.apply(enabled, { files });
    box.flush();
    assert.deepEqual(box.edits, [["input", "hello"]]);
    assert.deepEqual(box.sent, count ? ["hello"] : []);
  }
});

test("keep the draft on silence and append to the latest edit without sending", () => {
  const silent = chatBox("draft", "  ");
  silent.apply(true, {});
  silent.flush();
  assert.deepEqual(silent.edits, []);
  assert.deepEqual(silent.sent, []);
  const box = chatBox("draft");
  box.apply(true, {});
  box.input.value = "new draft";
  box.flush();
  assert.equal(box.input.value, "new draft\nhello");
  assert.deepEqual(box.sent, []);
});

test("editing after the transcript arrives prevents auto submit", () => {
  const box = chatBox();
  box.apply(true, {});
  box.tick();
  box.input.value += "!";
  box.flush();
  assert.deepEqual(box.sent, []);
});
