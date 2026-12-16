---
name: local-llm-coder-setup
description: >-
  Use when setting up, replicating, moving, or repairing a self-hosted coding
  LLM server (llama.cpp, OpenAI-compatible) that several AI agents share on one
  GPU machine, including model choice, an always-on endpoint, idle unload, and a
  GPU lock so it doesn't fight other GPU jobs.
---
# Self-hosted shared coding LLM: setup recipe

Goal: one OpenAI-compatible endpoint on a GPU machine (Apple Silicon Mac or Linux + NVIDIA) that any agent can call for coding and simple text work, so they spend fewer cloud credits. It stays always reachable, loads the model on demand, unloads when idle, and takes turns with other GPU jobs through a lock file.

Never change another app's model server (for example LM Studio's settings or loaded model). Run this one on its own port.

## 1. Check the machine
- Memory: the model plus its context cache must fit with room to spare. A 30-35B MoE model at Q8 with 128k context needs about 45-60 GB of unified memory or VRAM. For small machines (6-12 GB VRAM) use a 3-8B model at Q4-Q5 and expect it to handle only simple tasks.
- Disk: 25-60 GB per model. Keep one copy: reuse GGUF files that already exist (for example in `~/.lmstudio/models/`) by pointing `-m` at them, rather than downloading again. List duplicate files by size and SHA-256 before deleting anything, and ask the owner before deleting.
- Install llama.cpp: `brew install llama.cpp` on macOS, or build with CUDA on Linux (`cmake -B build -DGGML_CUDA=ON && cmake --build build -j`). You need `llama-server`.

## 2. Pick the model by testing, not by reputation
Benchmark 2-3 candidates on the real workload before choosing. A coder-branded model is not automatically better.
1. **Long-context tool-calling replay:** rebuild a real agent prompt (system prompt, tool definitions, history) at about 30k and 60k tokens. Run 3 trials each. Pass = the model emits an actual tool call and keeps going. Fail = it announces "I'll do X" and stops.
2. **Real tickets:** take 1-3 past tasks the old model failed. Run each in a fresh git worktree with the project's test runner. Record pass or fail, attempts and wall time. Put a timeout on test runs, since models can write infinite loops.
3. Measure prompt and generation tokens per second at long context, plus peak memory.
4. Choose on pass rate first, then speed. Keep the runner-up as a documented fallback preset.

A failure in one runtime (for example an MLX engine in a desktop app) may not reproduce under llama.cpp. Test the model in the runtime you'll actually serve it from.

## 3. Run llama-server
```bash
llama-server -m /path/to/model.gguf --alias my-coder \
  --host 127.0.0.1 --port 1236 -c 131072 -np 1 -ngl 999 --jinja \
  --chat-template-kwargs '{"enable_thinking":false}'   # for hybrid-thinking models; omit otherwise
```
- `-np 1` gives one slot, so requests queue. That keeps the prompt cache warm and memory predictable.
- `--jinja` is needed for OpenAI-style `tools` and function calling.
- Thinking off by default keeps simple tasks fast. A client can turn it on per request with `"chat_template_kwargs": {"enable_thinking": true}`.
- Smoke test: `curl -s localhost:1236/v1/chat/completions -H 'Content-Type: application/json' -d '{"model":"my-coder","messages":[{"role":"user","content":"Say hi"}],"max_tokens":20}'`

## 4. Always-on front door with idle unload (recommended)
Put a tiny HTTP proxy on the public port (for example 1235). It should:
- answer `/health` and `/v1/models` without loading the model
- start `llama-server` on 127.0.0.1:1236 at the first real request, waiting while the GPU is busy (step 5) up to about 5 minutes, then return HTTP 503 with `Retry-After` and the reason
- stream responses through unchanged
- stop `llama-server` after N idle minutes (15 works well) and release the GPU lock
Run the proxy under launchd (macOS, `RunAtLoad` + `KeepAlive` plist in `~/Library/LaunchAgents/`) or systemd (Linux, `Restart=always`). Provide one script with `status|start|stop|restart`. Keep a preset file that names the active model, so switching models means editing one line and restarting.
Reference scripts: see scripts/ in this skill's folder.

## 5. GPU lock: take turns with other GPU jobs
Use one lock file, for example `~/local-dev-agent/gpu.lock`, with lines `PID=`, `TIMESTAMP=` (UTC) and `REASON=`.
- Before loading: wait while the lock exists and its PID is alive. A dead PID means the lock is stale and can be cleared.
- Take it atomically: write a temp file, then `mv` it onto the lock path.
- Release it only if it's yours (same PID or REASON).
- Also treat the GPU as busy if known GPU apps are generating (image or 3D generators, music renders, another LLM app that answered in the last ~20 s). Check their processes or status APIs.
- Every other batch GPU job (image-to-3D, music, renders) should follow the same rules, so jobs never overlap. Apps you start by hand from their own UI won't take the lock, so note that gap.

## 6. Network exposure
- Bind the proxy to 127.0.0.1 if only that machine's agents use it. Bind to 0.0.0.0 for a trusted home LAN, but only with the owner's OK, because llama-server has no authentication by default (`--api-key` adds a key).
- Agents whose shell runs elsewhere (cloud VMs) can't reach a LAN address. Have them run `curl` on the host through their remote-shell tool, or set up an authenticated tunnel. Never expose an unauthenticated endpoint to the internet.

## 7. Document and verify
Write a `SHARED_CODER.md` next to the scripts covering the endpoint(s), model alias, the API key placeholder, context size, start/stop/status commands, log paths, lock rules, and the benchmark table. Verify with a real chat completion from each machine or agent that will use it, and record the result. Then point agents at the `local-llm-offload` skill for how to use it.
