# Known Limitations (Alpha)

This feature review began with the early Linux alpha; Windows x64 packages shipped in 0.4.5. This page says plainly what is solid, what needs a caveat, and
what doesn't work yet, so you can decide what to rely on. It is kept in step with what has
actually been tested — if something here reads more cautiously than the app feels, that is
deliberate.

**Feature review:** 2026-09-19, against v0.4.3.
**Packaging update:** 2026-09-26, for v0.4.4: launcher permissions are checked in the
finished AppImage, and release builds use a glibc 2.35 baseline. This packaging
update does not imply that every feature below was retested.

## How to read the tiers

- **Tier 1 — reliable.** Exercised end to end; safe to depend on.
- **Tier 2 — works, with a caveat.** Read the caveat before relying on it.
- **Tier 3 — early or source-checkout only.** Expect gaps; some pieces aren't in the packaged app yet.

## Tier 1 — reliable

| Feature | Notes |
|---|---|
| Chat across personas | Streaming replies, conversation history, per-conversation summarization. If a reply fails (model missing, backend error, dropped connection) you now get a message saying why and your text is put back in the box. The chat reconnects by itself if the backend restarts. |
| Knowledge base and memory | Needs Qdrant and Ollama's embedding model (`nomic-embed-text`). The vector collection is created on your first learn, so it reads "created on your first learn" before then — that is normal. |
| Tool-calling permission tiers | Every tool call is classified read-only / reversible / destructive / publish. Destructive and publishing calls always pause for your approval; deny means it is not run. |

## Tier 2 — works, needs a caveat

| Feature | Caveat |
|---|---|
| **Kdenlive control from chat** | Needs the `mcp-kdenlive` service **and Kdenlive itself open**. The approve/deny flow has been exercised live against a real model and the real MCP service — but with the editor closed, so real timeline edits driven from an approved call are still untested. Local models can hesitate, loop, or guess a wrong tool name on a large tool list: check consequential results. |
| GPU generation (Stable Diffusion, TTS, etc.) | Each tool is a separate service you install. One 12 GB GPU is shared, so jobs queue and large models can fail to load if another is resident. See `supported-platforms.md`. |
| Social publishing | You supply your own OAuth app credentials per platform; Connect stays disabled ("Needs setup") until they are set, and the page lists exactly which variables and which file. Only tested against local pages and mocks — not live posting to every platform. |
| **Video Studio** (assemble → render) | Playback, splitting, speed changes, fade/slide transitions, photo clips, the three canvas sizes, extra audio tracks, burned-in captions and looks were checked by rendering real clips and inspecting the output (durations, tone order, resolution, frame content): all correct. Not exercised with very long or 4K media. The preview is decoded by the browser, so an unusual codec may not preview even though it renders. |
| **Music Lab** (song generation) | Both engines produced real audio end to end through the packaged backend (ACE-Step and MusicGen, ~8 GB of VRAM each, one at a time). Needs MusicStudio installed. MusicGen output used to clip; it is now soft-limited. Quality is what those models give — short clips only (ACE-Step ≤ 90 s, MusicGen ≤ 30 s). The provider list loads by itself when you start the Song Generation sidecar, and a request or job that fails now says why (a failed job stays on screen until you dismiss it). |
| **Audio, video and microphone in the desktop app** | Playback, downloads and recording all run through WebKitGTK and GStreamer. The AppImage bundles the GStreamer plugins it needs (checked in a real WebKitGTK: WAV, MP3 and H.264 MP4 play, `MediaRecorder` records); the `.deb` uses your system's, so it needs `gstreamer1.0-plugins-good`, `-bad`, `-ugly`, `-libav` and `-pulseaudio` (see `installation.md`). A download lands in `~/Downloads` under the name on the button, with a desktop notification. Capturing from a physical microphone in the packaged window has not been covered by an automated check. |
| Web search | Uses public search; results are treated as untrusted text and can be wrong. Asks first when a search the model wrote contains your private text, which now and then stops an ordinary search. |

## Tier 3 — early, or not in the packaged app yet

| Feature | Status |
|---|---|
| GPU tool scripts, LoRA training, Whisper/captions, SadTalker, Chatterbox | The helper scripts are **not bundled** into the packaged app, and each needs its own external install. They work from a source checkout; where the tools live is now configurable (see `supported-platforms.md`) instead of assuming one machine's home directory. |
| Stem separation, RVC voice conversion, audio FX, Whisper captions | Same MusicStudio sidecars as Music Lab and they start the same way, but only song generation has been exercised end to end. Recordings and generated audio are stored under your user data directory, so they survive quitting the app. |
| PDF learning | Needs a separate Sycamore checkout; without it PDF learning fails clearly (other file types are unaffected). |
| Filesystem browser and "project tree" chat context | Meaningless in the packaged app (there is no project) and refuses with a clear message there. |
| Sidecar cleanup | Sidecars and the backend now end when the app quits. A sidecar you start yourself from a terminal is yours to stop. |
| **Restart API** button | Only works when running from source. The packaged app can't restart its own backend — quit and relaunch. The button is hidden there. |
| DJ Toolkit | A launcher and manual for desktop DJ/production apps (Mixxx, Ardour, Hydrogen, Surge XT…). Linux-only, assumes Flatpak or the app being on your `PATH`, and has no AI or link to the rest of Music Lab. It is a small button on the Music page, not a sidebar destination. |
| Cutroom (AI-driven video editing) | A separate project. Its editor build and identity are still Kdenlive's; see its own notes. |

## Security defaults

- The backend and Ollama listen on `127.0.0.1` only. Exposing them to your network is opt-in
  (`ARYNWOOD_BIND_HOST`) and there is no login screen yet — set `ARYNWOOD_API_KEY` if you do.
- API credentials for social platforms live in your `.env`; the app only ever reports whether
  they are set, never their values.
- **Publish (SFTP) target passwords are stored unencrypted** in the local database
  (`arynwood.db`); the UI masks them but the file does not. Prefer an SSH key for a target, and
  treat the database file, and any backup of it, as sensitive.
- **Publish connects only to SSH servers with modern algorithms**: AES-CTR or AES-GCM, and SHA-2
  MACs, which OpenSSH has offered since 5.9 (2011). An older server fails with
  "Incompatible ssh server (no acceptable ciphers)" (or "macs"), and there is no setting to allow its
  CBC, 3DES, SHA-1 or MD5 algorithms. Trusted RSA host keys must be at least 2048 bits and ECDSA
  host keys at least 256 bits; other host-key types require an explicit review before they are accepted.

## Reporting a problem

Include your OS, the app version (it is in the release filename), your GPU and Ollama model, the exact steps, and a screenshot with any secrets removed. See
`troubleshooting.md` for the common fixes first.
