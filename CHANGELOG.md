# Changelog

All notable changes to Arynwood MCP are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

Entries before this file existed (everything under "0.4.0" and earlier) are
reconstructed from git history for context, not a line-by-line commit log — treat
them as a summary, not a precise record.

## [Unreleased]

## [0.5.8] — 2026-12-26

### Security

- Links in replies are checked before you can open them. In a chat that has read a web page, document or tool result, a
  link whose address contains your private text shows the address and the words it found, and asks. Before, such a page
  could hide your data in a link.
- A memory Arynwood writes after reading a web page, document or tool result isn't used until you confirm it.
- Doc, Kona and Estra search the web only when a sentence asks for it, and send only that sentence. Before, words like
  "best" or "find" sent your whole message to the search service.
- In Kdenlive, opening another project, replacing or cutting clips, clearing the timeline, restoring a checkpoint,
  exporting subtitles and saving to a named file now need your approval.

### Changed

- Dependency updates. Python: `paramiko` 5.1 (adds a post-quantum key exchange for Deploy's SSH connections, used when
  both ends support it) and `watchdog` 7. Desktop shell: the notification plugin 2.8.1. Screens: minor and patch
  updates, including CodeMirror, Radix, React Router and Zustand. Tests and builds: `jsdom` 30, which removes a
  `parse5` version with a known denial-of-service problem (test tooling only, never in the app), and newer
  GitHub Actions.
- The desktop shell moves to Tauri 2.13 with the GTK 0.19 and WebKitGTK 3.1 bindings. That removes `glib` 0.18.5
  (RUSTSEC-2024-0429) and the unmaintained `chrono` and `proc-macro-error`, which earlier releases listed as known issues.

## [0.5.7] — 2026-12-26

### Security

