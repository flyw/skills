"""Render measured DSP outputs; no invented dots or fixed alignment offsets."""
import csv
import json
from pathlib import Path
import wave
import numpy as np
from scipy.signal import correlate
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import MaxNLocator


def alignment(x, wav):
    if len(wav) > len(x):
        raise ValueError('WAV is longer than the source audio.')
    q = wav - wav.mean()
    if np.dot(q, q) == 0:
        raise ValueError('Constant/silent WAV has no reliable correlation anchor.')
    s = x.astype(float)
    n = len(q)
    cs = np.r_[0., np.cumsum(s)]
    cs2 = np.r_[0., np.cumsum(s*s)]
    variance = cs2[n:] - cs2[:-n] - (cs[n:]-cs[:-n])**2/n
    scores = correlate(s, q, mode='valid', method='fft') / np.sqrt(np.maximum(variance, 1) * np.dot(q, q))
    index = int(np.argmax(scores))
    best = float(scores[index])
    # A second occurrence outside the selected segment is ambiguous even if both correlate well.
    other = scores.copy()
    other[max(0, index-n):min(len(other), index+n+1)] = -np.inf
    second = float(np.max(other))
    if best < .95 or second >= best - .01:
        raise ValueError(f'Unreliable/ambiguous alignment: best={best:.6f}, second={second:.6f}. '
                         'Use sample-level sidecar evidence; do not invent an offset.')
    return index/16000, best, (second if np.isfinite(second) else None)


def intervals(mask, times):
    transitions = np.diff(np.r_[False, mask, False].astype(int))
    return [(float(times[a]), float(times[b-1]+.016), int(b-a)) for a, b in
            zip(np.where(transitions == 1)[0], np.where(transitions == -1)[0])]


def choose_font(path):
    if path:
        if not path.is_file():
            raise ValueError(f'Font does not exist: {path}')
        return path
    for token in ('arial unicode', 'pingfang', 'notosanscjk', 'noto sans cjk', 'stheiti', 'wqy'):
        for name in sorted(font_manager.findSystemFonts()):
            if token in name.lower():
                return Path(name)
    raise ValueError('Chinese font unavailable; supply --font pointing to a CJK font.')


