# 大模型接入方案

## 1. 当前状态

当前系统已经跑通完整 MVP 链路：

```text
上传历史视频
  -> 视频基础分析
  -> 风格画像
  -> 上传原始素材
  -> 原始素材切片
  -> 生成剪辑计划
  -> 渲染视频
  -> 导入表现数据
  -> 生成优化报告
```

但当前版本的核心决策仍然是规则化的：

- 风格画像基于视频时长、比例、帧率、关键帧数量等基础指标生成。
- 原始素材按固定时间窗口切片。
- 剪辑计划按固定策略生成 3 个版本：
  - `hook_first`
  - `dense_info`
  - `steady_pace`
- 优化报告使用简单统计规则生成建议。

当前已完成第一阶段接入：

- 历史视频风格画像可选使用 OpenAI-compatible API。
- 原始素材片段评分可选使用 OpenAI-compatible API。
- 剪辑方案生成可选使用 OpenAI-compatible API。

配置中开启：

```toml
[llm]
enabled = true
api_key = "your-api-key"
base_url = "https://api.openai.com/v1"
model = "gpt-4.1-mini"
```

模型失败或输出校验失败时，会自动回退：

- 风格画像回退到统计版画像。
- 原始素材片段评分回退到规则评分。
- 剪辑方案回退到规则化剪辑方案。

## 2. 接入目标

大模型接入后，系统要从“规则化自动化”升级为“理解内容和风格的剪辑 Agent”。

第一阶段目标：

- 让大模型参与历史视频风格总结。
- 让大模型参与原始素材片段评分。
- 让大模型生成更合理的 `edit_plan.json`。
- 让大模型生成更像运营复盘的优化报告。

不建议第一阶段让大模型直接操作视频文件。大模型只输出结构化 JSON，视频裁剪和渲染继续由确定性代码执行。

## 3. 推荐模型方案

### 3.1 默认推荐

建议第一版使用 OpenAI API。

推荐模型：

- 文本与结构化 JSON：`gpt-4.1-mini` 或同等级低成本模型。
- 多模态关键帧分析：支持图片输入的模型，例如 `gpt-4.1-mini`。

原因：

- 结构化输出稳定。
- 多模态能力适合分析关键帧。
- 后续可以按成本和速度替换模型供应商。

### 3.2 可配置模型供应商

配置文件建议增加：

```toml
[llm]
provider = "openai"
api_key = ""
base_url = ""
model = "gpt-4.1-mini"
vision_model = "gpt-4.1-mini"
enabled = false
```

说明：

- `enabled = false` 时继续使用当前规则逻辑。
- `enabled = true` 时优先使用大模型。
- `base_url` 预留给兼容 OpenAI API 格式的模型服务。

## 4. 接入位置

## 4.1 历史视频风格画像

当前输入：

- 视频基础信息。
- 关键帧路径。
- 转写 JSON，如果开启 faster-whisper。
- 镜头检测 JSON，如果开启 PySceneDetect。

大模型任务：

- 总结开头结构。
- 总结视频节奏。
- 总结字幕与画面风格。
- 总结内容结构。
- 总结 CTA 和标题风格。
- 输出结构化 `style_profile.json`。

输出示例：

```json
{
  "opening_hook_types": ["反常识开头", "痛点开头"],
  "average_video_length": 38.5,
  "pacing": "快节奏，前 3 秒信息密度高",
  "subtitle_style": {
    "position": "bottom",
    "density": "high",
    "tone": "short punchy phrases"
  },
  "visual_style_notes": ["近景口播", "硬切为主", "重点词强调"],
  "cta_patterns": ["评论区引导", "关注后看下一条"],
  "editing_rules": [
    "开头 3 秒必须出现明确痛点",
    "单段口播不超过 6 秒",
    "每 8 到 12 秒需要一次视觉变化"
  ]
}
```

## 4.2 原始素材片段评分

当前输入：

- 原始视频固定切片。
- 转写文本，如果已开启转写。

大模型任务：

- 判断片段是否可用。
- 判断是否适合作为开头。
- 标记废话、重复、跑题、亮点。
- 给出片段主题标签。
- 输出每个片段的推荐用途。

输出示例：

```json
{
  "clip_id": "xxx",
  "usable": true,
  "recommended_usage": "opening_candidate",
  "hook_potential_score": 0.86,
  "clarity_score": 0.78,
  "speaker_energy_score": 0.7,
  "topic_tags": ["价格痛点", "产品卖点"],
  "reason": "片段前半句有明确冲突，适合作为开头。"
}
```

