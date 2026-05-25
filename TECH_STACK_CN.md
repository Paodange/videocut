# AI 视频处理自动化 Agent 技术栈建议

## 1. 总体原则

本项目建议采用“自研业务主流程 + 复用成熟开源组件”的技术路线。

自研部分：

- Agent 编排流程。
- 账号风格画像。
- 剪辑方案生成。
- 视频版本管理。
- 表现数据导入与分析。
- 优化建议生成。

复用部分：

- 视频转写。
- 镜头检测。
- 视频裁剪、合成、转码。
- 字幕烧录。
- 基础数据存储和 API 服务框架。

## 2. 推荐技术栈总览

| 模块 | MVP 推荐技术 | 后续可升级方向 |
|---|---|---|
| 后端服务 | Python + FastAPI | 分布式任务服务 |
| 数据库 | SQLite | PostgreSQL |
| 数据模型 | Pydantic + SQLAlchemy | Alembic 迁移体系 |
| 异步任务 | 本地任务队列 / RQ | Celery / Dramatiq |
| 视频处理 | FFmpeg | FFmpeg + GPU 加速 |
| 视频转写 | faster-whisper | WhisperX / 云端 ASR |
| 镜头检测 | PySceneDetect | 多模态镜头理解 |
| 关键帧抽取 | FFmpeg | 视频 embedding 检索 |
| 剪辑计划 | 自研 edit_plan.json | 可视化时间线编辑器 |
| 视频渲染 | FFmpeg | Remotion |
| 前端 | React + Vite | Next.js / Electron |
| UI 组件 | shadcn/ui + Tailwind CSS | 自定义设计系统 |
| 数据分析 | pandas | DuckDB / BI 看板 |
| 文件存储 | 本地文件系统 | S3 / OSS / MinIO |
| 抖音数据 | CSV / Excel 手动导入 | 抖音开放平台 API |

## 3. 后端技术选型

### 3.1 Python

Python 适合作为 MVP 主语言，原因：

- 视频、音频、AI、数据分析生态成熟。
- FFmpeg、Whisper、PySceneDetect、pandas 等工具集成方便。
- 适合快速构建离线 pipeline。

### 3.2 FastAPI

FastAPI 适合作为服务层框架，原因：

- API 开发效率高。
- Pydantic 数据校验体验好。
- 自动生成接口文档。
- 适合前后端分离。

### 3.3 Pydantic + SQLAlchemy

MVP 阶段建议使用：

- Pydantic 定义接口输入输出。
- SQLAlchemy 定义数据库模型。
- 后续引入 Alembic 管理数据库迁移。

不建议第一版过早引入复杂 ORM 封装，避免后续扩展受限。

## 4. 视频处理技术选型

### 4.1 FFmpeg

FFmpeg 是 MVP 的核心视频处理工具，负责：

- 视频裁剪。
- 视频合并。
- 格式转换。
- 音频提取。
- 关键帧抽取。
- 字幕烧录。
- BGM 混音。
- 9:16 竖屏输出。

### 4.2 PySceneDetect

PySceneDetect 用于检测镜头切换和视频场景边界，适合分析历史视频的剪辑节奏：

- 平均镜头时长。
- 镜头数量。
- 快慢节奏识别。
- 可辅助生成风格画像。

### 4.3 faster-whisper

faster-whisper 用于语音转文字，适合 MVP：

- 本地可运行。
- 比原版 Whisper 更快、更省显存。
- 可输出带时间戳的转写结果。
- 适合后续生成字幕和分析口播结构。

后续如果字幕时间轴精度要求更高，可升级到 WhisperX。

## 5. AI 与 Agent 层

### 5.1 Agent Orchestrator

建议自研一个轻量编排层，负责串联：

1. 历史视频分析。
2. 风格画像生成。
3. 原始素材分析。
4. 剪辑方案生成。
5. 视频渲染。
6. 数据导入。
7. 优化报告。

第一版可以不引入复杂 Agent 框架，先使用明确的 pipeline 更稳。

### 5.2 LLM 使用位置

LLM 适合用于：

- 总结账号风格画像。
- 识别口播结构。
- 生成开头 hook。
- 生成剪辑方案。
- 解释剪辑选择。
- 输出优化建议。

不建议让 LLM 直接操作视频文件。更稳的方式是让 LLM 输出结构化 JSON，再由确定性代码执行剪辑和渲染。

