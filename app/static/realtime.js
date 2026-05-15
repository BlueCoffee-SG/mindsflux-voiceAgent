const startButton = document.querySelector("#start");
const stopButton = document.querySelector("#stop");
const clearButton = document.querySelector("#clear");
const statusEl = document.querySelector("#status");
const transcriptEl = document.querySelector("#transcript");
const promptEl = document.querySelector("#prompt");

let socket;
let recorder;
let stream;

const appendLine = (text, className = "") => {
  if (!text) return;
  const line = document.createElement("p");
  line.className = className;
  line.textContent = text;
  transcriptEl.appendChild(line);
  transcriptEl.scrollTop = transcriptEl.scrollHeight;
};

const setRunning = (running) => {
  startButton.disabled = running;
  stopButton.disabled = !running;
};

startButton.addEventListener("click", async () => {
  setRunning(true);
  statusEl.textContent = "请求麦克风";

  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
      ? "audio/webm;codecs=opus"
      : "audio/webm";
    const protocol = window.location.protocol === "https:" ? "wss" : "ws";
    const params = new URLSearchParams({
      content_type: mimeType,
      prompt: promptEl.value.trim(),
    });
    socket = new WebSocket(`${protocol}://${window.location.host}/ws/realtime?${params.toString()}`);
    socket.binaryType = "arraybuffer";

    socket.addEventListener("open", () => {
      statusEl.textContent = "已连接";
      recorder = new MediaRecorder(stream, { mimeType });
      recorder.addEventListener("dataavailable", async (event) => {
        if (event.data.size > 0 && socket?.readyState === WebSocket.OPEN) {
          socket.send(await event.data.arrayBuffer());
        }
      });
      recorder.start(1000);
      statusEl.textContent = "录音中";
    });

    socket.addEventListener("message", (event) => {
      const data = JSON.parse(event.data);
      if (data.type === "ready") statusEl.textContent = "准备就绪";
      if (data.type === "status") statusEl.textContent = "转写中";
      if (data.type === "partial") {
        appendLine(data.text);
        statusEl.textContent = "录音中";
      }
      if (data.type === "final") {
        appendLine(data.text, "final");
        statusEl.textContent = "已停止";
      }
      if (data.type === "error") {
        appendLine(data.message, "error");
        statusEl.textContent = "服务错误";
      }
    });

    socket.addEventListener("close", () => {
      setRunning(false);
      statusEl.textContent = "连接关闭";
      stream?.getTracks().forEach((track) => track.stop());
    });
  } catch (error) {
    setRunning(false);
    statusEl.textContent = "启动失败";
    appendLine(error.message, "error");
    stream?.getTracks().forEach((track) => track.stop());
  }
});

stopButton.addEventListener("click", () => {
  recorder?.stop();
  if (socket?.readyState === WebSocket.OPEN) {
    socket.send(JSON.stringify({ type: "stop" }));
  }
  stream?.getTracks().forEach((track) => track.stop());
  statusEl.textContent = "正在停止";
});

clearButton.addEventListener("click", () => {
  transcriptEl.textContent = "";
});