def render(work, out, wav_path, provenance, window=None, font=None):
    d = np.genfromtxt(work/'frames.csv', delimiter=',', names=True)
    d = np.atleast_1d(d)
    raw = np.fromfile(work/'raw.pcm', dtype='<i2').reshape(-1, 5)
    aec = np.fromfile(work/'aec.pcm', dtype='<i2').astype(float)
    with wave.open(str(wav_path)) as w:
        wav = np.frombuffer(w.readframes(w.getnframes()), dtype='<i2').astype(float)
    if len(d)*256 != len(raw) or len(aec) != len(raw) or not np.array_equal(d['frame'], np.arange(len(d))):
        raise ValueError('Replay frame/sample coverage is incomplete.')
    wav_start, raw_corr, raw_second = alignment(raw[:, 0], wav)
    replay_start, replay_corr, replay_second = alignment(aec, wav)
    offset = replay_start - wav_start
    times = d['time'] - offset
    wav_end = wav_start + len(wav)/16000
    lo, hi = window or (max(0, wav_start-1.2), min(len(raw)/16000, wav_end+.4))
    if hi > len(raw)/16000 or lo >= hi:
        raise ValueError('Display window falls outside the raw recording.')
    selected = (times >= lo) & (times < hi)
    global_valid = (d['global_available'] > .5) & (d['global_angle'] >= 0) & (d['global_speech'] > .5)
    session_valid = d['angle'] >= 0
    def first(mask):
        found = np.flatnonzero(selected & mask)
        return int(found[0]) if len(found) else None
    gf, sf = first(global_valid), first(session_valid)
    tuning = provenance['tuning']
    target = provenance['target_angle']
    font_manager.fontManager.addfont(str(choose_font(font)))
    font_name = font_manager.FontProperties(fname=str(choose_font(font))).get_name()
    plt.rcParams.update({'font.family': font_name, 'font.size': 10, 'axes.unicode_minus': False,
                         'svg.fonttype': 'path'})
    fig, axes = plt.subplots(4, 1, figsize=(15, 11.2), dpi=180, sharex=True,
                             gridspec_kw={'height_ratios': [1, .95, 1, 1.3]})
    i, j = round(lo*16000), round(hi*16000)
    axes[0].plot(np.arange(i,j)/16000, raw[i:j,0], color='#64748b', lw=.5)
    axes[0].set_ylabel('原始 Mic 0\nPCM16')
    axes[0].set_title(f'蓝色底纹：实际 WAV {wav_start:.3f}–{wav_end:.3f} s；橙线：局部首个 Session 有效点',loc='left',fontsize=10)
    spatial = (d['spatial_angle'] >= 0) & selected
    axes[1].scatter(times[spatial],d['spatial_angle'][spatial],s=13,c='#cbd5e1',marker='.',label='空间候选（尚不代表打点）')
    axes[1].scatter(times[selected & global_valid],d['global_angle'][selected & global_valid],s=25,
                    facecolors='none',edgecolors='#2563eb',label='全局 DOA 有效点')
    axes[1].scatter(times[selected & session_valid],d['angle'][selected & session_valid],s=24,
                    c='#ea580c',marker='x',label='Session 有效点')
    axes[1].axhline(target,color='#94a3b8',lw=.7,ls=':')
    all_angles = np.r_[d['spatial_angle'][spatial], d['global_angle'][selected & global_valid], target]
    axes[1].set_ylim(max(0,min(all_angles)-3),min(180,max(all_angles)+3))
    axes[1].set_ylabel('方向角（°）')
    axes[1].legend(loc='upper left',ncol=3,fontsize=9)
    axes[2].plot(times[selected],d['rms_hp'][selected],color='#2563eb',lw=1.5,label='原生高通后 RMS')
    axes[2].plot(times[selected],d['floor'][selected]+tuning['speech_rms_margin'],color='#dc2626',ls='--',
                 label=f"起音：底噪 + {tuning['speech_rms_margin']:g}，连续 {tuning['activation_frames']} 帧")
    axes[2].plot(times[selected],d['floor'][selected]+tuning['sustain_rms_margin'],color='#64748b',ls=':',
                 label=f"维持：底噪 + {tuning['sustain_rms_margin']:g}")
    axes[2].set_ylabel('RMS（PCM16）')
    axes[2].legend(loc='upper left',ncol=3,fontsize=9)
    lanes=[('空间候选存在',d['spatial_angle']>=0,times,'#94a3b8'),
           ('原生能量门控打开',d['energy_active']>0,times,'#0d9488'),
           ('全局 DOA 打点帧',global_valid,times,'#2563eb'),
           ('Session 打点帧',session_valid,times,'#ea580c'),
           ('Session 结果输出时刻¹',session_valid,d['emit_input_end'],'#7c3aed')]
    for row,(label,mask,axis_times,color) in enumerate(lanes):
        y=4-row
        if row==4:
            m=mask & (axis_times>=lo) & (axis_times<hi)
            axes[3].scatter(axis_times[m],np.full(sum(m),y),marker='|',s=160,color=color)
        else:
            for start,end,n in intervals(mask,axis_times):
                if end>lo and start<hi:
                    axes[3].broken_barh([(start,end-start)],(y-.25,.5),facecolors=color)
    axes[3].set_yticks(range(5),[x[0] for x in reversed(lanes)])
    axes[3].set_ylim(-.65,4.65)
    axes[3].set_xlabel('原始录音时间（秒）；打点帧按音频对齐，输出时刻按离线输入进度计算')
    axes[3].xaxis.set_major_locator(MaxNLocator(nbins=24))
    for ax in axes:
        ax.set_xlim(lo,hi)
        ax.axvspan(wav_start,wav_end,color='#dbeafe',alpha=.30,zorder=0)
        ax.axvline(wav_start,color='#dc2626',ls='--',lw=1)
        ax.axvline(wav_end,color='#2563eb',ls='--',lw=1)
        if sf is not None:
            ax.axvline(times[sf],color='#ea580c',ls=':',lw=1.1)
        ax.grid(alpha=.18,lw=.5);ax.set_axisbelow(True)
    if lo <= wav_start <= hi:
        axes[0].text(wav_start,.91,' C · WAV 起点',transform=axes[0].get_xaxis_transform(),color='#b91c1c')
    point_label=f'Session 局部首点 {times[sf]:.3f} s' if sf is not None else '该区间没有 Session 有效点'
    axes[0].text(.98,.91,point_label,transform=axes[0].transAxes,ha='right',color='#c2410c')
    fig.suptitle(f'{wav_path.name} · DOA 打点时机',fontsize=18,x=.14,ha='left')
    fig.text(.14,.937,f"源码 {provenance['commit'][:7]}；固定目标 {target:g}° ±{tuning['session_angle_tolerance_deg']:g}°；每帧 16 ms；当前回放参数。",fontsize=10)
    delay=(tuning['lookahead_frames']-1)*16
    fig.text(.14,.027,f'¹ 输出时刻不代表现场 UI 墙钟；前瞻额外等待 {delay:g} ms，不含线程调度。队列尾部全局未知帧以 CSV 为准。',fontsize=9)
    fig.text(.14,.008,f'原始 / 回放音频测得偏移 {offset*1000:.3f} ms；目标来源：{provenance["target_source"]}',fontsize=9)
    fig.subplots_adjust(left=.14,right=.98,top=.88,bottom=.09,hspace=.20)
    base=out/(wav_path.stem+'-doa-timing')
    for ext in ('png','svg','pdf'):
        fig.savefig(str(base)+'.'+ext,facecolor='white')
    plt.close(fig)
    with (out/(wav_path.stem+'-doa-frames.csv')).open('w') as f:
        writer=csv.writer(f)
        writer.writerow([*d.dtype.names,'aligned_raw_audio_seconds','global_valid','session_valid'])
        for k in range(len(d)):
            writer.writerow([*d[k],times[k],int(global_valid[k]),int(session_valid[k])])
    with (out/(wav_path.stem+'-doa-intervals.csv')).open('w') as f:
        writer=csv.writer(f);writer.writerow(['kind','audio_start_seconds','audio_end_exclusive','frame_count'])
        for label,mask in [('global',global_valid),('session',session_valid)]:
            for start,end,n in intervals(mask,times):
                writer.writerow([label,start,end,n])
    result={**provenance,'raw_correlation':raw_corr,'replay_correlation':replay_corr,
            'raw_second_peak':raw_second,'replay_second_peak':replay_second,
            'wav_start_raw_seconds':wav_start,'wav_end_raw_seconds':wav_end,
            'replay_minus_raw_seconds':offset,'local_window':[lo,hi],
            'global_first_audio_seconds':float(times[gf]) if gf is not None else None,
            'session_first_audio_seconds':float(times[sf]) if sf is not None else None,
            'session_first_emit_input_seconds':float(d['emit_input_end'][sf]) if sf is not None else None,
            'local_session_intervals':intervals(session_valid & selected,times)}
    Path(str(base)+'.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(json.dumps({k:result[k] for k in ('wav_start_raw_seconds','replay_minus_raw_seconds',
          'global_first_audio_seconds','session_first_audio_seconds','local_session_intervals')},ensure_ascii=False))
    print(str(base)+'.png')
