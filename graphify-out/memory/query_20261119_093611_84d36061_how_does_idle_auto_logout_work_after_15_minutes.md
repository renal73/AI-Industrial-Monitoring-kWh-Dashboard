---
type: "query"
date: "2026-11-19T09:36:11.805054+00:00"
question: "How does idle auto-logout work after 15 minutes?"
contributor: "graphify"
outcome: "useful"
source_nodes: ["touch_session", "IdleWatcher", "activity"]
---

# Q: How does idle auto-logout work after 15 minutes?

## Answer

Sliding idle window: backend app_sessions.last_seen_at refreshed only by POST /auth/activity (throttled 60s); polling GETs never touch it; current_user revokes after SESSION_IDLE_TIMEOUT_MINUTES=15. Frontend IdleWatcher resets on pointer/key/touch/scroll, heartbeats <=1/min, logs out to /login?reason=idle|expired.

## Outcome

- Signal: useful

## Source Nodes

- touch_session
- IdleWatcher
- activity