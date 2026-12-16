---
name: local-llm-offload
description: >-
  Use before doing simple, bulk, or mechanical text and coding work yourself
  (boilerplate code, small functions, tests, refactors, summaries, extraction,
  classification, commit messages, translations) when a self-hosted
  OpenAI-compatible LLM is available, so the local model does the generation and
  cloud credits are saved.
---
# Offload simple work to the self-hosted LLM

A local model costs no credits. Send it the work that doesn't need your judgment, then check the result yourself. You stay responsible for the outcome.

## 1. Find the endpoint
- Look in your memory, notes, or a `SHARED_CODER.md` (often in `~/local-dev-agent/`) for the base URL, model alias and API key placeholder. A typical setup is `http://127.0.0.1:1235/v1` on the host, model `my-coder`, key `local`.
- If your shell runs on a different machine than the model host (for example a cloud VM), you usually can't reach a LAN address. Run the request on the host through your remote-shell tool, and write long prompts to a file there first.
- Health check (doesn't load the model): `curl -s <base>/../health` or `curl -s <base>/models`.

## 2. What to offload, and what not to
Good fits:
- boilerplate, small single-file functions or classes from a clear spec, unit tests for given code, mechanical refactors and renames
- summarizing logs, diffs and long documents, extracting fields into JSON, classifying or tagging items
- commit messages, changelog lines, docstrings, first-draft translations
- bulk repetitive edits across many similar items

Keep for yourself (or a stronger model):
- architecture and design decisions, security-sensitive code, anything touching credentials or money
- final user-facing writing that needs the owner's voice, and anything that needs tools or web access the local model doesn't have
- multi-file changes with tricky cross-dependencies, unless they're split into one-file tickets

## 3. Write the request so a smaller model succeeds
- One task per request, with a tight scope: one file or one class.
- Paste the exact context it needs (signatures, the file, an example of the wanted output). Don't make it guess.
- Ask for a fixed output format: "Return only the full file in one fenced code block" or "Return only JSON matching this schema: ...".
- Set `temperature` around 0.2 for code and extraction, and a sensible `max_tokens`.
- Thinking mode (if the model has one) is off by default for speed. Turn it on for harder logic with `"chat_template_kwargs": {"enable_thinking": true}`.

```bash
cat > /tmp/req.json <<'EOF'
{"model":"my-coder","temperature":0.2,"max_tokens":2048,
 "messages":[{"role":"system","content":"You are a precise senior engineer. Output only what is asked."},
             {"role":"user","content":"Write ... Return only the full file in one fenced code block."}]}
EOF
curl -s --max-time 900 <base>/chat/completions -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer local' -d @/tmp/req.json | jq -r '.choices[0].message.content'
```
Python: `OpenAI(base_url="<base>", api_key="local", timeout=900)`. For code edits inside a git repo, Aider works well with small local models: `aider --model openai/my-coder --openai-api-base <base> --openai-api-key local --edit-format whole --yes-always --message "..." path/to/file`.

## 4. Handle the realities of a shared local server
- **The first request is slow:** the model may need 30-90 s to load after an idle unload. Use long timeouts (10-15 min).
- **HTTP 503 with Retry-After:** the GPU is busy with another job (image or 3D generation, music, another LLM). Wait the given time and retry 2-3 times, then do the task yourself or with a cloud model. Never kill the other job or delete its lock.
- **One request at a time:** don't fire parallel requests. Queue them.
- Don't change the server's model, settings or other apps' model servers unless the owner asked.

## 5. Verify before you use the output
- Code: run the linter, type checker and tests. If it fails, send the error back once or twice with the file. If it still fails, fix it yourself and note that it needed help.
- Extraction and summaries: spot-check against the source. Never pass on numbers, names or quotes you haven't confirmed.
- If the project keeps a scorecard of local-model results (solo versus assisted), update it.
