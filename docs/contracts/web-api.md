# Web/App API Contract

2026-12-28 · V0.9

## `POST /api/readings/main`

提交已创建图的 ID。启用加密存档时，访客在请求头中携带 `X-Chart-Token`，值为创建图时返回的 `claim_token`。令牌不要写进 URL。

```json
{"chart_id": "chart_xxx"}
```

主报告由本站根据盘面生成。旧图无需补填昵称。若旧报告缺少文章，服务根据已保存的图补齐响应，保留原始存档。

| 字段 | 含义 |
| --- | --- |
| `essay.title`、`essay.lead` | 文章标题和导语 |
| `essay.chapters[]` | 三章正文。每章含 `title`、段落数组 `paragraphs` 与依据数组 `basis` |
| `channel_overview` | 通道概览 |
| `l2` | 纯文本版导语与三章正文，段间以两个换行符分隔 |
| `explore` | 主题入口 |

网页上的「保存文章」由浏览器下载当前文章，格式为 Markdown。文件包含标题、导语、各章正文和图中依据，省去昵称、出生资料和聊天记录。

## `POST /api/readings/detail`

按需生成中心、通道、闸门、变量或人生主轴细读。所有结构必须来自当前盘面白名单。

## `POST /api/charts`

创建正式人类图。

请求：

```json
{
  "user_name": "小禾",
  "gender": "female",
  "birth_date": "1970-02-04",
  "birth_time": "12:00",
  "city": "杭州",
  "region": "浙江"
}
```

规则：

- `user_name` 必填，可以用化名。去掉首尾空白后应为 1 至 40 个字符，写在一行内，至少包含一个可见字符。昵称随图保存，用于展示，不参与排盘计算。旧图可继续读取，无需补填昵称。
- 未填、全空白或仅含零宽字符时返回 `422 user_name_required`。过长、内部含换行或控制字符时返回 `422 user_name_invalid`。错误码见 `detail.code`，中文提示见 `detail.message`。
- `birth_date` 和 `birth_time` 必填。已填昵称和生日但缺出生时间时返回 `422 birth_time_required`，不生成正式图表。
- 需要提供 IANA 时区 `timezone_name`，或能确定出生地时区的 `city/region/country` 信息。网页支持按省市选择或自选时区。

响应重点字段：

```json
{
  "chart_id": "chart_xxx",
  "user_name": "小禾",
  "chart": {},
  "display_summary": {
    "strategy": "等待回应",
    "authority_professional": "Sacral Authority"
  },
  "guidance": {
    "center_notes": [],
    "channel_notes": [],
    "talent_sections": []
  },
  "bodygraph_svg_url": "/api/charts/chart_xxx/bodygraph.svg",
  "bodygraph_svg": "<svg ...",
  "precision_warnings": []
}
```

## `POST /api/reports`

生成报告。

请求：

```json
{
  "chart_id": "chart_xxx",
  "report_type": "body-energy",
  "question": "可选覆盖问题"
}
```

`report_type` 可选：

- `overview`
- `body-energy`
- `talent`
- `career`
- `relationship`
- `deep`

响应重点字段：

```json
{
  "report_id": "report_xxx",
  "report_type": "body-energy",
  "focus": "growth",
  "answer_markdown": "...",
  "body_energy": {},
  "deep_synthesis": {},
  "citations": [],
  "suggested_followups": [],
  "export_markdown": "..."
}
```

## `POST /api/chat`

围绕当前图表追问。

请求：

```json
{
  "chart_id": "chart_xxx",
  "question": "我的喉咙中心和表达方式应该怎么用？",
  "session_id": "可选",
  "map_type": "body",
  "map_item_key": "可选",
  "entry_source": "followup_button",
  "synthesis_mode": "full_chart",
  "external_ai_consent": true
}
```

响应重点字段：

