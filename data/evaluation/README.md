# Evaluation Dataset

此目录用于本地小型评测数据集，用来验证规则引擎在真实视频样本上的表现。

当前评测集聚焦 6 个核心动作：

```text
深蹲、硬拉、卧推、俯卧撑、引体向上、二头弯举
```

推荐结构：

```text
data/evaluation/
├── manifest.json              # 本地真实评测清单，默认不纳入 git
├── manifest.example.json      # 示例清单，纳入 git
├── videos/                    # 本地视频样本，默认不纳入 git
│   ├── squat_good_01.mp4
│   └── squat_insufficient_depth_01.mp4
└── results/                   # 批量评测输出，默认不纳入 git
```

第一次使用时复制示例清单：

```bash
cp data/evaluation/manifest.example.json data/evaluation/manifest.json
```

运行方式：

```bash
cd backend
uv run python ../scripts/evaluate_dataset.py --manifest ../data/evaluation/manifest.json
```

只检查清单格式，不处理视频：

```bash
cd backend
uv run python ../scripts/evaluate_dataset.py --manifest ../data/evaluation/manifest.example.json --dry-run
```

`manifest.json` 的每个样本需要写明：

- `id`：样本唯一编号
- `video_path`：相对于 manifest 文件所在目录的视频路径，也可以是绝对路径
- `action_type`：传给规则引擎的动作类型，如 `深蹲`、`硬拉`
- `label`：人为标注类别，如 `good`、`insufficient_depth`
- `expected_min_score`：可选，期望最低分
- `expected_max_score`：可选，期望最高分，用于错误动作样本
- `expected_issue_keywords`：可选，期望命中的错误关键词
- `forbidden_issue_keywords`：可选，不应该出现的错误关键词

更详细的视频采集和命名规范见 [docs/EVALUATION.md](../../docs/EVALUATION.md)。