Three problems in Deploy, reported privately by Serhii Shunko ([@ccsimplyspolit](https://github.com/ccsimplyspolit)). Thank you.

- A page made with **Publish HTML Page** treats its title, description and media address as text. Before,
  HTML or a script inside them ran for everyone who visited the page. The media address must be `http://`,
  `https://` or a path on the site.
- A symlink on the server can no longer take an upload, delete, listing, new folder or published page
  outside the target's web root. Links that stay inside it still work.
- Deploy signs in with only the key or password saved for that server. Before, it also offered the server
  the keys in your SSH agent and `~/.ssh`, even when a password was saved.

### Changed

- A Deploy server saved with no key path and no password no longer connects. Edit it and add one. For a key
  with a passphrase, enter the passphrase in the password field; it unlocks the key and isn't sent.
- `POST /api/deploy/targets/{id}/publish-page` no longer takes `extra_html`, which no screen used.

### Fixed

- The footer of a published page links to this project.

## [0.5.6] — 2026-12-26

### Security

- Pictures in a chat reply no longer load by themselves. A web page or document could plant
  instructions that made the model write private text, such as a saved memory, into a picture's
  address, and showing the reply would have requested that address. Each picture now shows its full
  address and waits for **Load picture**.
- Text from web pages, documents, tools and other people can no longer write the `<untrusted-data>`
  tag that marks it as outside material, so it can't end its own wrapper and pass as the app's or
  the owner's words. Evidence shortened to fit a model keeps its closing tag. Chat and the tool loop
  now share one wrapper (`backend/services/untrusted.py`).
- A web search the model writes can't carry private text out unnoticed. Once a conversation has read
  outside text (a web page, a learned document, an attached file, a tool's output), each search is
  compared with your memories, notes, files and earlier messages. If it contains a name, number or phrase
  from them that you didn't type in your current message, the turn pauses, shows you the exact search and
  sends it only if you say so. With no answer, it isn't sent. Paraphrases aren't caught; see
  [Known gaps](SECURITY.md#known-gaps).
- Doc, Kona and Estra no longer send an attached file's text to the search service. Their automatic web
  search uses only the words you typed.
- Dependencies with published advisories: soupsieve 4.1.6, opentelemetry-api 1.46.2, certifi 2026.11.20,
  and in the desktop shell serde_json 1.0.157, url 2.5.9, rustix 1.1.7 and cookie 0.18.4. The Vite
  development server is updated too; it isn't part of the packages.

### Added

- The app says when its screens and its backend are different releases: a notice at the top of the
  window and a Version row in System status, with the fix. This happens when another backend holds
  port 8010, or when a desktop build packages another release's backend; before, the only sign was
  out-of-date screens (#24). `/api/system/status` now reports `version`.
- The Community page shows which Grove release its screens match ("Screens from Grove 0.7.5") beside
  the connected Grove's own version, so an out-of-date copy is visible without comparing screens.

### Fixed

- The Dashboard's small chat shows approval requests. Before, a request there stayed hidden and was
  refused after two minutes.
- With no model servers registered, the Dashboard no longer asks the backend for the list nonstop.
- Design Center's **Download Instead**, and its download buttons for video results and LoRA files, saved
  nothing in the desktop app while saying "Downloaded": the app's web view drops downloads started inside
  a tool's frame. The app's window now saves them, into Downloads, and the same goes for Client Intake's
  **Publish** (the generated website). Design Center's **Save Here** was not affected.
- `scripts/verify-release.sh` and `scripts/sign-release.sh` read a relative `--key` path from the
  folder they were run in. Before, both looked for it inside the release folder, so the documented
  `--key old.asc` failed with "no such key file", and signing with a relative key reported a failure
  after the files were already signed.

### Changed

- The frozen-backend smoke test fails when the backend binary isn't the checkout's version, so a
  build can't reuse a backend copied from an installed release (#24).
- The Community screens' notice now names Grove 0.7.5: Grove's screens changed after 0.7.1 only in
  places already in Arynwood (IRC fixes, toolchain). Grove's new fuzz test for website previews is
  included.

- The `.deb` names its maintainer (Arynwood Technology), homepage and a full description, so
  package tools and Ubuntu's App Center no longer show "arynwood" and "(none)". The Windows
  installer's publisher stays "arynwood": it names the registry key that an upgrade reads to
  find the previous install, so changing it needs an installer migration first.
- Copyright © 2025-2026 Arynwood LLC: in the README, the Windows installer's file details,
  and a Debian copyright file plus the license text in `/usr/share/doc/arynwood-mcp/` of the `.deb`.

## [0.5.5] — 2026-11-03

### Added

- Releases carry `arynwood-mcp_<version>_provenance.intoto.jsonl`: every package's build
  attestation in one file, checked against each package before Verify release artifacts
  attaches it. `gh attestation verify <package> --bundle <file>` checks a download against it.

### Changed

- Frontend toolchain: Vite 8, ESLint 10, TypeScript 6.0 and lucide-react 1.x.
  Vite's build step is about ten times faster.
- CI and release workflows use the current major versions of GitHub's checkout,
  artifact and Pages actions.
- The AppImage sets `GDK_BACKEND=x11` itself unless you set one, so it keeps running
  under X11 as before; the updated bundler's launch hook no longer does it.

### Removed

- Community's genie lamp and Make a wish form, including the admin wishes panel
  and wish API relay paths. Existing data on the Grove is left intact.

### Security

- Update certifi's trust bundle and setuptools' Windows wheel handling to patched
  releases. Regenerate both hashed Python dependency locks alongside the FastAPI,
  ddgs, jsonschema, pytest and PyInstaller updates; check input/lock consistency in CI.
- Update frontend dependencies, including the Tauri CLI and Vitest fixes.
- Update the desktop shell's Rust dependencies (Tauri 2.12.5, shell and notification
  plugins), removing `fxhash` and the advisory-affected `rand` 0.7.
- Deploy refuses to connect when the trusted SSH host key for a target is weaker
  than 2048-bit RSA or 256-bit ECDSA, or is a key type it doesn't recognize, before
  sending any credentials.

## [0.5.4] — 2026-10-25

### Changed

- **Arynwood MCP is now open source, under the GNU AGPL-3.0-only.** Releases up to and including
  0.5.3 shipped under the earlier Arynwood MCP Source-Available License. The Arynwood tree logo
  and app icons stay all rights reserved. Report vulnerabilities through GitHub's private
  vulnerability reporting (see `SECURITY.md`).

### Security

- **Zod 4.6.7** (was 4.4.3; GHSA-mrhx-c7xc-m3w5). Zod is used only by a lint plugin during
  development, so no package shipped it.

### Added

- **Build provenance for every package.** The AppImage, `.deb` and Windows installer each get a
  GitHub build attestation from the workflow that built them, and release verification refuses
  a package without one made from the tag being released. Check a download with
  `gh attestation verify <file> -R Arynwood-Technology/ArynwoodMCP`. The packages are still not
  code-signed.
- **Signed checksums, starting with 0.5.4.** `scripts/sign-release.sh`
  writes `SHA256SUMS` for every package and signs it (`SHA256SUMS.asc`) with the owner's OpenPGP key;
  `scripts/verify-release.sh` checks a download against both. The release key (fingerprint
  `C536 F3C4 689A 1734 920A  0E5B F1F8 0C83 C593 8FF0`) is in `docs/release-signing-key.asc`; 0.5.4 is the first signed
  release. See `docs/release-signing.md`.

### Fixed

- **Microphone recording in the Linux desktop app.** Record raw samples through Web Audio,
  avoiding a WebKitGTK/GStreamer MediaRecorder failure that produced empty recordings. Stop
  opens the take for review, trimming, saving, or sending to Music Lab.
- **Linux WebAudio playback.** Bundle GStreamer's `interleave` plugin, needed by Music Lab's
  audition path. Reload preloaded audition media when attaching WebAudio so the
  first Play advances. Media checks cover WebAudio and synthetic microphone capture.

### Security

- Music downloads accept only jamendo.com and its subdomains; lookalike domains are refused.
- Community IRC treats unusual channel/nickname strings as ordinary names. NickServ passwords
  are removed from browser local storage; enter yours again when needed.
- Social sign-in completion messages must come from the popup opened by that page.
- Backend responses protect against content-type guessing, referrer disclosure and unwanted
  framing. WebSocket API keys are redacted from access and connection logs.
- Unix database files and the default data folder are private to their owner. Studio/Music Lab
  in-memory uploads stop at 512 MB; voice model imports stream with a 1 GB limit and plain names.
- The desktop app blocks inline scripts and JavaScript eval, limits connections to its backend,
  Tauri and GitHub update checks, and blocks embedded objects and outside form targets.
- `/docs` and `/redoc` no longer load third-party scripts on the backend origin. The OpenAPI
  description remains at `/openapi.json`; a generated API reference is in `docs/api/`.
- Build actions are pinned to exact revisions and repository permissions default to read-only.

### Desktop dependencies

- Update `rand` to 0.8.6 (RUSTSEC-2026-0097), `serde_with` to 3.21.0
  (GHSA-7gcf-g7xr-8hxj), and `tokio` to 1.53.3 (RUSTSEC-2026-0386).
  The upstream Linux `glib` advisory and unmaintained transitive crates remain; see
  `docs/scorecard-status.md`.

- Pin Rust Tauri and npm API together at 2.12.4; source builds need Rust 1.90 or newer.
- Update FastAPI, uvicorn, python-dotenv, ollama and ddgs. Dependency updates are not presented
  as CVE fixes without verified advisory evidence.

## [0.5.3] — 2026-10-23

### Security

- **Pillow 13.0.0** (was 12.3.0, which has 35 published advisories: buffer overflows,
  use-after-free and decompression-bomb bypasses in its image decoders, and MCP opens pictures
  with it). Pillow 13 needs Python 3.11, so a source checkout now needs Python 3.11 or newer
  (3.10 reaches end of life this month). CI tests 3.11; Linux release builds use 3.12, as the
  Windows build already did.
- **A picture uploaded for a social post is only ever a picture.** The upload's own file name
  chose the saved extension, so a web page uploaded as the "image" was served as `text/html`
  from Arynwood's own address (and the extension wasn't checked for path characters). Uploads are
  now decoded and saved again (JPEG, PNG or WebP, EXIF and location dropped) under a name chosen
  by the backend, and both addresses that serve them (`/social-media/` and
  `/api/social/media/`) send only pictures, with `nosniff` and a sandboxing policy.

### Changed

- CI, release and demo builds run on Node.js 22.23.4 (the October 21 security release). Three of
  the workflows used Node 20, which no longer gets security fixes.

## [0.5.2] — 2026-10-22

### Added

- **Community screens from Arynwood Grove 0.7.1** (they were 0.4.2). The Community page has
  Grove's side menu and everything it added: Messages between members (photos and files,
  unread count and optional notifications), Public chat when the Grove opens a room to
  members, Lists with tabs, a space's Files with versions and previews, Webmaster tools and
  the site editor with live previews and notes, Look & feel, Grove admin, workspace setup and
  the wish lamp. Peer-to-peer messages are gone, as they are from Grove. Needs a Grove on 0.7.1
  or later; with an older Grove the newer sections show errors until it is updated.

### Fixed

- **Desktop app: html-tools and media load again.** WebKitGTK sends the packaged app's iframes
  and `<img>`/`<audio>`/`<video>` loads with `Sec-Fetch-Site: cross-site` and no `Origin`, so
  the rule against cross-site requests refused Client Intake, Flowchart, Terminal Hub, Design
  Center and media playback in every packaged build since 0.4.6. GET/HEAD of a short list of
  read-only paths pass that rule now; html-tools pages may be framed only by the app.
- **Website previews show their stylesheets and pictures in the desktop app** (and on a Grove in
  Safari, fixed in Grove 0.7.2). In a sandboxed frame WebKit matched the preview policy's
  `'self'` to nothing; the policy now names the preview's own address.
- **The system prompt stays when `/api/show` fails.** A failed template check counted as "keeps
  the system prompt", so hermes3's tool rounds went out without one. Each family's pinned answer
  is used instead, with a warning.
- **Context sizes show in Chat again.** Run evidence redacted `estimated_tokens` and
  `budget_tokens` as if they were credentials, so "Context: ~X of Y tokens" never appeared.
- **CPU chat** fits central's prompt into a small context (a compact profile at 4,096 tokens or
  less), and a bare greeting gets a short reply instead of a tool round. Agent Config's **Use
  tools** setting turns native tools, tool servers and automatic web search off in every chat,
  gateway turns included.

### Changed

- The Community pass-through now also reaches Grove's Messages, Public chat, admin, look,
  webmaster and wish areas, streams files instead of reading them whole (JSON answers keep
  their 32 MB limit), keeps the Grove's own content policy on files and photos, and no longer
  reaches the peer-message areas. Starting a local Grove no longer requires an `nkn/` folder.
- The desktop app's content policy allows stylesheets and fonts from `http://localhost:*`, for
  the site editor's preview of a page that isn't saved yet.

## [0.5.1] — 2026-10-10

### Added

- **Managing Community spaces** (screens from Arynwood Grove 0.4.2). Owners rename a space and
  give it a topic that every member sees under its name, make other members owners, and delete
  the space for everyone after typing its name; a space always keeps an owner. Tasks can be
  assigned from the Calendar as well as Tasks, and a private task only to yourself. Needs Grove
  0.4.2 or later; with an older Grove these actions say to update it.

## [0.5.0] — 2026-10-10

### Fixed

- **Community with a Grove on a server.** A Grove behind Cloudflare or nginx compresses its
  answers, and Arynwood passed them to the Community page still compressed, so the page
  couldn't read them. Answers are now unpacked first (the size limit counts the unpacked
  size), and live change notices are requested uncompressed. Checked against
  community.arynwood.com.