### 5.3 核心 JSON

项目里应优先设计三个核心 JSON：

- `style_profile.json`：账号风格画像。
- `clip_inventory.json`：原始素材片段清单。
- `edit_plan.json`：剪辑计划。

这三个结构是系统的核心资产。

## 6. 前端技术选型

### 6.1 React + Vite

MVP 前端建议使用 React + Vite：

- 开发速度快。
- 适合构建上传、列表、预览、报告页面。
- 后续可以平滑扩展成更复杂的编辑器。

### 6.2 shadcn/ui + Tailwind CSS

适合快速搭建干净、实用的后台工具界面：

- 上传历史视频。
- 查看风格画像。
- 上传原始素材。
- 查看生成版本。
- 导入表现数据。
- 查看优化报告。

MVP 阶段不建议做复杂时间线编辑器。

## 7. 数据库与文件存储

### 7.1 SQLite

MVP 阶段建议使用 SQLite：

- 部署简单。
- 适合本地验证。
- 不需要额外数据库服务。

### 7.2 PostgreSQL

进入多人使用或生产环境后，升级 PostgreSQL：

- 更适合并发。
- 更适合复杂查询。
- 更适合长期数据沉淀。

### 7.3 本地文件系统

MVP 阶段视频文件直接存储在本地目录：

- `storage/uploads/published`
- `storage/uploads/raw`
- `storage/derived/audio`
- `storage/derived/keyframes`
- `storage/exports`

后续再迁移到对象存储。

## 8. 数据分析技术选型

### 8.1 pandas

MVP 阶段使用 pandas 分析表现数据：

- 导入 CSV / Excel。
- 清洗字段。
- 聚合播放、点赞、评论、分享、完播率。
- 按视频特征做简单分组对比。

### 8.2 后续升级

数据量变大后可考虑：

- DuckDB：适合本地分析大量 CSV / Parquet。
- PostgreSQL：适合业务查询。
- BI 看板：适合团队复盘。

## 9. 抖音数据接入

MVP 第一阶段：

- 通过 CSV / Excel 手动导入数据。

后续阶段：

- 接入抖音开放平台。
- 使用 OAuth 获取授权。
- 拉取授权账号的视频互动数据。

不建议：

- 把非官方爬虫作为生产级核心能力。

## 10. 第一版项目结构建议

```text
videocut/
  backend/
    app/
      api/
      core/
      db/
      models/
      schemas/
      services/
        video_analysis/
        transcription/
        style_profile/
        clip_analysis/
        edit_planning/
        rendering/
        performance/
        optimization/
      workers/
    tests/
  frontend/
    src/
      pages/
      components/
      api/
  storage/
    uploads/
      published/
      raw/
    derived/
      audio/
      keyframes/
      transcripts/
    exports/
  docs/
```

## 11. MVP 实现顺序

### Step 1：后端骨架

- FastAPI 项目初始化。
- SQLite 数据库。
- 基础数据模型。
- 文件上传接口。

### Step 2：历史视频分析

- 视频入库。
- 音频提取。
- faster-whisper 转写。
- PySceneDetect 镜头检测。
- 关键帧抽取。
- 生成初版风格画像。

### Step 3：原始素材分析

- 原始素材上传。
- 转写与分段。
- 片段打分。
- 生成素材片段清单。

### Step 4：剪辑方案生成

- 根据风格画像和素材片段生成 3 个 edit_plan。
- 输出版本理由、封面文案和标题建议。

### Step 5：视频渲染

- 根据 edit_plan 调用 FFmpeg。
- 生成 9:16 视频。
- 添加字幕。
- 输出 3 个候选版本。

### Step 6：表现数据导入

- 支持 CSV / Excel 上传。
- 校验字段。
- 关联平台视频与系统版本。

### Step 7：优化报告

- 聚合表现数据。
- 对比不同视频特征表现。
- 输出下一轮建议。

## 12. 当前推荐结论

第一版建议技术栈：

- 后端：Python + FastAPI。
- 数据库：SQLite。
- 视频处理：FFmpeg + PySceneDetect。
- 转写：faster-whisper。
- 数据分析：pandas。
- 前端：React + Vite + shadcn/ui + Tailwind CSS。
- 渲染：MVP 使用 FFmpeg，后续再考虑 Remotion。
- 抖音数据：MVP 手动导入，后续接官方 API。

