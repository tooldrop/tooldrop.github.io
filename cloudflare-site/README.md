> **NOTE (22 Oct 2026): deploy.sh currently FAILS silently (new pages 404). Deploy with wrangler from /tmp/wr instead: cd /tmp/wr && npx -y -p node@22 node /tmp/wr/node_modules/wrangler/bin/wrangler.js pages deploy dist --project-name tooldrop-hq --branch main**

# ToolDrop backup site (Cloudflare Pages)

`SITE_URL=https://trytooldrop.com python3 build.py` reads `data/tools.json` and writes `dist/`.

## Tool fields
`name, url, description, categories[], pricing (free|freemium|paid|unknown), pricingNote?, tags[], dateAdded, lastChecked, platforms[]?, featured?, newRelease?, affiliateUrl?, sponsored?, deal?, planNote?`

- `affiliateUrl` (optional, empty by default): if set, every Visit link for that tool uses it instead of `url`, gets
  `rel="sponsored nofollow noopener"` and a small "Affiliate link" note, and any page showing that link gets a one-line
  disclosure linked to `/disclosure/`. JSON-LD and llms files always keep the official `url`.
  To add one: set `"affiliateUrl": "https://vendor.com/?ref=tooldrop"` on the tool and rebuild.
- `sponsored` (optional): `true` renders a "Sponsored" label on the tool card and tool page, and a labelled Sponsored card above the list on that tool's category pages (the tool also stays in its normal place in the list). `featured` is editorial only and is never paid.

- `deal` (optional): a time-limited offer shown as a "Black Friday deal" box on the tool page and a "Deal" badge on cards.
  Shape: `{ "label": "Black Friday deal", "brand": "Tripo", "items": [ { "title", "detail", "code?", "starts?", "ends" } ] }`.
  `brand` is the name used in the offer button if it should differ from the listing name. Items with `ends` before the
  build date are omitted; the box and badge are hidden once every item has ended. Upcoming `starts` dates stay visible,
  phrased as "From 23 Nov to 2 Dec 2026".

- `planNote` (optional): a short "Which plan?" guide on the tool page (not a deal, and no card badge).
  Shape: `{ "label": "Which plan?", "cta": "See plans on ElevenLabs →", "items": [ { "title", "detail", "offer?": { "text", "ends?" } } ] }`.
  An `offer` line is omitted at build time once `ends` has passed, so a current first-month price can be removed easily.



