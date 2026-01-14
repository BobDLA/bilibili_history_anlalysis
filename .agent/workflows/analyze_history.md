---
description: Analyze Bilibili watch history to discover interests (Top Creators, Keywords)
---
# 分析 Bilibili 历史记录

此工作流根据您的 Bilibili 观看历史生成兴趣报告。
它分析：
- **热门创作者**：您观看次数最多的 UP 主。
- **热门关键词**：视频标题中出现频率最高的主题。

## Usage

Run the analysis tool. You can specify a date range.

### 1. Analyze Recent History (All Time / Default)

```bash
python /mnt/hdd/work/bilibili_analysis/main.py analyze
```

### 2. Analyze Specific Time Range

Example: Analyze January 2024

```bash
python /mnt/hdd/work/bilibili_analysis/main.py analyze --start 2024-01-01 --end 2024-01-31
```

### 3. Auto-Sync
If your local data is not up to date, you can use `--auto-sync` check and sync automatically.

```bash
python /mnt/hdd/work/bilibili_analysis/main.py analyze --auto-sync
```

## 解读

- **创作者**：视频的上传者。高观看时间表示偏好的频道。
- **关键词**：视频标题中的常用词。高频出现表示对该主题感兴趣（例如，“测评”、“游戏”、“教程”）。

## 报告生成 (Report Generation)

每次分析后，请务必生成分析报告并保存到 `reports/` 目录。
文件命名必须遵循以下格式：

**格式**: `reports/analysis_YYYYMMDD_START-END.md`
**示例**: `reports/analysis_20260114_1100-1300.md` (时间段) 或 `reports/analysis_20260111_20260112.md` (日期跨度)

### 报告模版 (Template)

请复制以下 Markdown 模版并按实际分析结果填写：

```markdown
# [标题: 兴趣分析报告 / 观看分析报告]

**日期范围:** YYYY-MM-DD [HH:MM] - YYYY-MM-DD [HH:MM]
**生成时间:** YYYY-MM-DD HH:MM

## 1. 概览 (Overview)
在此期间，共观看 **[N]** 个视频，总时长 **[HH:MM]**。
[一句话总结，例如：主要偏好集中在 XX 和 XX，但也包含 XX。]

## 2. 基础统计 (Statistics)
- **总观看数**: [N]
- **总时长**: [HH:MM:SS]
- **完播率**: [N]% ([Num] videos)
- **观看分布**:
  - 跳过 (<30s): [N]
  - 短看 (30s-3m): [N]
  - 长看 (>3m): [N]

## 3. 热门 UP 主 (Top Creators)
*(观看次数 > 1 或时长显著)*

| UP 主 | 视频数 | 观看时长 | 完播率 |
| :--- | :--- | :--- | :--- |
| [Name] | [N] | [Time] | [%] |

## 4. 重点兴趣分析 (Key Interests)
1. **[兴趣领域 1]** (例如：萌宠、科技、游戏)
   - **核心视频**: "[Video Name]", "[Video Name]"
   - **偏好描述**: [描述用户在该领域的观看习惯或偏好细节]

2. **[兴趣领域 2]**
   - **核心视频**: ...
   - **偏好描述**: ...

## 5. 重点视频 (Top Videos)
*(观看时长前 10 或 具有代表性的视频)*
1. **[Title]** ([Duration])
2. ...
```