- The relay for the host's IRC and peer-message sockets now always closes the Grove's side,
  even when it is interrupted while closing. A test caught this about one run in five.

### Changed

- **Readable everywhere.** A contrast check of every page found text below the 4.5:1
  standard, and all of it now passes. In Chat your own messages use the darker green
  (1.78:1 before, 5.98:1 now). Start Ollama, Saved, delete and recording buttons have darker
  fills behind their white text. Purple left over from the old look is now green-teal, or a
  lighter violet where it marks a category, and grey "stopped" labels are lighter.
- The Community screens match Arynwood Grove 0.4.1, including its readable avatar colours.

### Security

- `urllib3` 2.8 and `h2` 4.4.1 are now required (PYSEC-2026-4175, -4176, -4177 and
  PYSEC-2026-3628). Frontend packages are updated within their versions, including the
  `source-map-js` fix (GHSA-68fv-2mgg-jv7q). The Rust crates `anyhow`, `event-listener` and
  `quick-xml` are updated (RUSTSEC-2026-0190, -0221, -0194, -0195; `quick-xml` is only built
  for macOS). npm audit, pip-audit and cargo audit report no known vulnerabilities.

## [0.4.9] — 2026-10-10

### Added

- **Community inside the app.** The Community page now opens your Grove's spaces — day
  planner and calendar, tasks, lists, notes, board, discussion, members and invitations —
  instead of only launching it in a browser. A Grove's host also gets its IRC rooms, peer
  messages and Mail. The screens come from Arynwood Grove 0.4.0.
- **Choose your Grove:** the one on this computer (started from the page) or one on a server,
  by its `https://` address. Pasting an invitation to a different Grove asks before switching.
- Arynwood's backend passes the page's requests, live change notices and the host's sockets
  to that one Grove and keeps the Grove sign-in, so you stay signed in. It never forwards
  Arynwood's own credentials and doesn't follow a Grove's redirects. See
  [docs/community.md](docs/community.md).

### Changed

- **Charcoal and green-teal look** with larger, brighter text across the workspace and Design
  Center. Buttons with white text use a darker green so they stay readable.
- The Dashboard opens with a short welcome; the sidebar is wider and labelled "Arynwood MCP".
- The Tools and Publish pages no longer crash when the backend is offline; Publish says why
  and offers Retry.

## [0.4.8] — 2026-10-09

### Added

