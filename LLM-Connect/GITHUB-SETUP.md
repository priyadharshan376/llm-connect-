# Publishing to GitHub

The target repository is [priyadharshan376/llm-connect-](https://github.com/priyadharshan376/llm-connect-).

## Upload safely

Clone the repository to preserve its existing history, then copy the contents of the DAM release folder into the clone. Review any existing files before replacing them.

```powershell
git clone https://github.com/priyadharshan376/llm-connect-.git
cd llm-connect-
# Copy the DAM release files into this folder using File Explorer.
git status
git add .
git diff --cached --stat
git commit -m "Add DAM local AI chat workspace"
git push
```

If Git asks for an author, configure your own name and email. If GitHub asks you to sign in, use your own account. Do not commit API keys, chat exports, model weights or private files.

## Repository description and topics

Suggested description

> Local AI chat workspace for Ollama and OpenAI-compatible models, with memory, history and web search.

Suggested topics

`local-llm` `ollama` `llm` `ai-chat` `local-ai` `openai-compatible` `lm-studio` `coding-assistant` `web-search` `python` `javascript` `chat-history`

Set these in the repository’s **About** section. With GitHub CLI installed and authenticated, you can also run

```powershell
gh repo edit priyadharshan376/llm-connect- --description "Local AI chat workspace for Ollama and OpenAI-compatible models, with memory, history and web search." --add-topic local-llm,ollama,llm,ai-chat,local-ai,openai-compatible,lm-studio,coding-assistant,web-search,python,javascript,chat-history
```
