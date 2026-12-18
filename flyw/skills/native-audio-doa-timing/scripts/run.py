#!/usr/bin/env python3
"""Verified MCP snapshot -> current repository DSP -> DOA timing artifacts."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import wave


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def copy_verified(source, destination, expected):
    if sha(source) != expected:
        raise ValueError(f'Snapshot SHA-256 mismatch: {source}')
    if destination.exists():
        if sha(destination) != expected:
            raise ValueError(f'Conflicting existing file; choose another output directory: {destination}')
    else:
        with source.open('rb') as inp, destination.open('xb') as out:
            shutil.copyfileobj(inp, out)
    if sha(destination) != expected:
        raise ValueError(f'Copied SHA-256 mismatch: {destination}')


def command(args, log):
    with log.open('wb') as f:
        result = subprocess.run([str(x) for x in args], stdout=f, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f'Command failed; see {log}\n{log.read_text(errors="replace")[-2500:]}')


def generate_config(tuning, mic, target):
    # Require explicit current settings rather than silently baking old defaults into a replay.
    def value(key, integer=False):
        v = tuning[key]
        if not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ValueError(f'Invalid tuning value: {key}')
        if integer and int(v) != v:
            raise ValueError(f'Expected integer tuning value: {key}')
        return str(int(v)) if integer else format(float(v), '.9g')

    if mic.get('sample_rate') != 16000 or mic.get('frame_size') != 256:
        raise ValueError('Adapter requires 16000 Hz / 256 samples; adapt probe before replaying.')
    if len(mic['mic_positions']) != 4 or len(mic['recording_channels']) != 4:
        raise ValueError('Adapter requires four microphone positions/channels.')
    if not 2 <= float(tuning['lookahead_frames']) <= 625:
        raise ValueError('Adapter observes the lookahead queue; it requires 2..625 frames.')
    positions = []
    for pos in mic['mic_positions']:
        coordinates = [float(pos.get(k, 0)) for k in ('x', 'y', 'z')]
        if not all(math.isfinite(c) for c in coordinates):
            raise ValueError('Nonfinite microphone geometry')
        positions.append('{' + ','.join(format(c, '.12g') for c in coordinates) + ',1,0}')
    groups = [
        ('setTuningParameters', [('activation_frames', 1), ('hangover_frames', 1),
         ('speech_rms_margin', 0), ('sustain_rms_margin', 0), ('coherence_threshold', 0),
         ('min_candidate_confidence', 0), ('max_angle_diff_deg', 0),
         ('new_speaker_snr_db', 0), ('new_speaker_confidence', 0)]),
        ('setLookaheadParameters', [('lookahead_frames', 1), ('min_harmonicity', 0)]),
        ('setSpeechEvidenceParameters', [('speech_evidence_hold_frames', 1), ('impact_rise_ratio', 0),
         ('impact_crest_factor', 0), ('impact_decay_ratio', 0)]),
        ('setSessionBandParameters', [('session_min_support_bands', 1), ('session_band_hold_frames', 1),
         ('session_band_min_confidence', 0), ('session_single_band_confirm_frames', 1)]),
        ('setSessionTolerance', [('session_angle_tolerance_deg', 0)]),
    ]
    calls = ['e.' + name + '(' + ','.join(value(k, integer) for k, integer in keys) + ');'
             for name, keys in groups]
    return '\n'.join([
        'inline bool configureEngine(DoaEngine& e) {',
        'std::vector<MicPosition> positions{' + ','.join(positions) + '};',
        'if (!e.init(16000,256,positions,{0,1,2,3},4,0,0,"",0,5)) return false;',
        *calls, f'return e.createSession("probe",{target:.12g});', '}',
    ])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', type=Path, required=True)
    p.add_argument('--manifest', type=Path, required=True)
    p.add_argument('--wav-key', help='Exact inspected WAV object key; defaults to manifest sourceKey')
    p.add_argument('--target-angle', type=float, required=True)
    p.add_argument('--target-source', required=True, help='Observed source or explicit fixed-angle assumption')
    p.add_argument('--output-dir', type=Path, required=True)
    p.add_argument('--work-dir', type=Path, required=True)
    p.add_argument('--tuning', type=Path)
    p.add_argument('--mic-config', type=Path)
    p.add_argument('--window', nargs=2, type=float, metavar=('START', 'END'))
    p.add_argument('--font', type=Path)
    args = p.parse_args()
    if not math.isfinite(args.target_angle) or not 0 <= args.target_angle <= 180:
        p.error('target-angle must be finite and within 0..180')
    if args.window and (not all(map(math.isfinite, args.window)) or not 0 <= args.window[0] < args.window[1]):
        p.error('window must satisfy 0 <= START < END')
    repo, out, work = args.repo.resolve(), args.output_dir.resolve(), args.work_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault('MPLCONFIGDIR', str(work / 'matplotlib-cache'))
    manifest = json.loads(args.manifest.read_text())
    meta = manifest.get('metadata') or {}
    key = args.wav_key or manifest.get('sourceKey', '')
    prefix = manifest['sessionPrefix']
    if not key.startswith(prefix) or not key.endswith('.wav'):
        raise ValueError('Select an inspected WAV key in this session.')
    raw_key = prefix + meta.get('rawFile', 'raw_5ch.flac')
    if meta.get('channelNames') != ['mic0', 'mic1', 'mic2', 'mic3', 'reference']:
        raise ValueError('Confirm/adapt channel mapping: expected mic0..mic3,reference.')
    if meta.get('droppedSamplesPerChannel', 0):
        raise ValueError('Recording has dropped samples; timeline requires gap-aware adaptation.')
    selected = {}
    for label, object_key in [('raw', raw_key), ('wav', key)]:
        matches = [f for f in manifest['files'] if f['key'] == object_key]
        if len(matches) != 1 or matches[0].get('status') != 'downloaded':
            raise ValueError(f'Missing downloaded object: {object_key}')
        entry = matches[0]
        source = Path(entry['path'])
        if not source.is_absolute():
            source = args.manifest.resolve().parent / source
        destination = out / Path(object_key).name
        copy_verified(source, destination, entry['sha256'])
        selected[label] = {'path': str(destination), 'key': object_key, 'sha256': entry['sha256']}
    raw, wav = Path(selected['raw']['path']), Path(selected['wav']['path'])
    probe_info = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(raw)]))['streams'][0]
    if (int(probe_info['sample_rate']), probe_info['channels'], probe_info.get('bits_per_raw_sample')) != (16000, 5, '16'):
        raise ValueError('Expected a 16-bit, 16000 Hz, five-channel raw recording.')
    with wave.open(str(wav)) as w:
        if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (16000, 1, 2):
            raise ValueError('Expected 16 kHz mono PCM16 ASR WAV; adapt alignment for other formats.')
        if w.getnframes() < 1600:
            raise ValueError('WAV shorter than 100 ms needs stronger alignment evidence.')
    tuning_path = (args.tuning or repo / 'app/src/main/assets/doa_tuning_config.json').resolve()
    mic_path = (args.mic_config or repo / 'app/src/main/assets/mic_config_single_linear_4_mic_array.json').resolve()
    tuning, mic = json.loads(tuning_path.read_text()), json.loads(mic_path.read_text())
    hardware = meta.get('hardwareChannels')
    expected_hardware = mic.get('recording_channels', []) + [mic.get('reference_channel')]
    if hardware is not None and hardware != expected_hardware:
        raise ValueError('Recorded hardware mapping differs from current mic config; reconcile geometry/order first.')
    scripts = Path(__file__).resolve().parent
    (work / 'probe_config.h').write_text(generate_config(tuning, mic, args.target_angle))
    build = work / 'build'
    command(['cmake', '-S', repo / 'tools', '-B', build, '-DCMAKE_BUILD_TYPE=Release'], work / 'configure.log')
    command(['cmake', '--build', build, '--target', 'single_array', '-j', '4'], work / 'build.log')
    flac = list(build.glob('**/libFLAC.a'))
    if len(flac) != 1:
        raise ValueError(f'Expected exactly one built FLAC library, found {len(flac)}')
    compile_args = [os.environ.get('CXX', 'c++'), '-std=c++17', '-O2', '-I', repo, '-I', work,
                    scripts / 'probe.cpp', build / 'libsingle_array.a', flac[0], '-o', work / 'probe']
    if sys.platform.startswith('linux'):
        compile_args.extend(['-ldl', '-pthread'])
    command(compile_args, work / 'compile-probe.log')
    command(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-f', 's16le', work / 'raw.pcm'], work / 'decode.log')
    raw_samples = (work / 'raw.pcm').stat().st_size // 10
    if raw_samples % 256 or (meta.get('samplesPerChannel') is not None and raw_samples != meta['samplesPerChannel']):
        raise ValueError('Incomplete frames or metadata sample-count mismatch.')
    command([work / 'probe', work / 'raw.pcm', work / 'frames.csv', work / 'aec.pcm'], work / 'replay.log')
    if (work / 'aec.pcm').stat().st_size != raw_samples * 2:
        raise ValueError('Replay did not preserve all input samples.')
    source_hashes = {str(f.relative_to(repo)): sha(f)
                     for f in sorted((repo / 'app/src/main/cpp').rglob('*'))
                     if f.is_file() and f.suffix in ('.cpp', '.h', '.c', '.cc', '.cmake', '.txt')}
    provenance = {
        'commit': subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True).strip(),
        'working_tree_status': subprocess.check_output(['git', '-C', str(repo), 'status', '--short'], text=True),
        'source_hashes': source_hashes, 'selected_files': selected,
        'bucket': manifest.get('bucket'), 'session_prefix': prefix,
        'tuning': tuning, 'tuning_path': str(tuning_path), 'tuning_sha256': sha(tuning_path),
        'mic_config': mic, 'mic_config_sha256': sha(mic_path), 'target_angle': args.target_angle,
        'target_source': args.target_source, 'assumptions': ['fresh DSP state at raw recording start',
         'fixed target angle', 'output times exclude live polling/thread scheduling'],
    }
    # Save provenance even if reliable automatic alignment subsequently fails.
    (out / (wav.stem + '-replay-provenance.json')).write_text(json.dumps(provenance, ensure_ascii=False, indent=2))
    from render import render
    render(work, out, wav, provenance, args.window, args.font)


if __name__ == '__main__':
    main()
