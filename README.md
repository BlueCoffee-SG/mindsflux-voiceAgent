# VibeVoice ASR Client

一个 FastAPI 版 VibeVoice ASR 客户端，包含：

- 离线音频转写页面：`/`
- 离线 HTTP API：`POST /api/asr/offline`
- 实时麦克风转写页面：`/realtime`
- 实时页面 WebSocket：`/ws/realtime`
- 多说话人 TTS 页面：`/tts`
- TTS HTTP API：`POST /api/tts/speech`

后端按 OpenAI-compatible Chat Completions 格式调用 VibeVoice ASR 服务。默认服务地址是 `http://localhost:8000/v1`。

## 安装

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 配置

```bash
export VIBEVOICE_BASE_URL="http://localhost:8000/v1"
export VIBEVOICE_API_KEY="EMPTY"
export VIBEVOICE_MODEL="microsoft/VibeVoice-ASR-1.5B"
export REALTIME_FLUSH_SECONDS="4"
```

如果你的 VibeVoice 服务模型名不同，改 `VIBEVOICE_MODEL` 即可。

## 启动

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 7860
```

打开：

- 离线转写：[http://localhost:7860/](http://localhost:7860/)
- 实时转写：[http://localhost:7860/realtime](http://localhost:7860/realtime)
- 语音合成：[http://localhost:7860/tts](http://localhost:7860/tts)

## HTTP 调用

```bash
curl -X POST http://localhost:7860/api/asr/offline \
  -F "file=@/path/to/audio.wav" \
  -F "prompt=请转写这段音频"
```

## TTS 调用

```bash
curl -X POST http://localhost:7860/api/tts/speech \
  -H "Content-Type: application/json" \
  -o vibevoice-tts.wav \
  -d '{
    "voice": "default",
    "pitch": "warm",
    "response_format": "wav",
    "lines": [
      {"speaker": "Speaker0", "text": "欢迎收听今天的节目。"},
      {"speaker": "Speaker1", "text": "你好，我们开始介绍 VibeVoice 的多说话人语音合成。"}
    ]
  }'
```

`lines` 会被合成为一个音频文件。`speaker` 支持 `Speaker0` 到 `Speaker3`，`pitch` 会同时作为字段透传给后端，并写入输入提示，便于兼容不同 VibeVoice HTTP 封装。

返回：

```json
{
  "text": "转写文本",
  "model": "microsoft/VibeVoice-ASR-1.5B",
  "filename": "audio.wav"
}
```

## 实时说明

实时页面使用浏览器 `MediaRecorder` 获取电脑麦克风音频，通过 WebSocket 发给本服务。本服务会按 `REALTIME_FLUSH_SECONDS` 的间隔把音频分片送到 VibeVoice ASR，并把转写片段推回页面展示。
