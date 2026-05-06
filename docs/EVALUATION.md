# 评测视频集说明

本文档用于指导本地真实视频评测集的采集、命名、填写和运行。评测视频不纳入 git，只保留清单模板和结果说明。

## 目标

第一版评测集只需要小而稳定，目标是证明规则引擎面对真实视频时有基本区分能力：

- 标准动作应得到较高分。
- 明显错误动作应触发对应问题。
- 错误动作分数不应明显高于标准动作。

## 动作范围

当前只评测 5 个核心动作：

```text
深蹲
硬拉
卧推
引体向上
二头弯举
```

每个动作先准备 2 个视频：1 个标准动作，1 个典型错误动作。第一版共 10 个视频即可。

## 文件结构

```text
data/evaluation/
├── manifest.example.json
├── manifest.json
├── videos/
│   ├── squat_good_01.mp4
│   ├── squat_insufficient_depth_01.mp4
│   └── ...
└── results/
    └── latest_results.csv
```

`manifest.json`、`videos/` 和 `results/` 都是本地文件，已在 `.gitignore` 中忽略。

## 命名建议

使用英文小写和下划线，便于脚本和文档引用：

| 动作 | 标准样本 | 错误样本 |
|---|---|---|
| 深蹲 | `squat_good_01.mp4` | `squat_insufficient_depth_01.mp4` |
| 硬拉 | `deadlift_good_01.mp4` | `deadlift_hip_rise_01.mp4` |
| 卧推 | `bench_good_01.mp4` | `bench_asymmetry_01.mp4` |
| 引体向上 | `pullup_good_01.mp4` | `pullup_incomplete_top_01.mp4` |
| 二头弯举 | `bicep_curl_good_01.mp4` | `bicep_curl_swing_01.mp4` |

## 拍摄要求

- 单人全身入镜，动作关键关节不要被器械、衣物或他人遮挡。
- 固定机位，不要手持追拍。
- 视频尽量控制在 5 到 20 秒。
- 光线充足，避免黑衣黑背景。
- 深蹲、硬拉、二头弯举优先侧面拍摄。
- 卧推优先横向或斜侧拍摄，左右手臂都要可见。
- 引体向上优先正面或斜侧拍摄，肩、肘、手腕都要可见。

## manifest 字段

从示例复制：

```bash
mkdir -p data/evaluation/videos
cp data/evaluation/manifest.example.json data/evaluation/manifest.json
```

每条样本字段含义：

- `id`：样本唯一编号。
- `video_path`：相对于 `manifest.json` 的视频路径。
- `action_type`：动作类型，必须是 5 个核心动作之一。
- `label`：人工标签，例如 `good`、`hip_rise`。
- `expected_min_score`：标准动作的最低期望分。
- `expected_max_score`：错误动作的最高期望分。
- `expected_issue_keywords`：错误动作期望出现的问题关键词。
- `forbidden_issue_keywords`：标准动作不应该出现的问题关键词。
- `notes`：给自己或答辩材料看的备注，脚本不会使用。

## 运行评测

只检查清单格式，不处理视频：

```bash
cd backend
uv run python ../scripts/evaluate_dataset.py --manifest ../data/evaluation/manifest.json --dry-run
```

真正跑评测：

```bash
cd backend
uv run python ../scripts/evaluate_dataset.py --manifest ../data/evaluation/manifest.json
```

输出结果默认写入：

```text
data/evaluation/results/latest_results.csv
```

终端会打印按动作和标签聚合的表格，后续可以直接放进答辩材料。

CSV 中最关键的是 `score`、`checks_passed`、`issues` 和 `metrics`：

- `score` 是规则引擎给出的动作分数。
- `checks_passed` 表示结果是否符合 manifest 中写的人工预期。
- `issues` 是具体扣分原因。
- `metrics` 是触发判断的关键指标数值。
