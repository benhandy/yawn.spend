# Homepage contract and film handoff

[Standalone public demonstration and shared account rehearsal](site/demo-release.md) · Fictional data only.

## First screen

Use revision `c9a6dea` as the design source. The same assets survived through PR 64. Keep the original header, question, two actions, Inter type, warm paper (#f7f6f2), black three-circle SVG, transparent etched layers, responsive proportions and interaction. Do not redraw the mark, substitute CSS circles, or turn the artwork into a video. Protect the original on future branches. Change the composition only at the owner's explicit request.

The public build reads the actual offline template. Home goes to the static root. In the paired preview, Workspace and Start an analysis lead to local sign-in. In the standalone demo, Workspace leads to the access explanation. “Explore a sample bill” goes to /review. Only this edition uses the owner-approved sample label and supporting sentence. The paired analyzer preview keeps the file review wording. See an example scrolls to the film. The footer holds the sample review and supporting pages. The offline app remains independent.

At desktop sizes the header reserves 94px and the hero fills the remainder of the small viewport. The grid starts at 45/55, moves to 49/51 at 970px and stacks at 780px with a 72px header. At 480px Home leaves the navigation. Keep the original touch behaviour. The mark follows a fine pointer across the case and surrounding paper. Transparent layers and the distance-sampled trail in `web/home` create depth. Preserve Escape, native pointer recovery, keyboard activation, arrow movement, scrolling, touch, zoom, reduced motion and forced colours.

## Check the reference

From `yawn/` with the enterprise verification environment, run `python -m public.serve` on loopback, then in a second terminal run

```sh
shasum -a 256 -c public/hero.sha256
node public/check.cjs
mkdir -p reports/hero
FILM_SHOTS=reports/hero node public/film-check.cjs
```

CI checks the historical file hashes and renders the unchanged reference and the public version side by side in the same browser environment. It compares rendered pixels above the fold in fresh browser contexts at eight widths after hiding only the differing paragraph text, preserving its layout. Require exact element positions, dimensions, typography, transforms and CSS colours. Chromium on Linux produced a one-channel difference of 6/255 in one pixel. Allow at most 10 changed samples per million RGBA channels, each at most 12/255, and log every nonidentical raster comparison. This allowance does not apply to the source hashes or computed layout. The test also exercises the public cursor, keyboard, loading, autoplay, pause, replay, loop, rotation, alternate codec, blocked playback, transcript recovery, motion preferences and byte ranges. The original `tests/browser/vitrine.cjs` and `tests/browser/trail.cjs` continue to run in offline verification. For local Firefox or WebKit checks pass the browser name as the first argument to film-check.cjs with matching Playwright binaries installed.

## Rebuild the film

Capture from committed HEAD with local PostgreSQL, enterprise dependencies and Playwright Chromium available. Keep all intermediate files outside the public tree. These authoring tools are optional and never required to view the site. Reference render used Python 3.13 with Pillow 13.0.0, fonttools 4.69.1, Brotli 1.2.1 and imageio-ffmpeg 0.8.2 on macOS.

```sh
set -eu
work=$(mktemp -d)
bash scripts/film_capture.sh "$work/frames"
python -m pip install --target "$work/lib" Pillow==13.0.0 fonttools==4.69.1 Brotli==1.2.1 imageio-ffmpeg==0.8.2
for size in desktop mobile; do
  PYTHONPATH="$work/lib" python -m scripts.film "$work/frames" "$size"
done
echo "$work"
```

Review every PNG proof and play both exports through a complete loop. Copy only desktop and mobile MP4, WebM and static WebP files to `public/`. Copy `readme-{desktop,mobile}.webp` to `../docs/assets/readme/` without the `readme-` prefix. These looping previews use the same edit. Keep the static posters for reduced motion. The capture script creates a fresh cluster and uses Aster Studio exclusively. It downloads the real brief. The renderer uses 2× screenshots, recorded element bounds, edited pointer paths and on-screen captions. The opening frame uses the March preview after the February import. The film crops the matched preview and Save control from the same import. The owner selects the account and billing scope confirmation before saving. The export view keeps the cited row and provider key visible. The brief excerpt at 28 seconds quotes the public sample, with line breaks for mobile. The renderer checks the wording against the generated sample and the underlying rows against the downloaded private brief. This is an edited walkthrough. It does not measure task duration. Framing depends on the application layout. Check crop coordinates, labels, controls and the anonymised brief after UI changes. Keep captions, the transcript, duration and build-time financial checks in sync. Never use captures from an active business.

The page selects one composition, with an alternate portrait edit at up to 640px. H.264 is preferred where offered, VP9 otherwise. Only the poster loads above the fold. Playback requires the complete picture and caption rail in view (99.5% threshold for fractional layout) and pauses on exit. During playback the pause button remains below the picture. Pointer movement, keyboard focus or pause reveals the replay control, range and elapsed time. Pointer-only controls recede after 1.8 seconds of inactivity. The range control supports touch and keyboard seeking. Tapping the picture toggles playback. No control overlays the caption rail. The transcript and its six chapter jumps are available above the film. With scripting disabled the transcript, MP4 link and interactive example’s static source rows remain available. Manual pause persists through scrolling, media preference changes and rotation. Reduced motion requires deliberate playback. Serve the allowlisted build with correct media types and byte ranges. Keep the 320,000-byte cold-load check, review file sizes and avoid fetching both encodings. No external assets, identity calls or private data are needed for playback.

### Seeking on the standalone site

The paired site streams the original files and requires HTTP byte ranges. On the standalone Pages demo, a range request can return the entire movie with HTTP 200. Some browsers then cannot seek. The demo build wraps each original cut and encoding in a same-origin module. The player loads just the selected module on demand, decodes the complete clip and seeks in a local media Blob. This delays playback until that clip arrives. Rotation releases the old object URL, and replay reuses the current one. The raw movies remain available for direct links and the script-free fallback.

Only the standalone homepage allows Blob media. Other demo documents add a stricter media policy, and `connect-src 'none'` remains in force throughout. Run `python -m public.rehearse` to check raw ranges and then exercise the player against full-body responses. The standalone archive contains 43 files. Rollback also accepts the original 39-file inventory with its original headers, subject to the separately recorded release hash and origin checks.

## Enterprise edition · maintenance handoff

Start with [the three enterprise exports](../yawn/examples/enterprise-v1/). From `yawn/`, run `python -m scripts.aster_enterprise` to reproduce the files. Check against the independently prepared controls using `python -m unittest enterprise.test_aster`. The source rows span 28 days per file and contain 84 separate charges plus a total on row 86. Regenerate only synthetic inputs. Preserve the originals in `examples/pilot`. Earlier cuts and their sources are in commits `059e0a7` and `1d1e0a4`.

Use the [workspace guide](workspace/business.md), [design notes](workspace/workspace-design.md) and [capacity method](budget/agent-capacity.md). The static build imports the pure capacity calculation and checks the fictional contract and log, so it needs neither Django nor private storage. `python -m public.build` produces an allowlisted directory. Only the sample page exposes the fixed task log and the 21 projections from current pace to double volume. The static range control looks up precomputed results. The private planner also supports reductions and saving a plan. The text download is a billing brief. Provider 1 is South. Do not add forecast dollars to observed spend.

### Editorial checks

- At 0–8s check the March XLSX preview against its printed total. The account confirmation must precede Save. February’s CSV is already saved.
- At 8–17s the two 28-day periods differ by USD 64,000. The provider link opens the table. Only South increased.
- At 17–28s the third citation leads to row 50 in the two exports. The largest change for South falls on 17 March. Leave the cause open.
- At 28–35s check the public sample excerpt against the March brief, including its request for usage and rates. A01 is the public example code for South. Private briefs use comparison-specific numbering. The link to workload planning opens a separate allowance.
- At 35–51s the agent plan tests 900 tasks per day. Check the first overage date of 29 April and conditional USD 2,400 estimate against the fixed log. Keep formula explanations out of the picture and preserve the condition in the caption.
- At 51–58s the actual Fits control returns to 750 tasks per day, the highest tested 5% step within the allowance. No workload is scheduled. End on the decision, then return to the March preview.

Verify both cuts at normal speed, inspect the last frame before and the first half second after each cut, check the seek control with keyboard and touch, rotate while paused, test reduced motion and check transcript recovery. Preserve the full hero regression and historical hashes. The heading links directly to the separate April plan. At rest, the pause control shows the fixed film length. The running time appears with the seek control. The accessible film name and transcript carry the duration and timings. Both cuts identify Aster Studio as fictional throughout. The same disclosure appears in the accessible video name and transcript.

With the public preview running, `bash scripts/film_capture.sh "$work/journey" journey` runs a separate ten-size browser rehearsal using an isolated temporary database and a random private port. Set `DEMO_RECORD=1` instead for a continuous Chromium recording at 1440. Repeat with `DEMO_RECORD=1 DEMO_DEVICE=mobile` for a fresh instance at 390. The harness redirects the loopback login link to this disposable instance. It never signs in to a running workspace. Use `DEMO_BROWSER=firefox` or `webkit` with matching Playwright builds for additional checks.

Only the [approved fictional profile](site/static-decision.md) is public. Keep the paired site local. Before expanding access, validate the experience with actual participants and assistive technology, confirm deployment destinations, review capacity evidence and rate assumptions with finance, rehearse operations on the intended host and obtain separate approval. Prioritize comprehension and repeat-period use over new features or live integrations.
