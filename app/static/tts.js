const linesEl = document.querySelector("#lines");
const template = document.querySelector("#line-template");
const addLineButton = document.querySelector("#add-line");
const synthesizeButton = document.querySelector("#synthesize");
const downloadButton = document.querySelector("#download");
const statusEl = document.querySelector("#status");
const player = document.querySelector("#player");
const preview = document.querySelector("#payload-preview");

let audioUrl;
let audioBlob;
let audioFormat = "wav";

const addLine = (speaker = "Speaker0", text = "") => {
  const node = template.content.firstElementChild.cloneNode(true);
  node.querySelector(".speaker").value = speaker;
  node.querySelector(".line-text").value = text;
  node.querySelector(".remove-line").addEventListener("click", () => {
    node.remove();
    renderPreview();
  });
  node.querySelector(".speaker").addEventListener("change", renderPreview);
  node.querySelector(".line-text").addEventListener("input", renderPreview);
  linesEl.appendChild(node);
  renderPreview();
};

const buildPayload = () => {
  const lines = [...linesEl.querySelectorAll(".dialogue-row")]
    .map((row) => ({
      speaker: row.querySelector(".speaker").value,
      text: row.querySelector(".line-text").value.trim(),
    }))
    .filter((line) => line.text);

  audioFormat = document.querySelector("#format").value;
  return {
    voice: document.querySelector("#voice").value.trim() || "default",
    pitch: document.querySelector("#pitch").value,
    response_format: audioFormat,
    lines,
  };
};

const renderPreview = () => {
  const payload = buildPayload();
  preview.textContent = payload.lines.map((line) => `${line.speaker}: ${line.text}`).join("\n");
};

addLineButton.addEventListener("click", () => addLine(`Speaker${Math.min(linesEl.children.length, 3)}`));

synthesizeButton.addEventListener("click", async () => {
  const payload = buildPayload();
  if (!payload.lines.length) {
    statusEl.textContent = "请输入文本";
    return;
  }

  synthesizeButton.disabled = true;
  downloadButton.disabled = true;
  statusEl.textContent = "合成中";

  try {
    const response = await fetch("/api/tts/speech", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      const data = await response.json();
      throw new Error(data.detail || "合成失败");
    }

    audioBlob = await response.blob();
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    audioUrl = URL.createObjectURL(audioBlob);
    player.src = audioUrl;
    downloadButton.disabled = false;
    statusEl.textContent = "完成";
  } catch (error) {
    statusEl.textContent = "失败";
    preview.textContent = error.message;
  } finally {
    synthesizeButton.disabled = false;
  }
});

downloadButton.addEventListener("click", () => {
  if (!audioBlob || !audioUrl) return;
  const link = document.createElement("a");
  link.href = audioUrl;
  link.download = `vibevoice-tts.${audioFormat}`;
  link.click();
});

document.querySelector("#voice").addEventListener("input", renderPreview);
document.querySelector("#pitch").addEventListener("change", renderPreview);
document.querySelector("#format").addEventListener("change", renderPreview);

addLine("Speaker0", "欢迎收听今天的节目。");
addLine("Speaker1", "你好，我们开始介绍 VibeVoice 的多说话人语音合成。");
