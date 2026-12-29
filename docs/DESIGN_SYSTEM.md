# Design system

## Visual language

The public layout uses a black canvas, editorial headline and red photographic subject. The generated blood-cell image fades into the canvas through a CSS mask. A dotted orbit, small reference marks and an annotation stay outside the primary actions. The activation paths lead to donor or patient onboarding. The hero communicates record tracking and administrative review. Inventory values appear inside the authenticated administrator workspace.

The portal uses the same typography with a denser vertical rhythm, simpler hierarchy and compact data controls. A dedicated sidebar holds role-specific destinations. Mobile screens use a menu, persistent account access and stacked row labels. The application uses one dark theme.

## Source map

| Source | Purpose |
| --- | --- |
| static/base.css | Theme variables, type, focus, controls, motion, shared sizing, dialog and reduced-motion overrides |
| static/home.css | Landing composition, image mask, sections, public navigation, narrow-screen layout |
| static/portal.css | Authentication forms, sidebar, dashboard metrics, history, movement tables, stock meters and empty states |
| static/ui.js | Navigation, focus, decision reason validation, confirmation dialog, duplicate-click guard, busy state and back-navigation recovery |
| templates/base.html | Semantic shell, messages, skip link, account controls and native dialog |
| templates/fields.html | CSRF token, hidden fields, label, help, form-level errors and field feedback |
| templates/entries.html, stock.html, pager.html | Shared record, stock and page navigation components |

## Tokens and use

Use the background, panel, raised and border variables to establish hierarchy. Use light neutral type for actions, muted text for metadata and tabular figures for balances. Crimson marks brand and selected actions. Pending and low balances use amber, available and approved records use green, and rejected or empty states use pink. Every state has visible text. A relative stock meter uses the highest current balance as its scale. It carries no supply target.

The local variable sans font provides the navigation, body, headings and numerals. The hero emphasizes a single word in an italic system serif. The primary button emphasizes the next workflow action. Neutral secondary buttons, icon and text links, clickable metrics, explicit clear links and pagination carry the other interactions. A 12px panel corner and 8px control corner keep similar objects recognizable.

## Interaction and accessibility

- Use an actual anchor for navigation, a POST button for a mutation and a native summary for each FAQ. Links are keyboard reachable, with a skip link at the start and a visible outline.
- Confirm inventory and account changes, reviews and cancellation through a native modal. Initial focus goes to the safe return action. Escape closes the dialog. Server rules still apply when scripting is disabled.
- Keep input labels and hints visible. Invalid posts return a focusable alert. A busy affordance discourages repeated clicks. Visible success text survives the redirect. Server-rendered results keep navigation and filtering independent of JavaScript.
- Layout shifts to labeled record cards on narrow screens. Filters wrap, long text can break, confirmation dialogs stay within the viewport and dashboard metrics collapse into smaller grids.
- Reduced motion disables entrance, drift and transition effects. Brief content reveals and hover feedback avoid delaying form submission. Flow, color and typography are shared through CSS variables. The frontend uses no remote scripts, trackers or WebGL.

[Desktop landing](screenshots/home.png) · [Phone landing](screenshots/home-mobile.png) · [Inventory overview](screenshots/admin.png) · [Donor phone](screenshots/donor-mobile.png)
