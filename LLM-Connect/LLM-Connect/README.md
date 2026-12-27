# DAM — Dumb Ass Model

DAM is a local AI chat workspace for coding, questions, and research. Connect an Ollama model or an OpenAI-compatible server running on your computer. Chats and optional memory stay in your browser’s local storage.

## Features

- **Local model connections** — discover Ollama models automatically or connect a local OpenAI-compatible server such as LM Studio.
- **Chat history** — reopen, search, and delete conversations in the sidebar.
- **Memory** — save preferences across chats with `/remember your preference` or edit Memory in Settings.
- **Follow-ups** — conversation history provides context for follow-up questions. “Answer again” retries the original question.
- **Optional web search** — turn Web on to search public pages and view compact, collapsible sources.
- **Code tools** — attach text or code files, copy code blocks, and adjust temperature and system instructions.
- **Streaming** — see replies as they arrive and stop a generation when needed.

## Requirements

- Python 3.10 or newer, available on your PATH.
- A local model server. Choose Ollama or a server implementing OpenAI-compatible `/v1/models` and streaming `/v1/chat/completions`.
- A browser. Internet access is needed only for downloading software/models and for optional web search.

No Python packages or cloud account are required by DAM itself.

## Start DAM

1. Clone this repository or download and extract its ZIP.
2. Open a terminal in the project folder.
3. On Windows, double-click `start.bat` or run `python server.py`.
4. On macOS or Linux, run `python3 server.py`.
5. Open [http://127.0.0.1:8765](http://127.0.0.1:8765) if the browser does not open automatically. Keep the terminal running.

Stop the server with Ctrl+C. The server binds to the loopback interface only.

## Connect a local model

### Ollama

1. Install and start [Ollama](https://docs.ollama.com/quickstart).
2. Download a model, for example `ollama pull qwen3.5:4b`. Run `ollama list` to see installed models.
3. In DAM, open Settings and select **Ollama**. Click **Test connection**, then **Save settings**.
4. Choose an installed model from the selector beside the message box. If Ollama is not running, start it and click the status indicator to retry.

DAM uses Ollama’s default local address, `http://127.0.0.1:11434`. Use a locally downloaded model for offline inference.

### OpenAI-compatible local server

1. Load a model and start your server. In [LM Studio](https://lmstudio.ai/docs/developer/core/server), open the Developer tab and start the server.
2. Open DAM Settings and select **OpenAI-compatible local server**.
3. Enter its base URL, for example `http://127.0.0.1:1234/v1`. Enter an API key only if your local server requires one.
4. Click **Test connection**, then **Save settings** and select a model in the chat.

Only HTTP loopback addresses are accepted. API keys are kept in memory for the current page session and must be entered again after a refresh. Context size and reasoning mode for compatible servers are controlled by that server. DAM sends the temperature setting with chat requests.

## Use chat, memory and web search

- Press Enter to send, or Shift+Enter for a new line. Use **New chat** to start a separate conversation.
- Search the sidebar to find old chats. Delete a chat with its × button and confirmation.
- Type `/remember I prefer concise Java examples` to save a preference across chats. Edit or clear saved memory in **Settings**. DAM does not automatically extract facts from conversations.
- Ask follow-ups in the same chat. The model receives conversation history, subject to its context limit. Type `answer again` to retry the last question.
- Turn **Web on** to search automatically. Sources are collapsed under each answer and can be expanded. Search results may be incomplete or outdated, so verify important claims.
- Use ＋ to attach a text or code file up to 100 KB. Attached files are sent to your configured local model when you submit.

## Privacy and storage

Chat history, settings and memory are stored in the current browser’s local storage for the DAM address. They are not encrypted by DAM and do not sync across browsers or devices. Clearing browser data removes them. Avoid storing secrets in memory or chats.

Web search is off by default. When enabled, DAM may send up to 300 characters of your question and relevant prior topic to Bing or Wikipedia and read public result pages. Attached files and fenced code are excluded from the search query. Review the question before sending if it contains sensitive information. The local model server’s own privacy settings also apply.

## Troubleshooting

- **Model server offline** — start the server, verify its address, and test the connection in Settings.
- **No models** — download or load a model in your server, then retry the connection.
- **Slow replies** — try a smaller quantized model, reduce the context window in Ollama, or check your server’s GPU settings.
- **Port 8765 already in use** — close the other DAM instance or inspect the application using that port.
- **Web search unavailable** — check your internet connection. Some sites block page extraction.

## Development and tests

Run the Python regression tests and JavaScript query checks from the project root.

```sh
python -m unittest discover -s model-tests -p 'test*.py' -v
node model-tests/test_search_context.cjs
```

Python tests use simulated local servers. Node is only needed for the JavaScript checks. Optional model benchmarks in `model-tests/` require Ollama, a JDK, and the models named in the scripts. Inspect generated Java before executing it.

## Suggested repository topics

`local-llm` `ollama` `llm` `ai-chat` `local-ai` `openai-compatible` `lm-studio` `coding-assistant` `web-search` `python` `javascript` `chat-history`
