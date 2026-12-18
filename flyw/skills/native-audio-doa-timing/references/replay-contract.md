# Single-4-Mics-DOA 回放契约

在接入新版本或解释异常输出时读取本文。

## MCP 和文件

工具元数据中的实际名称可能带前缀。发现 `inspect_audio_session(input)` 后，使用其解析得到的 session 和 WAV key；随后 `download_audio_session(input)` 返回完整快照和 `manifestPath`。`analyze_audio(localPath)` 可确认完整解码、采样率、声道数和时长。脚本接受该下载清单，不直接访问 MinIO，也不保存链接签名。

所用清单字段：`bucket`、`sourceKey`、`sessionPrefix`、`metadata`、`files[].key/path/sha256/status`。`metadata.rawFile` 和 `channelNames` 用于确认原始文件和通道。内置路径要求原始 FLAC 顺序为 `mic0,mic1,mic2,mic3,reference`，不是 USB 原始八槽。参考通道在回放时映射到槽 4，不能沿用硬件槽 6。

## 当前适配器

`probe.cpp` 调用仓库的 `processPcmFrame()` 和 `getSessionResult()`，保留所有 PCM；构建链接项目 `tools` 中的 `single_array` 静态库。私有字段只用于诊断观测，声明顺序不变，生产源码不被编辑。若字段/API 改变，先阅读当前实现，再在独立诊断工作目录适配；不能用近似 Python VAD 代替实际 DSP 输出。

配置由当前 mic/tuning JSON 生成 `probe_config.h`，不沿用示例的数值。支持 16 kHz、256 点、四麦、至少 2 帧前瞻；其他格式明确失败，由 agent 另行适配。回放从原始录音开头开始，避免仅截取短片段导致噪声估计/AEC/人声记忆失真；原始录音开始前的现场状态无法恢复。

观测的 Session `detected_angle_deg >= 0` 为其有效点。全局点要求 `is_speech` 且有效角度。某些 UI 会优先显示同序号 Session 点并省略全局点；图为分析而保留两者，因此不声称逐像素复现界面。队列尾部 flush 时全局最新结果可能没有逐帧发布，CSV 用 `global_available=0` 和空值表示未知，不能当作无效点。

关键 CSV 字段：

- `frame,time`：从零开始的回放帧及其输入起始秒数。
- `rms_hp,floor,energy_active`：原生高通 RMS、该帧背景估计、内部能量状态。
- `spatial_angle,bands,preliminary`：目标方向候选、频段支持、能量/回声初筛结果。
- `angle`：Session 最终角度，负值表示拒绝。
- `global_angle,global_speech,global_available`：全局输出及其是否可观测。
- `emit_input_end`：输出产生时累计输入的秒数，不是声音内容起点或 UI 墙钟。
- `latency_ms,incomplete_lookahead`：实际可见前瞻窗口及是否处于尾部。
- `aligned_raw_audio_seconds`：使用 WAV 作为共同锚点，扣除测得的回放/原始偏移。

默认条件下前瞻窗口包含当前帧，8 帧窗口额外等待 7 帧；图的说明由当前参数生成。RMS 使用高通后的四麦；业务层参考麦 RMS 和放大后的 ASR WAV 不能直接拿来比这条门槛。

## 对齐及验收

分别在完整原始 Mic 0、回放 PCM 中对 WAV 做归一化相关，测得两个起点，差值用于统一时间轴。原始数据已和 WAV 匹配，不代表它的帧序号可以直接拿来当业务事件时间。

默认相关阈值 0.95，并检查相隔超过片段长度的第二个高峰，防止重复片段误匹配。静音、短片段、重采样、处理失真或重复语音可能使自动对齐不足以确定唯一位置；此时用可信采样 sidecar 或人工证据定位，再明确说明方法。阈值失败不能靠把图平移到预期位置来“修正”。

可用于本地验收的历史案例：原始 raw 71.504 秒、ASR 1.328 秒，原始 WAV 起点 57.481 秒；在 0726fc2 原参数、固定 90° 回放中，Session 有效帧的原始音频区间是 [57.945,58.057)、[58.121,58.265)、[58.281,58.329)。这些是测试期望，不能硬编码进脚本或用于其它录音。
