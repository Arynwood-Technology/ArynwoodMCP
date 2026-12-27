# Security Policy

Arynwood MCP is alpha software for one owner on one machine: local-first by design, and not
hardened for exposure beyond that machine. This page is the single place for what is
protected today and what isn't. What the project is and isn't meant to do is in
[docs/scope.md](docs/scope.md).

## Supported versions

Pre-1.0: only the latest release line (today **0.5.x**) and the latest commit on `main` receive
fixes. There are no maintained release branches. Update before reporting; the problem may
already be fixed.

## Reporting a vulnerability

Report it privately through GitHub's private vulnerability reporting:
**https://github.com/Arynwood-Technology/ArynwoodMCP/security/advisories/new**

Do not open a public GitHub issue for anything that could let someone else exploit it
before a fix ships — that includes remote code execution, auth bypass, SSRF, or
credential/token exposure. Low-severity findings (e.g. a missing header with no practical
exploit) can go in a regular GitHub issue.

Please include:

- the version (Settings, or the release you installed) and how you run it (packaged
  AppImage, `.deb`, Windows installer, or a source checkout);
- what an attacker can do, and what they need first (a web page you visit, a file you open,
  access to your network, a local account);
- steps to reproduce, with requests or a small proof of concept.

We acknowledge reports within **7 days**, and aim to fix critical problems in the next patch
release, with a GitHub security advisory that credits you unless you'd rather not be named.
There is no bug bounty program at this time.

### Thanks

People who reported a vulnerability privately and gave us time to fix it:

