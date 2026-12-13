# Frontend experience

The ResolveAI interface presents three questions first: **What needs attention? What is the agent doing? What decision is needed from a person?** It keeps the real issue, evidence, product requirements and engineering review in one workspace.

## Design system

The shared shell in `apps/web/src/components/app-shell.tsx` supplies desktop navigation, a mobile drawer, a keyboard navigation panel (`Ctrl/⌘ K`), a theme switch and a persistent request action. `globals.css` defines the light and dark palettes, type scale, spacing, borders, focus states, panels, status pills and responsive layouts. Light mode uses a quiet canvas, white surfaces and restrained indigo. Dark mode keeps the same hierarchy on deep neutral surfaces. Motion is reduced when the operating system requests it.

## Main journeys

| Journey | UI behavior | Source of truth |
| --- | --- | --- |
| New request | One natural-language field; a short title is suggested from the first sentence and can be edited. | Existing issue creation API still requires a title and description. |
| Demo organisation routing | The form resolves the active session's organisation before enabling Submit and corrects stale or missing `org` URLs. | Organisation membership API; the backend still rejects cross-organisation requests. |
| Requests | List with actual statuses and client-side status filter. | Organisation-scoped issue API. |
| Issue workspace | The original request, timestamp and identifier appear directly under the title. A current outcome presents the recorded root cause, latest AI reply, PRD status or failure. A bug outcome also references any recorded proposal, sandbox result and pull request. The conversation supports Markdown, tables and highlighted code; the composer keeps unsent text on failed submission. Evidence opens on demand. | Organisation-scoped issue detail and SSE endpoints; no synthetic outcome. |
| Product requirements | The latest persisted PRD reads as a document with objectives, affected users, acceptance criteria, requirements and metrics. Alternatives, risks, questions and raw version JSON remain available on demand. | Persisted PRD versions, approvals and engineering tickets. |
| Approvals | An inbox lists real patch and PRD records awaiting review and links to the exact issue context. | Organisation issue and detail APIs. |
| Engineering review | Shows exact source, base commit, patch hash, diff, baseline and patched test outcomes before approval controls. | Existing proposal and approval APIs. |
| Overview | Shows actual organisation membership and role, with links to requests and follow-ups. | Auth session and organisation API. |
| Evaluations | The latest run appears automatically with actual counts, per-case expected and observed sections, reason and duration. Previous runs are selectable; raw execution data is collapsed. | Organisation-scoped run results and read-only manifest metadata API. |
| CollectOps test journeys | Three prompts open bug, product and configuration requests from live sample data. The displayed collection comparison is computed from the current payment response. | CollectOps API values and existing ResolveAI request form. |

The shell does not weaken server permissions. Approval and publication still require their existing backend checks. No sample metric is displayed as a real result.

With `DEMO_MODE=true`, the root URL opens the dashboard through a server-created Better Auth session. The sidebar shows the active demo role and a fresh-workspace action. Role changes update the organisation membership on the server and are audited. The overview uses actual issue and follow-up counts and offers five prefilled scenario prompts. CollectOps remains directly accessible. See [demo mode](DEMO_MODE.md).

## Verification and limits

`npm run build` completed with TypeScript checking. The rebuilt local web container served the landing and request pages. Desktop and mobile browser review confirmed the request form, navigation, mobile drawer and responsive layout. The backend API tests remain separate from these visual checks.

The issue workspace was reviewed in headless Chrome at 1440px and 390px widths using a new demo request. The original request and failure state were visible at both sizes, and the sidebar stayed on desktop. That real run stopped on invalid model JSON, so this browser check does not prove a complete investigation. The evaluation page and CollectOps launch cards passed production builds; a full browser evaluation run and complete five-scenario AI result were not verified in this pass.

The navigation panel is a fast route picker, not a full-text issue or document search. The approvals inbox opens the issue for the actual decision; it does not bypass existing role checks or approval payload review. There is no dedicated integrations, audit or settings page because the backend and navigation do not yet expose complete user flows for them. Evaluations use the existing fixed manifest; custom case submission and scores are not supported. A successful live classification does not establish end-to-end agent quality; see [limitations](LIMITATIONS.md).
