# LLM Connect

The interface currently uses the DAM name.

DAM is a local AI chat workspace for coding, questions, and research. Connect an Ollama model or an OpenAI-compatible server running on your computer. Chats and optional memory stay in your browser’s local storage.

## Features

- **Local model connections** — discover Ollama models automatically or connect a local OpenAI-compatible server such as LM Studio.
- **Chat history** — reopen, search, and delete conversations in the sidebar.
- **Memory** — save preferences across chats with `/remember your preference` or edit Memory in Settings.
- **Follow-ups** — conversation history provides context for follow-up questions. “Answer again” retries the original question.
- **Optional web search** — turn Web on to search public pages and view compact, collapsible sources.
- **Code tools** — attach text or code files, copy code blocks, and adjust temperature and system instructions.
- **Streaming** — see replies as they arrive and stop a generation when needed.

## Agent mode

Switch between Chat and Agent at the top of the workspace. Agent mode can inspect a selected project and propose edits, commands and web searches for approval. See the usage instructions below.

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
5. Open the address printed in the terminal if the browser does not open automatically. DAM normally uses [http://127.0.0.1:8765](http://127.0.0.1:8765) and selects another available port if an older instance occupies it. Keep the terminal running.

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

## Use Agent mode

1. Start DAM and connect a local model as described above.
2. Open the workspace selector at the top of the sidebar and choose **Agent**. Choose **Chat** there to return to normal chat.
3. Describe what you want to build and press Send. DAM creates a unique folder under `~/DAM-Projects` automatically. Follow-ups in the same task use the same folder. Start a **New task** to create a separate project.
4. To work on an existing project, expand **Use an existing folder instead**, enter its absolute path and click **Connect folder**. Use **Project** to change the folder later.
5. Review each proposed diff, command or web search. Choose **Approve once** or **Deny**.
6. Expand **Agent activity** to see the steps. Switch back to **Chat** for ordinary conversation.

To skip individual approvals, select **Full access for this task** beside the composer in Agent mode. Confirm the warning once. The agent can then write files, run commands and perform enabled web searches without asking for each action. Commands run with your operating-system permissions and can access files outside the project or the network. Uncheck the option to restore approvals during a task. It resets when the task ends and is never saved between sessions.

For a quick exercise, choose **Create Java sample** in the Agent project panel. DAM creates a fresh folder under `DAM-Samples` in your home directory and fills in a task. Press Send and review the proposed fix and commands. The sample has an intentional counter bug. A JDK on your PATH is needed to compile and run it.

The agent can list and read project files, propose exact edits or new files, and propose commands with an argument list. It runs up to 12 steps per task. Web searches require Web on and separate approval. Model quality affects how reliably it follows the action format.

### Agent safety

File access is checked against the selected project, with common secret paths and dependency folders excluded. Review every diff and command. Approved commands run with your operating-system permissions and can access files outside the project or use the network. The project boundary is not an operating-system sandbox. Commands time out after 120 seconds; stopping the agent may not stop a command already running or its child processes. Use a disposable project or version control for important work.

## Privacy and storage

Chat history, settings and memory are stored in the current browser’s local storage for the DAM address. They are not encrypted by DAM and do not sync across browsers or devices. Clearing browser data removes them. Avoid storing secrets in memory or chats.

Use **Settings → Export backup** and **Import backup** to transfer chats and memory between DAM addresses or browsers. Backup files contain conversation text. Imports merge new chats and memory with existing data.

Web search is off by default. When enabled, DAM may send up to 300 characters of your question and relevant prior topic to Bing or Wikipedia and read public result pages. Attached files and fenced code are excluded from the search query. Review the question before sending if it contains sensitive information. The local model server’s own privacy settings also apply.

## Troubleshooting

- **Model server offline** — start the server, verify its address, and test the connection in Settings.
- **No models** — download or load a model in your server, then retry the connection.
- **Slow replies** — try a smaller quantized model, reduce the context window in Ollama, or check your server’s GPU settings.
- **Port 8765 already in use** — use the address printed by the new instance. Browser history is separate for each address.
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

An optional agent smoke test uses a temporary project with a local Ollama model. Run `python model-tests/agent_smoke.py --model qwen3.5:4b`.
