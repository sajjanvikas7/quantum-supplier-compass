<!-- LOVABLE:BEGIN -->
> [!IMPORTANT]
> This project is connected to [Lovable](https://lovable.dev). Avoid rewriting
> published git history — force pushing, or rebasing/amending/squashing commits
> that are already pushed — as it rewrites history on Lovable's side and the
> user will likely lose their project history.
>
> Commits you push to the connected branch sync back to Lovable and show up in
> the editor, so keep the branch in a working state.

## What Lovable manages

Rules outside this block are the project's own. Change the pieces below in
Lovable, not by hand. With the [Lovable MCP](https://mcp.lovable.dev)
connected, `send_message` asks Lovable to do it; otherwise ask the user to
use the editor.

- **Database.** Do not add or edit `supabase/migrations/` or `drizzle/`.
  Ask Lovable to change the schema.
- **Generated files.** Do not edit a file whose header says it is automatically
  generated.
- **AI gateway.** Keep model calls on Lovable's gateway, and keep
  `LOVABLE_API_KEY` out of browser code.
- **Connectors.** Lovable provides native connectors. `list_connectors` shows
  which are enabled; `get_connector_setup_url` only returns the dashboard link. When a
  connector is enabled, calls go through the connector gateway and need
  `LOVABLE_API_KEY`. When Lovable does not provide one, users can bring their
  own key and store it in Secrets.
- **Secrets.** Lovable manages them. Do not put secret values in the repo.
<!-- LOVABLE:END -->

## Project rules
- All risk rules (adjusted risk, colour bands, confidence words, top-5 score, action labels) live in `src/lib/risk.ts` with tests in `src/test/risk.test.ts`. Why: one source for the user's formulas.
- Supplier data is the bundled `src/data/suppliers.json`; never fetch it remotely. Why: user requirement.
- `src/components/SupplierMap.tsx` (React Flow) loads only via `React.lazy` inside `<ClientOnly>`. Why: it measures the DOM and must not run during SSR.
- The map lays nodes out from the measured container width at zoom 1 with pan/zoom off. Why: stays readable on phones and does not trap page scrolling.
- The slider year and selected supplier are URL search params (`years`, `supplier`). Why: views are shareable.
