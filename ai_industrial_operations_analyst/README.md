# AI Industrial Operations Analyst — Project Starter Pack

This pack contains the baseline product and technical specification plus a first procedural 3D cabinet component.

## Files

- `PRD.md` — Product Requirements Document.
- `ARCHITECTURE_SYSTEM.md` — system, data, API, AI, security, deployment, and testing architecture.
- `panel-catalog.json` — the 13 confirmed panel IDs, proposed area groups, slugs, and illustrative visual presets.
- `ElectricalPanel3D.tsx` — reusable React Three Fiber isometric cabinet component.

## Important implementation notes

1. The Python Modbus acquisition service remains the data collector. Do not add a second Modbus poller to the web app.
2. The source interval is approximately five minutes; the frontend may poll the API every 30 seconds to keep freshness/status visible.
3. The 3D component is procedural and illustrative. It is not a verified digital twin or a measured CAD model.
4. Verify the existing `power_meter.times` column and all meter register units/scaling before enabling derived electrical KPIs or alarms.
5. Rotate the database password previously pasted into code/chat examples. Use least-privilege DB roles and environment secrets.
6. Confirm the proposed area grouping and panel hierarchy against the site's single-line diagram.

## Frontend dependencies (illustrative)

```bash
npm install three @react-three/fiber @react-three/drei
npm install -D @types/three
```

Use a React Three Fiber version compatible with the React major version selected by the Next.js project. Current stable guidance pairs R3F v9 with React 19; verify compatibility at installation time.

## Suggested next development step

Perform the database/schema audit in Appendix A of `ARCHITECTURE_SYSTEM.md`, then create the panel registry migration and read-only FastAPI endpoints before building the UI.