## Generated extras
llms.txt, llms-full.txt, sitemap.xml, robots.txt (AI crawlers allowed), _headers, JSON-LD (WebSite + SearchAction,
Organization, ItemList, SoftwareApplication, BreadcrumbList), /compare/* pages (selection rules in build.py), /disclosure/.
An IndexNow key file lives in static/ and `submit_indexnow.py` can be run after deploy with `SITE_URL=https://trytooldrop.com`.

## Commercial use and export formats (staged 11 Nov 2026)

Optional per-tool fields in `data/tools.json`, filled only from the vendor's own pages:

- `commercialUse`: `yes` (allowed, incl. free plan or a paid-only tool), `paid` (paid plans only), `limited` (allowed with restrictions, see note), `no`, or `unknown`. Missing = `unknown`.
- `commercialUseNote`: one or two plain sentences summarising the terms.
- `commercialUseSource`: URL of the vendor page the note comes from (required unless `unknown`).
- `exportFormats`: list such as `["GLB","FBX","OBJ"]`; leave out if not verified.
- `exportFormatsSource`: URL for the formats.
- `rightsChecked`: date the above was checked (YYYY-MM-DD).

build.py shows these on cards (verified data only) and tool pages, adds "Commercial use" and "Export format" filter pills on the home page and category pages, and writes them into llms-full.txt.

## Last checked and platforms (staged 12 Nov 2026)

- `lastChecked` (required, YYYY-MM-DD): the last date we reviewed or updated the listing. build.py fails if it's missing.
  It shows as "Last checked" on every card and tool page, goes into llms-full.txt, and sets the tool page's sitemap lastmod.
  **The daily scout and any review must set `lastChecked` to today whenever they add, re-check or edit a listing**
  (pricing, spend, rights, platforms, affiliate link, description). Don't bump it for a tool nobody looked at.
  Seeded on 12 Nov 2026 from the latest real date already in the data: `dateAdded`, `rightsChecked`, `spend.checked`,
  or a known edit (Meshy and Tripo affiliate links 11 Nov; Descript and ElevenLabs affiliate links and the Cursor update 12 Nov).
  See lastchecked-platforms-seed-20261112.csv for each tool's basis.
- `platforms` (optional list, fixed vocabulary in build.py `PLATFORMS`): Web, Windows, macOS, Linux, iOS, Android, API (shown as
  "API / SDK"), CLI, Unity, Unreal (shown as "Unreal Engine"), Godot, Blender, VS Code, JetBrains, Figma, Chrome extension.
  Plugin hosts (Unity, Unreal, Godot, Blender, VS Code, JetBrains, Figma) only when the vendor ships a plugin, extension or
  bridge for that host, not just "exports work there". OSes only when the vendor names them. Output targets (e.g. an app
  builder that publishes to iOS) don't count. Empty or missing = "Not verified yet"; never guess.
  build.py fails on any value outside the vocabulary.
- `platformsSource`: URL of the vendor page the platforms came from. `platformsChecked`: date they were checked.
- The home and category pages get a "Platform:" filter (only values with at least one tool are shown) and a live
  "Showing X of N tools" count that updates as search and filters change, plus a "Clear filters" button in the empty state.

- `slug` (optional): overrides the slug made from `name`, so a renamed tool keeps its old URL (e.g. Charismatic Studio keeps /tool/charisma-ai/).

## Scripting / API access (staged 2 Dec 2026, preview only)

Optional per-tool fields, filled only from the vendor's own docs. Missing or empty = "Not verified yet"; never guess, and never copy from `platforms` or tags.

- `scripting`: list from the fixed vocabulary in build.py `SCRIPTING`: HTTP API, Python SDK, JavaScript SDK, C# SDK, Go SDK, Java SDK, Rust SDK, CLI, MCP server,
  Unity plugin, Unreal plugin, Godot plugin, Blender addon, Webhooks, JSON export only, None. build.py fails on any other value.
- `scriptingAuth` (`api-key` | `oauth` | `mixed`): required when `scripting` has HTTP API, and not allowed otherwise. It describes the HTTP API's auth only
  (e.g. an OAuth-only MCP server goes in the note, not here). An unauthenticated JSON endpoint is not entered as HTTP API.
- `scriptingNote`: optional, one or two plain sentences from the docs. `scriptingSource`: vendor URL (required when `scripting` is set).
  `scriptingChecked`: YYYY-MM-DD (required when `scripting` is set).
- Rules: official vendor docs only. HTTP API = documented authenticated HTTP API (not a JSON file export). SDKs must be official vendor libraries (curl/fetch
  examples don't count). CLI and MCP server must be vendor-documented. Engine plugin values only when the official plugin documents a scripting API
  (Blueprint, C#, GDScript, Python); a Bridge or import-only plugin stays on `platforms` only. "JSON export only" and "None" are verified negatives, must be
  the only value, and never count as scriptable.
- build.py adds a "Scripting / API:" filter (Scriptable, Has API, SDK, CLI, MCP, Engine plugin, Webhooks, No API; only pills with at least one match are shown),
  a "Scriptable via" card line (verified only) and tool-page row, and a line in llms-full.txt. Unverified tools are hidden when any scripting pill is on.
  URL param: `?scripting=has-api` etc. There is no JSON-LD output or compare-table column for it yet.
- Setting these fields does not bump `lastChecked`; use `scriptingChecked`.
