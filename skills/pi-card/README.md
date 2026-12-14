# `pi-card` — 课题组研究脉络与模式建卡 Skill

面向科研人员的前沿课题组（PI）长期追踪建卡工具：把**机器核验账本**（`论文台账.csv`、`raw/` 或 `works.csv`、`sources/`）与**人类阅读层**（单组 `简报.md`、跨组 `跨组热点矩阵.md`、长篇叙事 `全局认知综述.md`）物理分离，自带 OpenAlex/Crossref 批量核验脚本与可读性门禁脚本，原生兼容中英双目录布局。

## 目录结构

```text
skills/pi-card/
├── SKILL.md                           # 主运行手册（v3.1 双布局与三类阅读文体）
├── README.md                          # 本说明
├── CHANGELOG.md                       # 实战迭代记录
├── distribution.json                  # 分发清单
├── templates/
│   ├── dossier.md                     # 单组 2 分钟速查简报模板
│   ├── works.csv                      # 10 列全核验 DOI 台账表头
│   ├── matrix.md                      # 跨组一页横向对比矩阵模板
│   └── overview.md                    # 全局认知综述模板（叙事散文 + Mermaid + 五类提示框）
├── references/
│   ├── readability-spec.md            # 双层分离、散文/列表分档预算、黑话黑名单与 GFM 提示框
│   └── verification-playbook.md       # OpenAlex 消歧、Crossref 批处理、双布局输出与 Zotero 对账
└── scripts/
    ├── fetch_group_works.py           # OpenAlex 语料清洗 + Crossref 批量 DOI 核验（支持 --layout auto|zh|en）
    └── lint_dossier.py                # 中英双布局人类可读性、GFM 提示框与 DOI 一致性检查
```

## 快速命令示例（v3.1）

```powershell
# 在技能目录运行，示例使用相对路径。按实际研究对象替换示例参数。
# 1. 拉取并去同名清洗某位 PI 的 OpenAlex 语料（自动 ORCID 合并分身、收录会议论文、过滤预印本与机构镜像）
python scripts/fetch_group_works.py discover `
  --seed-dois "10.1021/acsnano.7b02756,10.1073/pnas.2115703118" `
  --author-names "Menghao Wu" `
  --inst-keywords "huazhong university of science and technology" `
  --focus-keywords "ferroelectric,sliding,altermagnet" `
  --year-from 2017 --year-to 2026 `
  --out wu_corpus.json

# 2. 按 references/verification-playbook.md 筛选候选，保存为 candidates.json 数组。
# 每项包含 doi、work_type、topic_tag、playbook_tag 和 relevance_to_me。
# 对精选候选清单做 Crossref+OpenAlex 双重核验（在 02_课题组/ 下自动写 论文台账.csv + raw/，英文仓库自动写 works.csv + sources/）
python scripts/fetch_group_works.py verify `
  --candidates candidates.json `
  --corpus wu_corpus.json `
  --author-names "Menghao Wu" `
  --inst-keywords "huazhong university of science and technology" `
  --pi-label "吴梦昊 / Menghao Wu" `
  --institution "华中科技大学物理学院" `
  --out-dir "./02_课题组/华科_吴梦昊"

# 3a. 单组/单文件验收（支持并行建卡，兼容 简报.md / dossier.md / 跨组热点矩阵.md / 全局认知综述.md）
python scripts/lint_dossier.py "./02_课题组/华科_吴梦昊/简报.md"

# 3b. 全库验收阅读层可读性与 DOI 一致性（同时兼容 02_课题组 与 research-groups）
python scripts/lint_dossier.py --groups-root "./02_课题组"
```