```json
{
  "session_id": "session_xxx",
  "focus": "growth",
  "answer_markdown": "...",
  "answer_provider": "deepseek",
  "answer_model": "deepseek-chat",
  "provider_configured": true,
  "entry_source": "followup_button",
  "synthesis_mode": "full_chart",
  "external_ai_consent": true,
  "citations": [],
  "map_context": {
    "map_type": "body",
    "title": "身体报告",
    "sections": [],
    "retrieved_knowledge": []
  },
  "suggested_followups": [],
  "session": {
    "messages": []
  }
}
```

说明：

- 只有同时配置 `DEEPSEEK_API_KEY` 且请求显式传入 `external_ai_consent: true` 时才使用 DeepSeek。
- 未提供同意时，即使服务端已配置模型，也只使用本地结构化解读引擎。
- 远程上下文包含用户输入的问题、本轮会话与脱敏盘面摘要，不额外包含昵称、出生日期、出生时间或出生地。
- 未配置或外部服务不可用时，接口回退到本地结构化解读引擎。
- 无论使用哪个 provider，回答都必须基于当前 `chart`、`context_blocks`、`map_context` 和引用，不允许编造图表事实。
- 当问题包含“天赋、优势、潜能、使命、主航道、深挖”等意图时，默认进入 `focus: talent`，回答必须引用真实结构并输出具体天赋模块、误用方式和可观察练习。

## `POST /api/interpretation-maps`

即时生成 V0.9 主题报告。支持 `body`、`channels`、`wealth`、`talent`、`relationship`、`mission` 与兼容用的 `professional`。该接口不等待外部模型；前端先展示完整结构化报告，DeepSeek 只在用户主动追问时通过 `/api/chat` 参与。

请求：

```json
{
  "chart_id": "chart_xxx",
  "map_type": "wealth",
  "depth": "deep"
}
```

`map_type` 可选：

- `channels`
- `body`
- `wealth`
- `talent`
- `relationship`
- `mission`
- `professional`

响应重点字段：

```json
{
  "product_version": "0.9.0",
  "map_type": "wealth",
  "title": "财富报告",
  "description": "...",
  "overview": "文章导语",
  "essay": {
    "title": "文章标题",
    "lead": "文章导语",
    "chapters": [
      {
        "title": "章节标题",
        "paragraphs": ["第一段", "第二段"],
        "basis": ["图中依据"],
        "item_key": "wealth.income-route",
        "question": "怎样把前面花过的功夫算进报价？"
      }
    ]
  },
  "generation_mode": "instant",
  "professional_facts": ["类型：纯生产者"],
  "sections": [
    {
      "key": "wealth-route",
      "title": "钱更可能从哪里来",
      "items": [
        {
          "key": "wealth.income-route",
          "title": "钱更可能从哪里来",
          "diagnosis_depth": "deep",
          "chart_basis": ["通道：02-14"],
          "professional_basis": "...",
          "user_language": "...",
          "life_scenes": [],
          "embodied_expression": [],
          "blind_spots": [],
          "stuck_patterns": [],
          "stuck_causes": [],
          "common_blocks": [],
          "practices": [],
          "followup_questions": []
        }
      ]
    }
  ],
  "retrieved_knowledge": [],
  "sources": [],
  "suggested_questions": []
}
```

说明：

