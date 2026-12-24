# Target-device measurement

## Collect comparable evidence

1. Identify the selected device, build, page and active layer. Use an explicit ADB serial when multiple devices are connected. Read counters only where available. Example discovery commands follow.

```sh
adb devices -l
adb -s "$SERIAL" shell 'for d in /sys/class/devfreq/*gpu*; do echo "$d"; cat "$d/load" "$d/cur_freq"; done'
adb -s "$SERIAL" shell dumpsys SurfaceFlinger --list
```

2. Confirm units before sampling. A load reading such as `82@1000000000Hz` carries utilization and frequency. Collect utilization, frequency and identified thermal sensors together. Record timestamps and compare similar thermal and frequency states. Missing counters are unknown. Whole-device GPU load includes the page, compositor and other surfaces.
3. At a stable pose, record the CSS bounds, `gl.drawingBufferWidth`, `gl.drawingBufferHeight` and `gl.getParameter(gl.SAMPLES)` on the relevant framebuffer. Check offscreen targets separately. Log Three.js `renderer.info.render.calls` and `triangles` over all passes, accounting for counter resets. Count complete scene frames separately.
4. Measure animation callbacks, submitted frames and presented frames independently. Use the correct SurfaceFlinger layer or a supported frame trace. Align timestamps, discard invalid and duplicate presentation entries and avoid double counting overlapping buffers. Report frame interval p50/p95 and missed deadlines against each target cadence. At 30 FPS the budget is 33.3 ms. A callback does not guarantee presentation.
5. Warm shaders and assets. Alternate baseline and candidate on the same action sequence. Start with five equal windows per variant per state, then extend runs for thermal drift, noisy results or infrequent gestures. Keep cold starts separate. Exclude capture and readback overhead from timed runs.
6. Measure plain idle, natural idle with gestures, silent mouth cues, real playback with inference, and heavy transitions separately where applicable. For each, report window duration, number of windows, mean and range of window means, frequency, frame pacing and any quality loss. Express utilization differences in percentage points. If a ceiling matters, count exceedances and agree on whether it applies to peaks, windows or a sustained average.
7. Use an isolated preview for temporary changes. For authorized live tests, keep a restore path, time limit and cleanup on failure or interruption. Stop on user interaction. Avoid unexpected playback, recording or persisted device changes.

## Guiyuan on RK3588

This example describes one Android WebView workload. Reproduce the target model's baseline before choosing a budget.

- The actor occupied the same frame throughout the accepted render trials. A logical 1080 × 1226 canvas produced a 1620 × 1839 buffer at pixel ratio 1.5 with four measured samples. Ratio 1.0 reduced edge quality. Ratio 1.5 processes 2.25 times the pixels of 1.0 at equal CSS size. GPU utilization does not scale linearly with that ratio.
- Earlier geometry work reduced 428,884 triangles to 112,812. The optimized GLB had 19 mesh definitions, 25 primitives, 12 materials, no textures, 22 joints and 92 animations. The scene reported 112,814 triangles and 26 draws including the contact shadow.
- The driver switched suitable surfaces to front faces, retained double-sided mouth parts identified by a viseme channel, and restricted clipping to effects that needed it. An early comparison measured about 86.35% versus 79.23% GPU. A separate paused-draw test still showed about 45% device load. That reading cannot identify which application used the remainder.
- A narrower canvas saved about 0.15 percentage points in one trial and clipped entrances. Removing antialiasing also damaged edges. Both were discarded.
- Selective vertex lighting used a fixed orthographic setup and simple lights on broad surfaces. Eyes, mouth, blush and fine ornaments retained their original shading. A local 34-pose comparison included 22 mouth shapes. Highlights changed slightly. Keep visual tests independent of performance measurements.
- The driver targeted 15 FPS during plain breathing and 30 FPS during activity. It continued sampling speech on every callback.

The final driver run used 12 GPU samples per roughly 3.2-second window at 1 GHz. Natural idle included automatic motion. The draw rate below is the mean across windows.

| Workload | Windows | Mean GPU | Range of window means | Mean draw FPS |
| --- | ---: | ---: | ---: | ---: |
| Natural idle | 12 | 63.52% | 57.42–72.50% | 20.52 |
| Silent mouth cues | 5 | 73.38% | 70.00–76.00% | 30.00 |

Four idle windows exceeded 65%. These measurements do not establish a sustained 65% ceiling or the cost of TTS, audio playback or live inference. The earlier comparison and final run used different workloads. Do not add their savings.

For this project's role build, check for `npm run build:deploy` and inspect `build/deploy/<id>/`. Verify that H5 loads the intended `index.mjs` with `apiVersion` and `createAvatar`, the matching GLB, required license and preview assets. Test the deployed entry point separately from the standalone preview. Check cache invalidation for both the driver and the model.