## 4.3 剪辑方案生成

当前输入：

- `style_profile.json`
- `clip_inventory.json`
- 用户目标，例如带货、涨粉、知识科普。

大模型任务：

- 从候选片段中选择合适片段。
- 生成 3 个不同版本。
- 决定片段顺序。
- 决定 hook 文案。
- 决定标题、封面文案、字幕风格。
- 输出合法的 `edit_plan.json`。

关键约束：

- 大模型只能选择已有片段 ID。
- 时间范围必须落在片段原始范围内。
- 目标总时长必须合理。
- 输出必须通过 Pydantic schema 校验。
- 校验失败时自动重试一次。

## 4.4 优化报告生成

当前输入：

- 视频版本特征。
- 表现数据。
- 已生成的 edit_plan。

大模型任务：

- 解释数据现象。
- 找出表现好的剪辑元素。
- 找出需要减少的元素。
- 生成下一轮 A/B 测试建议。

输出结构：

```json
{
  "summary": "最近表现最好的是 hook_first 版本。",
  "continue_using": [],
  "reduce_using": [],
  "next_tests": [],
  "data_caveats": []
}
```

## 5. 技术设计

## 5.1 新增模块

建议新增：

```text
backend/app/services/llm/
  client.py
  schemas.py
  prompts.py
  style_profile_generator.py
  clip_scorer.py
  edit_plan_generator.py
  optimization_writer.py
```

职责：

- `client.py`：统一调用模型。
- `schemas.py`：定义模型输出 JSON schema。
- `prompts.py`：集中管理 prompt。
- `style_profile_generator.py`：生成风格画像。
- `clip_scorer.py`：生成片段评分。
- `edit_plan_generator.py`：生成剪辑方案。
- `optimization_writer.py`：生成复盘建议。

## 5.2 配置

新增配置：

```toml
[llm]
enabled = false
provider = "openai"
api_key = ""
base_url = ""
model = "gpt-4.1-mini"
vision_model = "gpt-4.1-mini"
timeout_seconds = 60
max_retries = 2
```

## 5.3 输出校验

所有大模型输出必须：

- 是 JSON。
- 通过 Pydantic schema 校验。
- 失败后自动重试。
- 失败后回退到当前规则逻辑。

## 5.4 可追溯性

建议保存：

- prompt 版本。
- 模型名称。
- 输入摘要。
- 输出 JSON。
- 校验错误。

保存路径：

```text
storage/derived/llm_runs/
```

## 6. 开发顺序

建议分 4 步做：

### Step 1：LLM 基础设施

- 增加配置。
- 增加 OpenAI-compatible client。
- 增加统一 JSON 调用方法。
- 增加调用日志。

### Step 2：LLM 剪辑方案生成

优先接这里。

原因：

- 对最终视频效果提升最大。
- 不依赖复杂视觉分析。
- 可以直接使用现有 `style_profile` 和 `clip_segments`。

保留当前规则生成作为 fallback。

### Step 3：LLM 原始素材评分

- 基于转写文本评分。
- 没有转写时先只基于片段时间和占位信息 fallback。

### Step 4：LLM 风格画像和优化报告

- 风格画像接入 transcript、scene、keyframes。
- 优化报告把统计结果转成更自然的运营建议。

## 7. 风险与处理

### 7.1 输出不稳定

处理：

- 强制 JSON schema。
- Pydantic 校验。
- 自动重试。
- fallback 到规则逻辑。

### 7.2 成本不可控

处理：

- 默认只在剪辑方案生成阶段调用大模型。
- 限制传入片段数量。
- 只传关键字段，不传完整大文件。
- 多模态关键帧分析后置。

### 7.3 隐私问题

处理：

- 配置中显式开启大模型。
- 默认关闭。
- 后续可支持本地模型或私有化 API。

### 7.4 打包问题

处理：

- LLM API 调用本身不增加很多 exe 体积。
- Whisper 本地模型不默认打包。
- PySceneDetect / faster-whisper 作为可选打包项。

## 8. 推荐确认项

开发前需要确认：

- 是否使用 OpenAI-compatible API。
- API Key 放在 `config/app.toml` 还是环境变量。
- 第一阶段是否优先接“剪辑方案生成”。
- 是否允许模型读取转写文本和关键帧摘要。
- 模型失败时是否自动回退到当前规则剪辑。
