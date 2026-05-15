const form = document.querySelector("#offline-form");
const fileInput = document.querySelector("#file");
const fileLabel = document.querySelector("#file-label");
const statusEl = document.querySelector("#status");
const resultEl = document.querySelector("#result");
const submitButton = document.querySelector("#submit");

fileInput.addEventListener("change", () => {
  const file = fileInput.files[0];
  fileLabel.textContent = file ? file.name : "选择或拖入音频文件";
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = fileInput.files[0];
  if (!file) {
    statusEl.textContent = "请选择音频";
    return;
  }

  const formData = new FormData();
  formData.append("file", file);
  formData.append("prompt", document.querySelector("#prompt").value.trim());

  submitButton.disabled = true;
  statusEl.textContent = "转写中";
  resultEl.textContent = "";

  try {
    const response = await fetch("/api/asr/offline", {
      method: "POST",
      body: formData,
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || "转写失败");
    }
    resultEl.textContent = data.text || "";
    statusEl.textContent = "完成";
  } catch (error) {
    statusEl.textContent = "失败";
    resultEl.textContent = error.message;
  } finally {
    submitButton.disabled = false;
  }
});
