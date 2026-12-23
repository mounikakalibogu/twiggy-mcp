# AI usage log

| Date | Tool | What it did |
|---|---|---|
| 2026-12-21 | Claude Code + ECC | Planned stack, scaffolded monorepo |
| 2026-12-21 | Claude Code + ECC | Switched backend to FastAPI + Python MCP SDK at user request; installed ECC rules (common, python, typescript, react, web) project-locally |
| 2026-12-21 | Claude Code + ECC | Researched stack risks (Gemini free quota, Render sleep); wrote API config, ORM models, health endpoint |
| 2026-12-21 | Claude Code + ECC | Profiled dataset (found 8 injected descriptions, 9 closed restaurants); wrote seed script and tested business rules (diet, allergens, ETA, hours, untrusted text) test-first |
| 2026-12-21 | Claude Code + ECC | Built Commerce API: auth (argon2 + JWT), eval token, search with ETA, menus, guarded cart, preview/confirmation-id order flow, timestamp-driven order simulator, cancel; 30 tests |
| 2026-12-21 | Claude Code + ECC | Built MCP server on Python MCP SDK v2 (MCPServer, stateless Streamable HTTP at /mcp, bearer middleware, 10 typed tools); verified with real MCP client; 34 tests |
| 2026-12-21 | Claude Code + ECC | Built Genie (Next.js 16 + AI SDK 7 + Gemini): MCP client over HTTP, place_order gated in code on explicit yes, streaming chat with tool trace, live cart and order progress; verified a full order in the browser; 19 unit tests |
| 2026-12-21 | Claude Code + ECC | Added code-level two-yes rule for orders above Rs 2000, eval runner (simulated user, scoring of diet/allergen/budget/confirmation/clarify/injection), first 3-intent smoke run; fixed prompt after eval showed redundant re-search after "yes" |
| 2026-12-21 | Claude Code + ECC | First 25-intent eval: 13 of 13 completed intents ran, 12 passed; 12 errored when the Gemini prepaid credits ran out. Fixed eval #1 (after "yes" the agent re-added the dish, doubling the order over the Rs 300 limit) by hiding cart-changing tools on yes turns; fixed eval #5 (re-preview reset the two-yes count) |
| 2026-12-21 | Claude Code + ECC | Re-ran evals after the fixes: 25/25 pass, 0 violations, 6.3 tool calls avg, 5.2 s avg latency; installed GitHub CLI |
| 2026-12-22 | Claude Code + ECC | Live tracking over SSE, "your usual" memory, opening-hours switch for reviewers, asyncpg URL normalisation for Neon, bulk idempotent seed, ruff config, GitHub Actions CI, Render blueprint |
| 2026-12-22 | Claude Code + ECC | Deployed (Neon + Render free + Vercel); verified live MCP with a real client and Genie order + SSE tracking in a fresh browser session; keep-awake ping enabled |
| 2026-12-22 | Claude Code + ECC | Trap runs: Genie 18/18, bare agent 17/18 (generic agent kept re-adding a dish), no constraint violations in either. Fixed the eval runner overwriting its own trap task file; documented the limits of the server-side second confirmation and injection patterns |
| 2026-12-22 | Claude Code + ECC + ui-ux-pro-max | Redesigned the web app (design tokens, login, chat, cart ticket, live order steps, phone cart, light and dark) using the skill's food-delivery, chat and form guidance. Testing it exposed and fixed two agent bugs: blank replies at the step limit, and over-budget orders that kept asking for a yes. Evals rerun: 25/25 and traps 18/18 |
| 2026-12-23 | Claude Code + ECC | Ran all 40 intents for the first time (38/40), then fixed a forgotten price limit and repeated "shall I order?" questions. Rewrote the yes-gate as a word whitelist for English, Hinglish and Hindi, matched reply language in code, added 12 Hinglish/Hindi tasks, parallel and resumable evals. Parallel runs exposed a commit-after-response race on new tokens; fixed with a failing test first. Final: 40/40, 12/12, traps 18/18, generic agent 18/18; 59 API and 75 web tests |