- **Automatic update notices.** Arynwood checks GitHub's latest stable release at startup
  and every six hours while open, and displays a dismissible banner across the workspace.
  **View update** opens the official release page in the system browser; installation is
  manual. Dismissal is remembered for that version; later versions show a new notice.
- Checks use public release metadata only, without credentials or workspace content, with
  a ten-second timeout and a bounded response. Offline and rate-limited checks stay quiet
  and retry at the next interval. The public demo does not check for updates.

Users on 0.4.7 or earlier must install 0.4.8 manually once to receive future notices.

## [0.4.7] — 2026-10-09

One program for every computer: features that need an NVIDIA GPU are marked, and an endpoint
on another computer can run what this one can't.

### Added

- **CPU mode**, set in Tools (Auto, On, Off). Auto turns it on when no NVIDIA GPU is found.
  Tools that need one are marked and can't be started, and the backend refuses them too.
  Music and Video Studio keep their CPU features and mark the GPU ones. Chat on this computer's
  CPU uses a 6144-token context, keeps the model loaded for an hour, loads it when the app
  opens, gives background summaries longer, and says that the CPU is working.
- **Endpoints for chat.** The server chosen on the Servers page (Use for chat) is remembered
  across launches, an OpenAI-compatible server can carry its own chat model, and its model
  list shows in the palette and status drawer. Guide: `docs/endpoints.md`.
- **Endpoints for images.** Design Center's AI Gen can use any OpenAI-compatible images API
  (Servers → Use for images) instead of local Stable Diffusion, for text-to-image and
  image-to-image.
- **Installer presets** in the backend's `.env`: `ARYNWOOD_ENDPOINT_URL`, `_TYPE`, `_TOKEN`,
  `_MODEL`, `_IMAGE_MODEL`, `_NAME`, and `ARYNWOOD_CPU_MODE`.

### Fixed

- Empty in-scope memory skips embedding and vector requests instead of delaying a new chat.
- Chat waits for the saved server to load before sending, preventing an early message
  after launch from falling back to Local Ollama.
- **Arynwood (central) kept its instructions only on rounds without tools.** Ollama's
  hermes3 template leaves the system prompt out whenever tools are attached, so on most
  replies, since 0.4.6 made Hermes 3 the default, the model saw neither the persona, nor
  memories, Agent Config notes or the rule to treat web and tool content as data. The same
  held for the Kdenlive tool loop's instructions. For a template like that, Arynwood now
  sends the instructions as the first user message.
- The backend no longer outlives a crashed or killed app. It used to keep port 8010, so the
  next launch failed until it was killed by hand. It now exits within a couple of seconds of
  the app, and a relaunch waits for it.

### Security

- MCP agent and proxy calls bind discovered tool metadata to the reviewed operation and
  re-fetch definitions before dispatch. Changed or removed tools, duplicate catalog names,
  and changed server configuration fail closed. Manifests still cannot grant permission.
- Tool arguments use JSON Schema validation with external reference retrieval disabled.
- Common credentials are redacted from tool context, stored steps and runtime evidence;
  shared dispatch logs use intent digests instead of arguments. Redaction is best-effort.
- The Servers API no longer returns stored tokens to the page; it reports only whether one
  is set.

### Changed

- Trained LoRAs start at weight 0.6 in the Design Center instead of 1.0. On the Arynwood SDXL
  LoRA, full weight washed every image into its training set's pastel haze and ignored the
  prompt; 0.6 kept the style and followed the prompt.
