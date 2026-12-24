# Rendering decisions

Use the branch supported by the baseline. Keep the same scene, pose and draw cadence during each cost comparison. Restore the baseline before testing the next change.

## Geometry and deformation

- Compare visible triangles, vertex count, material groups and passes at runtime. Test a simplified copy at the closest production camera distance. Pick an error budget from projected silhouette and pose changes. Avoid a universal triangle target.
- Spend triangles on silhouettes, joints, finger bends, eyelids, lips and teeth. Start with hidden interiors, dense flat regions or rigid accessories. Check interiors during rotation, wide vowels and transitions before removal.
- Simplify per compatible primitive. Preserve UV seams, hard edges, tangents, material boundaries and winding. A topology change must remap every vertex stream, including morph deltas and joint influences. Renormalize weights and check joint indices, inverse bind matrices, animation targets and clip durations. Skip affected parts when the tool cannot preserve those contracts.
- Merge only compatible draws that share visibility, transforms, skin, morph behavior, material and sorting needs. Recheck culling and actual calls. Test LOD transitions at realistic camera speeds if distance varies.
- Separate download and decode wins from steady rendering cost. Draco or meshopt compression alone can leave the same visible triangles. For texture-heavy assets, inspect decoded dimensions, mipmaps, reuse, filtering, color space and device-supported GPU formats. Test a lower texture tier on distant surfaces before touching facial details. Verify loader and transcoder support in the shipping WebView.

## Fragment cost and overdraw

1. Inspect final runtime materials, including arrays and shared instances. Test back-face culling on closed, consistently wound opaque surfaces. Check mirrored transforms, hair cards, cloth, open shells, eyelids and mouth interiors from both sides. Split shared material instances only where policies differ. Preserve required double-sided regions.
2. Inspect alpha blending, layered decals, shadow passes, post-processing and transparent canvas compositing. Test each separately. Masking changes soft edges. Cropping has to cover the entire animated footprint including portals, halos, contact shadows and off-center entrances.
3. Enable local clipping only while a visible effect needs it. Check the first and last clipped frames and shader compilation stalls on transition. Warm the variants when needed.
4. Compare a simpler built-in material first. If lighting dominates, trial per-vertex lighting only on dense, smooth, opaque surfaces under predictable lights. Keep per-pixel shading for eyes, glossy accents, fine highlights, mapped or transparent surfaces and unsupported physical features such as clearcoat, sheen or transmission.
5. For custom shaders, verify camera projection, environment, light directions, transformed normals, morphs, skinning, clipping, fog, tone mapping and output color space. Guard by material features and renderer revision. Use distinct program cache keys for variants and fall back to the original materials on unsupported paths. Check program compilation on the target GPU. Never reuse Guiyuan's material names or light constants as defaults.

## Animation, audio and presentation

- Separate simulation, audio sampling and drawing. Read the playback position on every animation tick while audio may be active. Keep animation time based on elapsed time. Gate only expensive draws. Use one playback clock for both audio and visemes.
- Try reduced cadence during plain breathing only. Restore active cadence immediately for buffering, listening, speech, tail cues, blinks through reopening, gestures, crossfades, effects, camera motion, resize or input. Force the first and final changed frames, including mouth closure. A static model can sleep if all changes invalidate the frame and wake it.
- Choose a cadence the actual callback rate can sustain. For a 30 Hz callback, alternate draws give 15 FPS. Fixed frame skipping changes speed across displays. Use fractional time deadlines, tolerate small jitter, reset on state changes and discard missed deadlines after stalls. Avoid catch-up bursts.
- If the lips lag, log the audio position, cue timestamp, chosen weights, draw timestamp and actual presentation on a common time base. Track queue age and inference time. Interpolate or discard stale cues by playback time where supported. A constant offset cannot repair growing backlog.
- If timing is correct but phonemes look wrong, verify viseme identifiers, neutral pose, weight scale, locale mapping, smoothing and competing animation tracks. Check that speech ending releases the mouth and that re-entry does not reuse stale state.

## Visual acceptance

Capture baseline and candidate at identical times with the same lighting, camera, pixel ratio, background and animation inputs. Replay recorded actions or seed the motion selector locally. Overriding global randomness can break renderer identifiers.

Compare alpha and silhouette against contrasting backgrounds, then compare RGB and highlights inside the silhouette. Review stills at delivery size and motion at normal speed. Include profiles, extreme articulation, contact shadows, accessories and every entrance or exit. Report any tolerated shading difference. An unchanged alpha mask does not prove identical shading.
