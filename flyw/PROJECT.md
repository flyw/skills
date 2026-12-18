# 项目说明 (PROJECT.md)

## 1. 项目定位
基于 Antigravity / Codex 插件架构的领域知识与协作契约管理工具包 (`flyw`)。

## 2. 核心功能与架构
通过插件内包含的领域与工作流 Skill，提供基于 Spec/Ticket 的多 Agent 协同、上下文设计访谈、轻量可视化、项目契约同步、Android APK 构建分发以及音频 DOA 回放取证等能力。

## 3. 项目技能清单 (Skills List)

1. **`agent-ticket-planner` / `agent-initiative-orchestrator` / `agent-ticket-executor` / `agent-ticket-verifier` / `loopai`**
   - **说明**：Spec-first 的多阶段 Ticket 规划、编排、执行与独立校验工作流，以及 `loopai` CLI 调度入口。

2. **`grill-with-context`**
   - **说明**：结合当前仓库的 `AGENTS.md`、`PROJECT.md` 与对话上下文进行设计访谈，梳理尚未决定的关键决策。

3. **`show-me`**
   - **说明**：使用 Mermaid、ASCII、表格、diff 或伪代码等小型可视化方式解释当前主题。

4. **`sync-project-summary`**
   - **说明**：工作契约与项目描述同步工具。从对话上下文中自动提取信息，维护 `./AGENTS.md`、`docs/project-records/` 与 `./PROJECT.md`。

5. **`apk-release-distributor`**
   - **说明**：Android 应用编译打包与自动化分发工具。支持 Release / Debug 双版本统一分组管理、一键 REST API 发布、在线更新 Release Notes 及生成无线 ADB 安装指令。

6. **`native-audio-doa-timing`**
   - **说明**：通过音频 MCP 获取 MinIO 链接对应的原始多通道录音和 ASR WAV，回放并生成 DOA 与 VAD 起音时序图。