- A LoRA whose project record doesn't say which checkpoint it was trained on is generated on
  the checkpoint its own file names (kohya's `ss_sd_model_name`), not on a guess.

### Removed

- The Chatterbox voice library no longer comes with preset voices. They were Tortoise TTS's
  sample voices, many cloned from real people, so the library now starts empty: you add
  your own voice, or one you have permission to use. Voices you've already saved stay on
  your machine.

## [0.4.6] — 2026-10-04

### Security

If you run 0.4.5, update: the first two items below close holes in that release.

- Web pages can no longer read or call the local API. HTTP and WebSocket requests from a
  foreign or opaque (`null`) browser origin are refused before they reach any route. 0.4.5
  accepted `null`, which sandboxed iframes and local files send. An exact Host check
  blocks DNS rebinding.
- Tool installs need a POST. In 0.4.5 a plain link or image on any web page could start
  one through `GET /api/tools/{id}/install/stream`.
- The backend refuses to listen beyond loopback without `ARYNWOOD_API_KEY`. Remote clients
  need the key, which also protects `/metrics` and social-media files.
- Learning from a URL reaches public addresses only. Each redirect is checked again;
  private and local addresses, proxies and HTTPS downgrades are refused; responses are
  capped at 5 MiB and 30 seconds.
- Deploys require a known SSH host key and keep uploads inside the target folder.
- `start.sh` no longer starts unattended YouTube publishing unless
  `ARYNWOOD_ENABLE_AUTO_PUBLISH=1`.
- Tool calls share one policy (`backend/services/tool_policy.py`). Unreviewed MCP servers
  need approval for every call. An approval is single-use, expires, and covers only the
  exact call it was given for; direct API calls that would need one are refused, and only
  a real yes counts.
- Project file reads stay inside the project: sibling folders with a matching prefix, and
  symlinks that lead out, are refused. Developer codebase tools skip credential files,
  bound their subprocesses, need approval to run tests or lint, and aren't available in
  packaged builds.
- HTML tool files are resolved and confined to their folder.
- `python -m backend.security` reports the security-relevant configuration, without
  printing secrets.
- Gateway: what someone else says never reaches your prompts as your own words. The
  "recent conversations" block, quoted to `central` as "User:", used to read gateway
  conversations with other people in them. Messages saved by non-owner turns are now
  tagged, kept out of other conversations, and shown to your own turns only as untrusted
  data. Existing conversations are tagged once, on the first start.
- Gateway IRC: a private reply or approval request goes out only after re-checking that the
  nick is still logged in as your account. Model output can't send CTCP requests.

### Changed

- The bundled personas and the tool-calling agent now use `hermes3:8b` (Nous Research's
  Hermes 3, built on Meta's Llama 3.1). Run `ollama pull hermes3:8b` after updating. It was
  chosen by a [benchmark of eight models on a 12 GB card](https://github.com/Arynwood-Technology/local-ai-benchmarks/blob/main/TOOL-CALLING.md):
  it made Arynwood's tool decisions as well as the previous model, never followed
  instructions planted in tool results, and ran 2.5 times as fast in about 5 GB less memory.
  Personas in your own `personas.local.json` keep their models.
- Model examples in the Model Manager and Tool Library name only models from US companies
  (Meta, Google, OpenAI, Microsoft, IBM, NVIDIA, Nous Research, Snowflake), and a persona with
  no model set falls back to `hermes3:8b`.
- The live evals take `ARYNWOOD_EVAL_MODEL`, so a candidate model can be compared before
  switching: `ARYNWOOD_EVAL_MODEL=<model> pytest tests/ -m eval`.
- The headless gateway is experimental and parked, as an owner-only remote control. The
  desktop backend serves `/api/gateway` only with `ARYNWOOD_ENABLE_GATEWAY=1`; the daemon
  turns it on by itself. Over IRC it answers only `owner_accounts`. `answer_strangers` and
  `known_accounts` are gone, and everyone else is ignored.
- Fonts are served by the app itself, so opening it makes no requests to Google Fonts.
- The Tool Library lists only tools Arynwood integrates; unreviewed entries were removed.
- The hand-drawn Arynwood tree replaces the earlier stained-glass logo: the sidebar,
  Arynwood's chat avatar and thinking indicator, and the browser-tab icon. In the app the
  drawing is used unchanged with its glowing core and halo drawn in code, and the mark dims
  to an eclipse while Arynwood can't reach its model. The desktop app icons are a render of
  that glowing mark, so the black ring stays visible on dark taskbars.
- Codebase tools are served in-process by whichever backend runs the turn, instead of
  over HTTP to port 8010.
- The tool agent's instructions say that calling a destructive tool is how it asks for
  approval, instead of asking for confirmation in prose.

### Added

- Experimental headless gateway, off by default (`docs/gateway.md`), run from a source
  checkout with `python -m backend.gateway`:
  - persistent sessions over a loopback HTTP/WebSocket API, with `owner`, `known` and
    `stranger` trust levels; only owner turns see your memories, notes, documents, tools
    or web search;
  - a conversational tool loop with the desktop's approval, validation and
    repeat-detection rules;
  - file memory: `MEMORY.md` and dated notes you can edit, written only from your own
    turns;
  - an IRC adapter for your own server. It recognises you by services account, never by
    nick, and destructive actions are approved with `approve <code>`.

### Fixed

- After Kdenlive tools ran, Arynwood could tell you it had no access, or that a denied delete
  had succeeded. Found in live testing with Hermes 3: the tool loop handed the reply only the
  model's own summary, which was sometimes empty or echoed an earlier reply. The reply now
  gets a factual record of every call (done, denied, rejected or failed), taken from what
  actually ran, and Arynwood states it in plain words before the reply. A tool error returned
  as a normal result counts as failed.
- `find_clip` is a read-only lookup and no longer asks for approval.
- The Kdenlive instructions tell the model never to guess a clip id and to look it up first.
- Stable Diffusion recovers when A1111 fails partway through unloading a model, instead of
  failing every later generation with a tensor type mismatch.
- A LoRA generates on the checkpoint it was trained on. An SDXL LoRA on the SD 1.5
  checkpoint silently did nothing.
- Optional per-persona `llm.num_predict` overrides short model output caps while
  reserving matching context space, allowing writing models to finish longer scenes.
- Evidence-handling instructions distinguish supplied tags from original prose.
- Arynwood's conversation instructions now prioritize the user's task, checklist
  order, and copyable output over generic topic summaries and persona referrals.
  Shorter instructions also leave more context space for the conversation.
- Conversation summaries retain the pending step, user corrections, and requested
  pace/format; empty memory results no longer imply the current chat is forgotten.
- Native tool round-limit replies preserve the real user request and requested
  format, and fit the final request to the context budget before generation.
- A tool call placed in a later code block of a reply (after a quoted file, say) is now
  run instead of being shown to the user as raw JSON.
- `find_symbol` finds module-level constants and assignments, and an empty result
  points the model to `search_code`.

## [0.4.5] — 2026-09-29

### Added

- Windows x64 desktop alpha (`arynwood-mcp_0.4.5_x64-setup.exe`): unsigned per-user
  NSIS installer, PowerShell launch/build scripts, packaged-backend smoke test, and
  Windows CI artifacts. Linux AppImage and `.deb` packages are published alongside it.
- Native Windows user-data and virtual-environment paths, browser opening, and
  desktop process-tree cleanup through a Windows Job Object.
- Explicit errors for optional Linux-only tool installation and Community launch.

See `docs/windows.md` for installation, build instructions and the checks still
outstanding on Windows.

## [0.4.4] — 2026-09-26

### Fixed

- Release notes select the requested version even when `[Unreleased]` is empty;
  checksum filenames match packages downloaded together from GitHub Releases.
- AppImage launchers are now readable/executable by every user, with a check of the
  repacked archive before checksums and upload. This fixes `AppRun.wrapped: Permission denied`
  when the runtime mounts the image with a different owner.
- Linux releases build on Ubuntu 22.04 instead of a moving runner, lowering the glibc
  baseline. GStreamer staging also supports its separate video conversion/scaling plugins.

### Added

- AppStream metadata (`frontend/src-tauri/linux/com.arynwood.mcp.metainfo.xml`), shipped in the AppImage and
  `.deb` at `/usr/share/metainfo/`, so software catalogs such as AppImageHub can describe the app. The desktop
  entry now has a category (Development) and a short description; it previously had an empty `Categories=`.

### Changed

- README opening now describes the packaged alpha the same way arynwood.com/mcp/ does.

- Added provider-aware chat execution, structured streamed tool-call preservation,
  whole-request context budgeting, token-eviction history summaries, project-scoped
  retrieval, revisioned memory proposals, durable index retries, staged knowledge
  activation, typed MCP result handling, persistent run evidence, and cancellable
  chat turns.
- Added project selection, execution evidence, and Stop controls to Chat. See
  `inprovements.md` for the complete implementation tracker and remaining work.

## [0.4.3] — 2026-09-21

### Added

- **Release tooling for the desktop build:** `scripts/stage_gstreamer_plugins.sh` (the curated GStreamer plugin set the
  AppImage bundles) and `scripts/check_webkit_media.py` (plays WAV/MP3/MP4 and records in a real WebKitGTK under any
  plugin set — the acceptance test for a built AppImage). Both are described in `CLAUDE.md`.
- `DownloadButton` / `lib/download.ts` (save a backend file under a chosen name), `apiUrl()` in `lib/api.ts`, `lib/mic.ts`
  (`openMicStream`, `usableInputs`, `describeMicError`), and Music Lab's `useMusicCapabilities` / `FailedMusicJobs` —
  each with tests (93 frontend tests now).
- Two optional per-persona `models.json` fields: `app_aware: false` lets a
  persona built entirely around its own system instructions skip the
  app-environment preamble (GPU tools, Kdenlive control, etc.) it has no
  real access to — every persona was claiming those capabilities
  unconditionally before this, which measurably pulled a persona with no
  such access toward generic "capable assistant" behavior instead of its
  own established voice. `llm.num_ctx` lets a persona with an unusually
  large system prompt override the app-wide context ceiling so its own
  instructions don't crowd out conversation history and the reply itself.
- **Your own personas, without touching the app.** `personas.local.json` in the per-user data
  directory (or `ARYNWOOD_PERSONAS_FILE`) is merged over the bundled personas at runtime, in
  the source checkout and the packaged app alike — see `docs/customizing-personas.md`.
- A versioned pre-push guard (`scripts/install-hooks.sh`, `scripts/push-guard.py`) that
  refuses pushes containing content matching a private denylist, restricts public remotes to
  `main` and version tags, and fails closed.
- Doc, Kona, Glyph and Estra now ship with real system prompts and tuned default models
  (they had none), a `generate_spreadsheet` tool for Glyph, and opt-in codebase tools
  (`ARYNWOOD_ENABLE_CODEBASE_TOOLS=1`).

### Changed

- **The DJ Toolkit is a tool inside Music, not a sidebar destination.** It's a small "DJ Toolkit" button
  in the Music page's sidebar strip (next to Refresh) that opens the same page, with a "Back to Music" link, and
  Music stays highlighted in the sidebar while you're there. It is a launcher for Flatpak/desktop apps on
  Linux, so it no longer takes a top-level slot for everyone. Its content is now generic: the "open my DJ project's
  README / learning plan" buttons (which read a fixed folder on one machine) and the hardcoded "installed
  version" numbers and "already applied on this machine" tips were removed.

### Fixed

- **Nothing played, and every download saved the wrong file, in the desktop app.** `main.tsx` patches
  `fetch()` so `/api/...` reaches the backend, but `<audio src>`, `<video src>`, `<a href>` and `new Audio()`
  can't be patched: a relative `/api/...` there resolved against the app's own origin, which answers with its
  own `index.html` (`MEDIA_ERR_SRC_NOT_SUPPORTED`), and the Download button saved that HTML page under a
  name like `audio`. Media and link URLs now go through `apiUrl()`. Downloads fetch the file and save the blob
  (`DownloadButton` / `lib/download.ts`) — measured in real WebKitGTK, an `<a download>` to another origin is
  silently ignored, while a blob download honours the filename. The desktop shell no longer overrides the
  filename WebKit suggests (it used the URL's last path segment, so a blob saved as a bare UUID).
- **The desktop app's Content-Security-Policy blocked every `blob:` media URL** (no `media-src`, and
  `default-src` lacks `blob:`) — so a clip or take you had just loaded from disk, and the recorder's own
  preview, could never play. Added `media-src 'self' blob: data: http://localhost:*` and `blob:`/`data:` to
  `connect-src`.
- **Music Lab's Record tab could not record in the desktop app**: `new MediaRecorder(stream)` threw
  "unsupported on this platform" (and, once that was fixed, recorded 0 bytes) because the AppImage lacked the
  GStreamer plugins WebKitGTK's recorder needs (`transcode`, `voaacenc`, `encoding`). Also bundled:
  `debugutilsbad` (fake sinks WebKit puts in every media pipeline — their absence logged GStreamer assertions on
  each `<audio>`), `videofilter`, `deinterlace`, `subenc`, `gio`, `autoconvert`.

- **The desktop app's window went solid grey the first time it touched audio or video.** The AppImage
  bundled GStreamer's libraries but none of its plugins, and WebKitGTK does all media through GStreamer —
  so there was no audio sink (`GStreamer element autoaudiosink not found`), and WebKit crashed its renderer
  process on a NULL sink while the app and backend kept running. Music Lab playback, Video Studio preview and
  microphone recording in the packaged app all depended on it. The AppImage now bundles the ~40 GStreamer
  plugins a web view needs (`scripts/stage_gstreamer_plugins.sh`, `bundleMediaFramework`); the `.deb` was never
  affected (it uses the system's GStreamer).

- **Music Lab: "Generate"/"Jam" stayed disabled if you started the Song Generation sidecar after
  opening the tab.** The provider list was fetched only when the tab first appeared, so it stayed empty
  (with a warning telling you to start a sidecar that was already running) until you switched tabs and
  back. It is now fetched whenever the sidecar becomes ready — and asked for again if the sidecar is up but
  hasn't finished probing its providers — with an accurate message and a "try again" button if it never
  answers.
- **Microphone recording failed with "Invalid constraint" in the desktop app.** The recorder requested the
  first listed input by an `exact` device id — but before the first permission grant browsers list devices
  with a blank id, and WebKitGTK rejects such a request (and its error isn't a `DOMException`, so the
  friendly message was skipped too). Devices with blank ids are no longer offered, the chosen device is
  requested as a preference rather than a requirement, and if the browser still refuses it recording
  retries with the default input. Applies to Music Lab's recorder and the Video Studio voiceover recorder.
- **Music Lab hid why a generation failed.** A request the backend rejected showed only "Could not start
  generation", and a job that failed inside the sidecar (a model crash, audio it couldn't decode) simply
  vanished from the "Generating" list. Both now show the actual reason, and a failed job stays visible
  until you dismiss it.

- **Kdenlive tool-calling was completely dark in every build**, packaged app
  included — `mcp/config/mcp_servers.json` didn't exist, so no chat message
  could ever reach the MCP gate/tool-calling loop regardless of whether
  `mcp-kdenlive.service` was running. Registered the server and confirmed a
  live gate-dispatch + tool round-trip end-to-end.
- **The above also uncovered a packaged-build-only path-resolution bug** in
  `backend/routers/mcp_proxy.py`: it located its config file via a hand-rolled
  `__file__`-relative chain that doesn't reliably survive PyInstaller's module
  repacking (the exact anti-pattern `_frozen.py` exists to replace). Fixed to
  use the same `app_base_dir()`/`user_data_dir()` split as the database, since
  this file is personal per-install config, not bundled app payload — a
  packaged build now reads/writes it from the XDG data dir instead of a
  read-only path inside the AppImage. The same unmigrated pattern still exists
  in `music.py`, `lora.py`, `tools.py`, `system.py`, and `gpu_jobs.py` — since
  audited and fixed (see below).
- **59 real correctness bugs in the frontend**, found while auditing the
  (already-red) ESLint baseline rather than assuming it was all style noise:
  two `rules-of-hooks` violations, impure calls reachable from render,
  use-before-declaration closures, silently swallowed errors, and effect/
  dependency issues across 20 files. `docs/architecture.md` and
  `docs/troubleshooting.md` also had a stale `mcp_servers.json` example
  missing its required `mcpServers` wrapper key — fixed.
- **External tool locations were hardcoded to one machine's home directory** (kohya_ss,
  AnimateDiff, Whisper, SadTalker, Chatterbox, the A1111 model folders, MusicStudio,
  Sycamore), so those features failed on any other machine even from a source checkout.
  They now resolve through `backend/external_paths.py` — `ARYNWOOD_*` env vars, else a
  default under `$HOME` — and a test fails if a `/home/<user>/` path or a
  `__file__`-relative repo-root chain reappears in shipped code. See
  `docs/supported-platforms.md` for the settings.
- **Packaged builds lost generated files on quit.** Music Lab recordings, saved Chatterbox
  voices and every GPU job's output were written under the bundle's temporary extraction
  directory. They now live in the user data directory (unchanged in a source checkout).
- **"Restart API" claimed to restart in a packaged build and did nothing** (it touched a
  `backend/api.py` that doesn't exist there, and the desktop shell never respawns its
  backend). The backend now reports `can_restart`, the endpoint answers 501 when it can't,
  and the Dashboard button, status drawer action and command-palette entry are hidden.
- **Chat never reconnected.** If the backend restarted — or the packaged app's frontend loaded
  before its bundled backend was ready — the composer stayed on "Connecting…" until a page
  reload. The socket now reconnects with backoff, ignores late events from a discarded
  socket (which could flip a healthy connection to "disconnected"), and no longer logs
  "closed before the connection is established" on unmount.
- **A failed chat turn vanished silently.** A backend error (e.g. model not found) was
  discarded, the composer was emptied, and a dropped connection mid-reply left the composer
  locked. Errors now show in a dismissible banner, the message you sent is put back in the
  box, and in-flight state is reset on disconnect.
- **After you denied a destructive tool call, the model replied "I need your confirmation to
  proceed — shall I go ahead?"** because a decline and "no approval channel" shared one
  message. A real decline now tells the model the answer is no, nothing ran, and not to ask
  again.
- Knowledge page showed a red "Collection not yet created" error on every fresh install; it's
  now a neutral note (the collection is created on the first learn).
- Social page told packaged-app users to edit "`.env`" without saying where, and let Connect
  open a raw-JSON error popup. It now shows the real `.env` path and only the variables still
  missing, and Connect reads "Needs setup" until they're set (`GET /api/social/config`
  reports presence only, never values).
- Text inputs, selects and textareas in Tailwind-migrated components ignored their utility
  classes (the global form reset was unlayered CSS, which beats Tailwind's layered
  utilities); the reset now lives in `@layer base`.
- Icon-only buttons on Models, Servers and Social had no accessible name; the launcher banners
  hardcoded `v0.4.0` (they now read `package.json`, with a test that all version sources
  agree); the lint baseline said 108 while actual lint was 46, so CI would have let 62 new
  problems through — it is now 41.
- **Every sidecar failed to start in the packaged app** (Music Lab song generation, stem separation,
  voice conversion, audio FX, Whisper) with no explanation. The AppImage/PyInstaller backend passes its
  own `PYTHONHOME`, `PYTHONPATH`, `LD_LIBRARY_PATH` and `PATH` entries to every child process, and a
  sidecar's own venv Python given the bundle's `PYTHONHOME` dies at startup (`No module named
  'encodings'`); the backend also threw the sidecar's stderr away. The frozen backend now strips
  bundle-rooted entries from its environment before spawning anything, and sidecars log to
  `~/.local/share/arynwood-mcp/logs/`, report an instant crash with its reason (and a red "failed"
  state instead of a silent flip back to "stopped"), and show the tail of the log in the Studio bar
  and the status drawer.
- **Video timeline playback was choppy, with ~1s freezes.** The preview seeked the playing `<video>`
  whenever it drifted 0.2s from the wall-clock playhead; a seek leaves the element reporting the target
  position while the playhead keeps running, so it looked behind again at once and was re-seeked — 25
  seeks in 12s of undisturbed playback (measured), i.e. scrubbing instead of playing. Small drift is now
  absorbed by nudging `playbackRate` (±6%), hard seeks are limited to >0.75s and never issued while one
  is in flight (2 of the 25 remain, at clip boundaries). Playing across a cut between two halves of the
  same source no longer reloads the file (black flash + stall), and a newly loaded clip now aims at where
  the playhead is *now*.
- **Video Studio's "Render Timeline" button was unreachable in a 900px-tall window** (the app's default
  is 1400×900), and Social/Studio/DJ were flush against or past the bottom edge: four pages sized their
  root to `100vh` inside a shell that already spends 52px on the top bar. Shorter windows also let the
  Properties/Audio panels paint over the timeline; the editor now grows with its content and the area
  scrolls instead. An automated pass over 12 pages, every tab, at 1440×900, 1100×700 and 900×600 finds
  no overlapping text or controls.
- **One malformed video-edit request froze the entire backend.** A clip with `speed` of 0, a negative
  number, infinity or NaN sent `_atempo_chain` into a loop that never ends (and grows a list until it
  reached ~19 GB); it ran on the event loop, so chat and everything else hung until the process was
  killed. The timeline UI only offers fixed speed presets, but a corrupted project, script or tool call
  could send it. `POST /api/video/edit/jobs` now rejects out-of-range or non-finite speeds, trims,
  transition durations, volumes and offsets with a 400, and the function itself refuses them and is bounded.
  A full render matrix (speed, trims, fade/slide transitions, photo clips, three canvases, audio tracks,
  captions, looks) was checked with ffprobe and audio/frame analysis: all correct.
- **The packaged app left its backend and sidecars running after you quit.** The desktop shell hard-kills
  the backend launcher, which runs no cleanup, so the Python child kept `:8010` and each sidecar kept its
  port and GPU memory. Both now ask the kernel to signal them when their parent dies
  (`PR_SET_PDEATHSIG`), and a graceful shutdown stops the sidecars it started. The Stop button used to
  say "stopped" for a sidecar this app didn't start (e.g. one launched from a terminal) while it kept
  running; it now says so.
- Music Lab: MusicGen output was hard-clipped (thousands of samples at full scale, flat-topped
  waveforms); the runner now enables audiocraft's soft limiter (`MusicStudio`, `run_musicgen.py`).
- `scripts/smoke_packaged_backend.py` runs a built backend binary under an AppImage-style environment,
  hermetically (isolated port and data dir, fake sidecar), and checks the packaged-only behaviours above.
- `npm run dev` can target a backend on another port (`ARYNWOOD_DEV_API=http://localhost:18010`), so a
  running desktop app on `:8010` no longer blocks development.

### Security

- The Social OAuth popup page put the `error` query parameter and the URL's platform segment
  into HTML/JavaScript unescaped (reflected script injection on the app's origin via a crafted
  callback link). Output is now escaped and the platform is pinned to a known name.

### Documentation

- New `docs/known-limitations.md` (tiered status of every feature, including that Publish
  target passwords are stored unencrypted in the local database) and `docs/customizing-personas.md`.
- CLAUDE.md: how to build and verify an AppImage locally without installing it.
- `docs/installation.md`: everything in the data directory, upgrading an AppImage, and that sidecars
  work in the packaged build. `docs/troubleshooting.md`: sidecars that won't start, a port still in use
  after quitting, the missing Restart button, and "Invalid timeline" exports.

## [0.4.2] — 2026-09-11

### Removed

- **Story-specific co-writer personas** and their LoRA fine-tuning
  pipeline. Both were tuned specifically for one author's own manuscript
  rather than being a generalized creative-writing tool, so they weren't a
  good fit for a general public release.

## [0.4.1] — 2026-09-11

### Fixed

- **Packaged Linux app couldn't reach its own backend.** Every `/api/*` request
  failed CORS preflight in the AppImage/`.deb` build — the desktop window's real
  origin on Linux is `tauri://localhost`, not the `http://tauri.localhost` the
  CORS policy was written for. Chat, tool lists, personas, and every other
  panel now load correctly in the packaged app.
- Two related content-security-policy gaps fixed in the same pass: the
  notification permission check and the Inter font stylesheet were both being
  silently blocked in the packaged build.
- Removed the temporary developer-tools access used to diagnose the above —
  not part of the release build.

## [0.4.0] — 2026-09-10

First Linux desktop alpha.

### Added

- **Linux desktop app** — AppImage and `.deb` packages, backend bundled as a
  managed sidecar (no separate Python/Node install needed). Ollama remains a
  separate install, same as any other model runtime.
- **DJ Toolkit** — launcher and manual for Mixxx, Ardour, Hydrogen, Surge XT,
  Vital, and other Linux audio production tools.
- **AI Music Lab** — instrument generation and "Jam with AI," plus a stem
  library.
- **GPU model manager** — browse installed Stable Diffusion checkpoints and
  LoRAs.
- **MCP tool-calling** generalized beyond Kdenlive to any registered tool
  server, via config rather than code changes.
- **GPU job queue** — replaces a single global lock; `GET /api/system/gpu-queue`
  exposes queue depth so the UI can explain why a generation is waiting.
- Backend and frontend automated test suites (pytest, vitest).
- `LICENSE`, `SECURITY.md`, `CONTRIBUTING.md`, and install/troubleshooting docs.

### Changed

- Backend and Ollama now bind to `127.0.0.1` by default instead of `0.0.0.0`.
  LAN access is an explicit opt-in (`ARYNWOOD_BIND_HOST`, `OLLAMA_HOST`) —
  pair it with `ARYNWOOD_API_KEY` if you turn it on.
- CORS restricted to the app's own origins, closing off a class of
  browser-based access from arbitrary websites that a wide-open policy left
  possible.
- Ollama calls consolidated onto a shared client with batched embeddings.
- Persona selection now actually switches the active model.

### Known limitations (Linux alpha)

- GPU generation tool scripts (Real-ESRGAN, Whisper, SadTalker, LoRA training,
  and similar), the project file browser, and chat's automatic project-context
  feature are not available in the packaged build — they assume a source
  checkout. Everything else (chat, memory, knowledge base, social publishing)
  works the same as running from source. See `docs/installation.md`.
- GPU features need an NVIDIA card; chat works without one via Ollama.
- Ollama and Qdrant are separate installs, not bundled.

## [0.1.0] — initial release

- First version: AI chat/generation, video, music/sound, and design-studio surface.
