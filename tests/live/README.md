# Live Construct 3 playtest

This is an opt-in macOS acceptance test against the official Construct 3 editor and its real local preview. It needs Node.js 22+, Google Chrome, the sibling `biome-dsl` checkout (or `BIOME_DSL_ROOT`), and the adapter environment and upstream checkout from the repository README. By default the runner uses `server/.venv/bin`. Override that path with `BIOME_CONSTRUCT3_BIN` if needed.

## Install the official PWA once

Open Construct in a separate Chrome profile so the test cannot use your everyday tabs or credentials.

```sh
profile="$HOME/Library/Application Support/Biome Construct 3"
open -n -a "Google Chrome" --args --user-data-dir="$profile" \
  --no-first-run --no-default-browser-check https://editor.construct.net/
```

Wait for the start page, dismiss the optional tour, and click **Install** in Chrome's address bar. No Construct account is required. Once installed, launch the PWA or open a project archive from the command line.

```sh
app="$HOME/Applications/Chrome Apps.localized/Construct 3.app"
open -a "$app"
open -a "$app" /absolute/path/to/project.c3p
```

Chrome may ask for permission before it first opens a `.c3p` through the app shortcut. The automated test instead opens its own temporary archives by dropping them into the editor.

## Run the test

Close the dedicated Construct app and its dedicated Chrome windows. From the repository root run

```sh
node tests/live/preview.mjs
```

The test reads the expected behavior with the Biome DSL compiler, then opens and previews a fresh baseline. The baseline must reject the new X coordinate. The test discovers the two Sprites through the adapter CLI, edits one in a disposable copy, opens the edited archive in Construct, and requires a newly launched preview to show the edited X with the reference X unchanged. It presses Space twice in each preview and verifies the token is collected once and the score stays at one.

A fresh coordinate is sampled for each run. To replay a run, set `BIOME_CONSTRUCT3_REPLAY_X` to the coordinate printed by the test. The test closes only the Chrome process it started and removes its temporary project files.
