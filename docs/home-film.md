# Homepage contract and film handoff

## First screen

Use revision `c9a6dea` as the design source. The same assets survived through PR 64. Keep the original header, question, two actions, Inter type, warm paper (#f7f6f2), black three-circle SVG, transparent etched layers, responsive proportions and interaction. Do not redraw the mark, substitute CSS circles, or turn the artwork into a video. Protect the original on future branches. Change the composition only at the owner's explicit request.

The public build reads the actual offline template. Home goes to the static root. Workspace and Start an analysis lead to the existing login with local account creation. The supporting paragraph describes tracing charges because the single-total budget tool belongs to the offline workspace. See an example scrolls to the film. The footer holds the sample review and supporting pages. The offline app remains independent.

At desktop sizes the header reserves 94px and the hero fills the remainder of the small viewport. The grid starts at 45/55, moves to 49/51 at 970px and stacks at 780px with a 72px header. At 480px Home leaves the navigation. Keep the original touch behaviour. The mark follows a fine pointer across the case and surrounding paper. Transparent layers and the distance-sampled trail in `web/home` create depth. Preserve Escape, native pointer recovery, keyboard activation, arrow movement, scrolling, touch, zoom, reduced motion and forced colours.

## Check the reference

From the repo root with the enterprise verification environment, run `python -m public.serve` on loopback, then in a second terminal run

```sh
shasum -a 256 -c public/hero.sha256
node public/check.cjs
mkdir -p reports/hero
FILM_SHOTS=reports/hero node public/film-check.cjs
```

CI checks the historical file hashes and renders the unchanged reference and the public version side by side in the same browser environment. It compares rendered pixels above the fold in fresh browser contexts at eight widths after hiding only the differing paragraph text, preserving its layout. Require exact element positions, dimensions, typography, transforms and CSS colours. Chromium on Linux produced a one-channel difference of 6/255 in one pixel. Allow at most 10 changed samples per million RGBA channels, each at most 12/255, and log every nonidentical raster comparison. This allowance does not apply to the source hashes or computed layout. The test also exercises the public cursor, keyboard, loading, autoplay, pause, replay, loop, rotation, alternate codec, blocked playback, transcript recovery, motion preferences and byte ranges. The original `tests/vitrine.cjs` and `tests/trail.cjs` continue to run in offline verification. For local Firefox or WebKit checks pass the browser name as the first argument to film-check.cjs with matching Playwright binaries installed.

## Rebuild the film

Capture from committed HEAD with local PostgreSQL, enterprise dependencies and Playwright Chromium available. Keep all intermediate files outside the public tree. These authoring tools are optional and never required to view the site. Reference render used Python 3.13 with Pillow 13.0.0, fonttools 4.69.1, Brotli 1.2.1 and imageio-ffmpeg 0.8.2 on macOS.

```sh
set -eu
work=$(mktemp -d)
bash scripts/film_capture.sh "$work/frames"
python -m pip install --target "$work/lib" Pillow==13.0.0 fonttools==4.69.1 Brotli==1.2.1 imageio-ffmpeg==0.8.2
for size in desktop mobile; do
  PYTHONPATH="$work/lib" python scripts/film.py "$work/frames" "$size"
done
echo "$work"
```

Review every PNG proof and play both exports through a complete loop before copying only desktop and mobile MP4, WebM and WebP files to `public/`. The capture script creates a fresh cluster and uses Aster Studio exclusively. It downloads the real brief. The renderer uses 2× screenshots, recorded element bounds, edited pointer paths, camera moves, on-screen captions and a typeset excerpt from the actual brief. This is an edited walkthrough. It does not measure task duration. Framing depends on the application layout. Check crop coordinates, labels, controls and the anonymised brief after UI changes. Keep captions, the transcript, duration and build-time financial checks in sync. Never use captures from an active business.

The page selects one composition, with an alternate portrait edit at up to 640px. H.264 is preferred where offered, VP9 otherwise. Only the poster loads above the fold. Playback requires the complete picture and caption rail in view (99.5% threshold for fractional layout) and pauses on exit. The range control supports touch and keyboard seeking. Manual pause persists through scrolling, media preference changes and rotation. Reduced motion requires deliberate playback. Serve the allowlisted build with correct media types and byte ranges. Keep the 320,000-byte cold-load check, review file sizes and avoid fetching both encodings. No external assets, identity calls or private data are needed for playback.

## Editorial checks

Keep both edits on the same 58-second clock. At 23s the dates and totals must match the two previews. At 27–37s keep every provider, heading and change visible as the offset equation builds. At 37–45s the two actual row 3 excerpts must remain legible together. Check the January 27 and February 3 dates, amounts, number and provider against the sample exports. The build checks these separately from the net movement. The final excerpt preserves source references while the caption maps the anonymised provider number. The figures establish where to investigate. The cause remains unknown.

For each edit inspect the last preceding frame, the cut and at least the next half second. Avoid dissolving two sets of amounts into each other. Check the complete loop at normal speed, partially scroll into the section to check caption visibility, then pause and seek with keyboard and touch. Test rotation while paused on the two Tuesday rows. Verify the sample review opens and the transcript remains available without playable media.

Keep the historical hashes and geometry checks intact. Use a fresh disposable capture if the workspace or samples change. For the current edit the capture inputs and private interface are unchanged from PR 65. Reuse verified lossless frames to avoid recording and importing twice. Authoring PNGs and intermediate ledgers belong outside the allowlist. Record new proof sheets, media sizes and viewing conditions for each revision.

Before any public launch, separately approve production destinations and hosting, verify real device playback and accessibility with people, review distribution and recheck every number against the current demo. Local links still point to loopback. This change authorizes no deployment.
