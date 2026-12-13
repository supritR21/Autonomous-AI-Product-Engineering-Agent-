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
| Issue workspace | Conversation opens first in a compact tabbed workspace. The original request and current outcome lead an independently scrolling feed; the reply composer stays at the bottom. Investigation, Engineering, PRD, Activity and Details tabs appear when relevant. A failed run offers a visible retry and a direct link to its activity. Drafts survive failed submission and refresh. | Organisation-scoped issue detail and SSE endpoints; no synthetic outcome. |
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

The issue workspace was reviewed in headless Chrome at 1366×768, 1440×900 and 390×844 using a new demo request. Conversation was the selected tab, the original request started in view, the feed did not auto-scroll on load, the composer ended at the viewport bottom, and no horizontal overflow was measured. The Activity tab showed the recorded run and its events. The real run stopped on two schema-invalid investigation responses; the UI displayed its error and retry action. This browser check does not prove a complete investigation. The evaluation page and CollectOps launch cards passed production builds; a complete five-scenario AI result was not verified in this pass.

The navigation panel is a fast route picker, not a full-text issue or document search. The approvals inbox opens the issue for the actual decision; it does not bypass existing role checks or approval payload review. There is no dedicated integrations, audit or settings page because the backend and navigation do not yet expose complete user flows for them. Evaluations use the existing fixed manifest; custom case submission and scores are not supported. A successful live classification does not establish end-to-end agent quality; see [limitations](LIMITATIONS.md).
