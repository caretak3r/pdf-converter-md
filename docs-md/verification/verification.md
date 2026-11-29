# Local Spaceship verification — 2026-11-19

## Delivered

- Application: /Users/rohit/Documents/spaceship
- Live workspace: http://127.0.0.1:5178/spaceship/?live=true
- User selected local Cydonia, local steering estimates, and a fresh canon-based opening.
- Upstream source: https://github.com/chuanqisun/spaceship (master, MIT). Original attribution and citation remain.
- Writing: cydonia-local:latest. Analysis and decisions: qwen3:8b. Both were already installed. No model weights or API keys were downloaded.
- The app uses a fixed same-origin Vite proxy to loopback Ollama. The default workspace is live, not simulated.
- Existing game sources, ROMs, Common Ground drafts, and the OMP Cydonia pane remain unchanged.

## Verification commands

From /Users/rohit/Documents/spaceship:

```sh
npm run format
npm run build
node --experimental-strip-types --test scripts/local-llm.test.mjs
npx prettier --check .
```

Final results: TypeScript passed, Vite transformed 128 modules and built successfully, 8 tests passed with 0 failures, and all files passed Prettier. There is no separate lint or test package script.

A separate read-only review found no blocking issues. The integration owner corrected the unused replacement-callback argument and added an unsaved-change warning before the final checks.

## Real browser evidence

The actual app is open in a persistent Chrome tab named GS3 Spaceship.

- The main knob revealed a real Cydonia continuation from the fresh reunion seed.
- A direction change followed by scrubbing backward produced a Cydonia request containing both the new direction and mandatory canon. A browser request observer captured the real outgoing request.
- Local phrase extraction produced three phrase locks. Real Ollama decision requests returned HTTP 200. No application console errors appeared during those requests.
- Save stored a 3466-character story. Reload restored its direction and paused continuation.
- The real download action produced /Users/rohit/Downloads/golden-sun-3.txt. Its decoded text matched the saved story exactly.
- The story-replacement confirmation appeared. Cancelling preserved the saved story buffer.
- The mode button changed to explicit ?live=false simulator and back to ?live=true local mode, with truthful labels.
- An unsaved direction change caused a real beforeunload dialog. The previous saved direction survived navigation.
- Captured inference requests used only 127.0.0.1:5178. Captured Cerebras/Gemini calls: 0.
- Intentional scrubbing and navigation cancelled obsolete requests. Those aborts were not inference failures.

## Operation

The managed development service is gs3-spaceship. Ollama is available on http://127.0.0.1:11434.

Restart instructions and limitations: /Users/rohit/Documents/spaceship/README.md . The production build alone does not provide the local inference proxy.

The browser uses localStorage key spaceship.gs3.draft.v1. Save the draft and export plain text regularly. A different browser or origin has separate storage.

Steering values are uncalibrated model estimates, not neural attention. Local decisions can take tens of seconds. Generated fiction still needs human continuity and taste review.

## Modified application files

- /Users/rohit/Documents/spaceship/index.html
- /Users/rohit/Documents/spaceship/vite.config.ts
- /Users/rohit/Documents/spaceship/README.md
- /Users/rohit/Documents/spaceship/src/llm/cerebras.ts
- /Users/rohit/Documents/spaceship/src/llm/decisions.ts
- /Users/rohit/Documents/spaceship/src/story/openings.ts
- /Users/rohit/Documents/spaceship/src/story/prompt.ts
- /Users/rohit/Documents/spaceship/src/story/workspace.ts
- /Users/rohit/Documents/spaceship/src/text/main.ts
- /Users/rohit/Documents/spaceship/src/text/live-mode.ts
- /Users/rohit/Documents/spaceship/src/text/live-completion.ts
- /Users/rohit/Documents/spaceship/src/text/live-attention.ts
- /Users/rohit/Documents/spaceship/src/text/live-dimension.ts
- /Users/rohit/Documents/spaceship/src/text/live-influence.ts
- /Users/rohit/Documents/spaceship/src/text/live-relevance.ts
- /Users/rohit/Documents/spaceship/src/text/live-realization.ts
- /Users/rohit/Documents/spaceship/scripts/local-llm.test.mjs

No commits or pushes occurred. Isolated worktree changes were integrated through the edit tool. Treehouse refused to return dirty worktrees without cleanup, so both copies remain intact at /Users/rohit/.treehouse/spaceship-7580ae/1/spaceship and /Users/rohit/.treehouse/spaceship-7580ae/2/spaceship. No cleanup was forced.