- 地图条目必须能追溯到真实图表事实：类型、策略、权威、中心、通道、闸门或行星激活。
- 通道与五个主题的 `deep` 报告提供 `essay`，`overview` 与 `essay.lead` 一致。其他深度与 `professional` 允许 `essay` 为空，客户端可继续读取 `sections`。
- 章节的 `item_key` 对应 `sections[].items[].key`。追问时，将它作为 `map_item_key`，连同 `chart_id`、`map_type` 和用户确认的 `question` 一起发送到 `POST /api/chat`。
- V0.9 延续 `diagnosis_depth`：`deep` 输出完整特质诊断层；`standard` 输出简版盲区和卡住状态；`trace` 只做事实核验和防误读。前端把这些字段编排为连续文章，不直接暴露内部结构名。
- `deep` 条目必须返回 `embodied_expression`、`blind_spots`、`stuck_patterns`、`stuck_causes`，并且 `stuck_causes` 同时说明盘面机制和现实场景。
- `retrieved_knowledge` 来自 `references/research-corpus/v0.3/knowledge_atoms.json`。
- `sources` 来自 `references/research-corpus/v0.3/sources.json`，只暴露来源元信息，不复制版权正文。
- 服务端 `prompt_pack` 与 `system_prompt` 不属于公共响应，前端或第三方调用不会获得内部提示词。

## `POST /api/images/reading-visual`

生成报告视觉封面/能量图。正式 BodyGraph 仍由 `/api/charts/{chart_id}/bodygraph.svg` 提供，避免图片模型画错通道、闸门或左右行星列表。

请求：

```json
{
  "chart_id": "chart_xxx",
  "prompt": "身体能量解读视觉封面",
  "aspect_ratio": "3:4"
}
```

响应重点字段：

```json
{
  "image_id": "image_xxx",
  "chart_id": "chart_xxx",
  "provider": "minimax",
  "model": "image-01",
  "prompt": "...",
  "image_url": "data:image/jpeg;base64,...",
  "fallback_bodygraph_svg_url": "/api/charts/chart_xxx/bodygraph.svg",
  "provider_configured": true
}
```

说明：

- 配置 `MINIMAX_API_KEY` 后调用 MiniMax Image Generation。
- 未配置时返回 `provider_configured: false` 和标准 BodyGraph fallback，不报错。
- 默认返回 base64 data URL；也兼容 provider 返回的 URL。

## `GET /api/product/providers`

返回外部 AI provider 的非敏感配置状态，不包含密钥。

```json
{
  "deepseek": {
    "configured": true,
    "model": "deepseek-chat",
    "base_url": "https://api.deepseek.com"
  },
  "claude": {
    "configured": false,
    "model": "claude-opus-4-8",
    "base_url": "https://api.anthropic.com"
  },
  "minimax": {
    "configured": true,
    "model": "image-01",
    "endpoint": "https://api.minimax.io/v1/image_generation",
    "response_format": "base64"
  }
}
```

## 兼容性

- `chart` 继续使用 `HumanDesignChart` 契约。
- `answer_markdown`、`context_blocks`、`citations` 继续来自 `LLMProductPackage`。
- `deep_synthesis` 是 Web/App 上层报告包装字段，包含 `headline`、`thesis`、`structure_formula`、`research_method_notes`、`non_genericity_checks`、`suggested_experiments` 和 `research_sources`。
- Web/App 新增字段只作为上层产品包装，不改变底层 chart 和 LLM package 字段语义。


## POST /api/time-window

昵称 `user_name` 必填，校验规则和错误码与 `POST /api/charts` 相同。此接口仅校验昵称，不保存也不返回。

```json
{
  "user_name": "示例",
  "birth_date": "2001-07-14",
  "start_time": "09:00",
  "end_time": "10:45",
  "timezone_name": "Asia/Hong_Kong"
}
```

还需提供同一公历日 `birth_date`、两项当地时间 `start_time` 与 `end_time`（HH:MM），以及 IANA 时区 `timezone_name`。结束时间须晚于开始时间。遇到不存在或有两种解释的端点会返回 422。

服务按时段长度选择 1、5、10、15 或 30 分钟步长，包含起止点。返回 `sample_count`、`interval_minutes`、含偏移的 `start`、`end`、六项 `facets`、共同通道 `stable_channels` 和变化通道 `variable_channels`。每项的 `changes` 包括第一个采样值及后续与前次不同的采样点。`stable` 仅说明采样点一致，不能排除采样间隙中的变化。此接口不创建图或存档。