- Serhii Shunko ([@ccsimplyspolit](https://github.com/ccsimplyspolit)): three problems in Deploy, fixed in
  [0.5.7](docs/releases/0.5.7.md) ([GHSA-wmmp-r22m-74wr](https://github.com/Arynwood-Technology/ArynwoodMCP/security/advisories/GHSA-wmmp-r22m-74wr)).

## What is protected

- **Local by default.** The backend and, when this app starts it, Ollama bind to `127.0.0.1`.
  The backend refuses a non-loopback bind without `ARYNWOOD_API_KEY`, and remote clients
  always need the key. The key also protects `/metrics` and social-media files.
- **Web pages can't drive the local API.** HTTP and WebSocket requests under `/api` from a
  foreign or opaque (`null`) browser origin are refused before they reach any route. An
  exact Host check blocks DNS rebinding. State-changing actions such as tool installs need
  POST.
- **Approval before anything irreversible.** Agent tool calls are sorted into read-only,
  reversible, destructive and external-publish. A destructive or publishing call runs only
  after the owner's explicit yes, bound to that exact call, single-use and expiring. With
  nobody to approve, it's denied. That includes edits undo may not bring back: opening another project,
  replacing or cutting clips, clearing the timeline, and saving over a named file. Unreviewed MCP servers need approval for every call, and
  manifests can't grant themselves permission.
- **MCP definitions are checked again before dispatch.** Agent turns snapshot server tool
  definitions and refuse changed or removed definitions, duplicate tool names, and changed
  server configuration. Direct proxy calls also recheck their discovered definition.
  Arguments use JSON Schema validation with external schema retrieval disabled. This detects
  advertised changes; it cannot prove server behavior or trust a malicious first catalog.
- **Credential minimization.** Tool context and stored execution evidence redact common
  credential keys and token patterns. This is best-effort, not an egress policy or a guarantee
  that arbitrary secrets cannot reach a model.
- **Untrusted text is marked as untrusted.** Web results, knowledge excerpts, tool output, and
  messages from anyone but the owner reach the model inside `<untrusted-data>`. They are
  never quoted as the owner's own words, and can't write the tag that marks them.
- **Planted text can't quietly send your data out.** Marking text as untrusted doesn't stop a model from
  following it, so what a reply can send is limited in code. Pictures in a reply wait for a click and show
  their full address. Once a conversation has read outside text, a web search containing your private
  text waits for your yes, and a link in a reply that contains it shows the address and what it holds, and
  asks before opening. `tests/leak_harness.py` measures these ways out against a real model.
- **Planted text can't write itself into memory.** A memory the model writes after a conversation has read
  outside text stays out of every prompt until you confirm it. The gateway's memory files take only the
  owner's own words then.
- **Bounded outbound fetches.** Learning from a URL reaches public addresses only, with each
  redirect checked again, and is capped in size and time.
- **Community** talks to one Grove, the address the owner chose (`https://` unless it's on
  this computer), through the backend. The backend keeps the Grove sign-in, forwards only the
  Grove API areas the Community page uses, never sends Arynwood's API key or cookies, and
  doesn't follow redirects ([docs/community.md](docs/community.md)). Files and photos keep the
  Grove's own content policy (`sandbox`). Website previews are served at the Grove's signed
  preview address without the sign-in, sandboxed, and only the app may frame them.
- **The desktop app's cross-site loads.** WebKitGTK sends the packaged app's iframes and media
  with `Sec-Fetch-Site: cross-site` and no `Origin`. Only GET/HEAD of a short list of read-only
  paths pass the rule against such requests: html-tools pages, generated media, the Community
  page's pictures (a Grove's logo, photos in Messages, image files) and website previews. A
  preview's own fonts and module scripts arrive with `Origin: null` (it is sandboxed); that is
  accepted for preview GETs only.
- **Deploys** require a known SSH host key (from `~/.ssh/known_hosts`; an unknown one is refused, never
  added). Before sending credentials, the client rejects trusted RSA host keys below 2048 bits,
  ECDSA keys below 256 bits, and unrecognized host-key types. It offers only AES-CTR/AES-GCM
  ciphers and SHA-2 MACs, and signs in with only the key or password saved for that server. Uploads, deletes
  and listings stay inside the target folder, also when a symlink on the server points out of it. On a
  published page, the title, description and media address are text, never markup.
- **Files.** Project reads stay inside the project. Developer codebase tools (opt-in, source
  checkout only) skip credential files and bound their subprocesses.
- **Gateway** (experimental, off by default): over IRC it answers only the owner's services
  account, re-checked before any private reply goes out.
- **Check your setup:** `python -m backend.security` reports the security-relevant
  configuration without printing secrets. `--strict` fails on open warnings.

## Known gaps

These are current limits, not bugs to report. They're listed so a report about them can be
triaged quickly.

- **No OS sandbox.** Tools, sidecars and installers run with your user's file and network
  access. The protections above are application rules, not isolation.
- **Direct actions aren't under the approval policy.** Deploy, social publishing, studio and
  install buttons in the UI are owner actions. The approval gate covers agent tool calls.
- **The search and link checks match words, not meaning.** They find names, numbers, addresses and uncommon word
  pairs, also when run together or encoded. They miss paraphrases, translations, a secret split over several
  searches or links, and a single ordinary lowercase word. Personas without tools search with one sentence you
  typed, when it asks for a search, and show what they sent. Links in replies sent over IRC aren't checked.
- **Deploy trusts the server's own users.** Links are checked just before each action. Someone who can already
  write in the web folder could swap one in between.
- **No login.** With no API key, any local program has owner access, including to the
  Grove account signed in on the Community page. Setting a key needs every
  client updated; there is no login screen yet, and the WebSocket sends the key as a
  `?token=` query parameter.
- **No enforced offline mode.** Web search, URL learning, downloads, social APIs, publishing,
  deploys, IRC, a Grove on a server, and configured remote model, image or MCP servers all send
  data out when used.
  Automatic update checks contact GitHub at startup and every six hours while open, using
  public release metadata without credentials or workspace content; GitHub sees normal
  connection metadata, including the user's IP address.
  A chat endpoint receives each turn's prompt, including memories and knowledge excerpts; an
  image endpoint receives prompts and base images ([docs/endpoints.md](docs/endpoints.md)).
- **The Linux desktop build grants microphone and camera requests automatically**
  (`allow_media_permissions()` in `frontend/src-tauri/src/main.rs`). WebKitGTK has no
  permission prompt, and the Studio recorder needs the mic. The app loads only its own
  bundled frontend, but there is no per-request consent step.
- **Kdenlive tool calls** follow the approval tiers, but that's guidance to an LLM tool loop
  plus code checks, not a sandbox. Don't point it at a project you can't afford to have
  changed.
- **Secrets live in `.env`** (gitignored) and the local database. Never commit a real `.env`.

If you're running this on a shared or internet-reachable machine, treat every item
above as something to review before you do, not after. The checklist that must be complete
before Arynwood grows beyond one owner's machine is in [docs/scope.md](docs/scope.md).
