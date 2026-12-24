---
name: optimize-3d-avatar
description: Diagnose and reduce GPU load, frame drops and lip-sync lag in real-time 3D avatars and other GLB/glTF models rendered with Three.js or WebGL. Use for mesh simplification, material and lighting cost, render pacing or visual regressions, especially in Android WebView on RK3588. Skip offline art direction and unrelated SDK releases.
---

# Optimize a real-time 3D model

Keep the subject at its original on-screen size. Preserve framing, edge quality, expression, motion timing and interaction unless the user explicitly changes the brief. Treat resolution and antialiasing changes as diagnostic controls until their visual tradeoff is accepted.

## 1. Establish the baseline

- Identify the requested outcome and whether the user wants diagnosis, implementation or delivery. For diagnosis, keep the project unchanged. Use existing project and device evidence before asking for missing information.
- Trace the running page to the actual driver, model and build. Check the loaded URL, version or hash and cache state. Record the source revision separately. Check nested repositories and preserve user edits.
- Record camera, CSS bounds, drawing buffer, actual sample count, display refresh, renderer, hardware and workload. Separate startup time, resident memory, sustained GPU load, frame pacing and speech latency.
- For GLB, run the read-only [inventory script](scripts/inspect_glb.py) from the skill directory with an absolute model path. It needs only Python 3.

```sh
python3 scripts/inspect_glb.py "/path/to/model.glb" --top 10
```

The report counts each mesh definition once. Shared accessors can repeat across primitives. Check for hidden outfit variants, instanced nodes and runtime material overrides before ranking costs. Count visible draws and extra passes separately. The inventory does not validate buffer contents, bounds or rig correctness. Investigate loader warnings before changing geometry. Match the largest primitives to the parts that matter visually. A small mouth mesh may carry most of the expression.

## 2. Isolate the cost

Read [Measurement and the Guiyuan case](references/measurement.md) for target-device tests, clock alignment and interpretation. Start with the smallest reversible test that can distinguish competing explanations.

| Observation | First test |
| --- | --- |
| Slow first appearance only | Split transfer, decode, texture upload and shader compilation. |
| High GPU during steady poses | Compare normal draws with a warmed, frozen pose and then with draws paused while keeping the page visible. |
| Large improvement with fewer shaded pixels or a simple material | Inspect overdraw, transparency, clipping, post-processing, texture fetches and fragment lighting. |
| Little sensitivity to pixel count | Compare a lighter mesh at identical framing. Inspect draw submission, skinning, morphs and CPU work. |
| Smooth sound with delayed or incorrect lips | Trace audio position, cue selection, render and presentation. Check viseme mapping before changing timing. |
| Idle is expensive but interaction needs full speed | Test state-aware render pacing with immediate wake-up. |

When device evidence is unavailable, give an asset audit and a ranked test plan. Label savings as unmeasured. Never convert triangle counts or desktop timings into a promised device GPU percentage.

## 3. Change one thing and verify

Use [Rendering decisions](references/rendering.md) for the relevant intervention. Prefer reversible changes and retain a working fallback. Keep the original asset available. For static objects, skip speech and rig checks that do not apply.

1. Compare matched poses at the same timestamps. Check silhouette and alpha separately from RGB, then inspect the moving result at delivery size.
2. Exercise cold load, steady idle, transitions, camera extremes and the most demanding interaction. For avatars include blinking, each mouth shape, speech start and stop, and overlapping gestures.
3. Repeat the same workloads on the target build. Reject changes that introduce holes, shimmer, clipping, stalled animation or speech drift. Report inconclusive differences as such.
4. Summarize each workload with baseline, candidate, sample count, spread, frame pacing and quality verdict. State remaining risks, untested paths and how to revert the selected change.

## 4. Respect delivery scope

Only commit, push, deploy or publish when requested. Inspect the actual build scripts and test the distributable entry point. A model-only change belongs in the model repository. In the Guiyuan setup, H5 deploys the role driver and its matching assets from Git. Keep the shared `avatar-sdk` package, version and lockfile untouched for role-only work. Publish an SDK package only when explicitly in scope. Never turn a private role into a public package as a deployment shortcut.
