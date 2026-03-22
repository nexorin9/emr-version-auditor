# EMR Version Control Auditor（病历版本控制审计器）

将病历修改历史建模为 Git 风格的版本树，生成 Diff 视图、Blame 报告、版本图谱，检测异常修改模式（倒填、代写、突击补写），帮助质控科进行病历时间维度合规性审计。

## 核心功能

- **版本图构建**：将病历修改历史构建为有向无环图（DAG），类似 Git 的版本树
- **Diff 引擎**：计算版本间差异，生成 Unified Diff 输出
- **Blame 归因**：将每次修改责任归因到具体操作者
- **异常检测**：
  - 时间倒流（Timestamp Reversal）
  - 突击补写（Rushed Modification）
  - 非工作时间修改（Off-Hours Modification）
  - 大量复制粘贴（Copy-Paste Pattern）
- **LLM 报告生成**：使用大语言模型生成自然语言审计报告

## 支持格式

- CSV 文件
- JSON 文件
- Excel 文件（.xlsx/.xls）

## 安装

```bash
# 克隆仓库
git clone <repository-url>
cd emr-version-auditor

# 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
.\venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

## 快速开始

### 1. 准备数据

创建 CSV 文件，格式如下：

```csv
patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot,parent_version_id
P001,R001,V001,2024-01-15 08:30:00,DR001,张医生,病历内容...,null
P001,R001,V002,2024-01-15 09:00:00,DR001,张医生,病历内容（修改后）...,V001
```

### 2. 运行分析

```bash
# 基本分析
python -m src.cli analyze --input data/sample_emr_versions.csv

# 生成 Markdown 报告
python -m src.cli analyze --input data/sample_emr_versions.csv --output report.md --format markdown

# 生成 JSON 报告
python -m src.cli analyze --input data/sample_emr_versions.csv --output report.json --format json

# 使用 LLM 生成自然语言报告（需配置 API Key）
python -m src.cli analyze --input data/sample_emr_versions.csv --llm --model claude-3-5-sonnet
```

### 3. 查看版本图

```bash
# 生成 ASCII 版本图
python -m src.cli graph --input data/sample_emr_versions.csv

# 生成 Mermaid 语法版本图
python -m src.cli graph --input data/sample_emr_versions.csv --format mermaid

# 生成 HTML 交互式版本图
python -m src.cli graph --input data/sample_emr_versions.csv --format html --output graph.html
```

### 4. 查看 Diff

```bash
# 查看两个版本的差异
python -m src.cli diff --input data/sample_emr_versions.csv --from V001 --to V003
```

### 5. 查看 Blame 报告

```bash
# 生成 Blame 报告
python -m src.cli blame --input data/sample_emr_versions.csv
```

## 项目结构

```
emr-version-auditor/
├── src/
│   ├── __init__.py
│   ├── models.py           # 数据模型定义
│   ├── diff_engine.py      # Diff 引擎
│   ├── version_graph.py    # 版本图构建
│   ├── blame.py            # Blame 归因分析
│   ├── cli.py              # 命令行入口
│   ├── llm_reporter.py      # LLM 报告生成
│   ├── loaders/            # 数据加载器
│   │   ├── __init__.py
│   │   ├── csv_loader.py
│   │   ├── json_loader.py
│   │   └── excel_loader.py
│   ├── anomaly_detector/    # 异常检测
│   │   ├── __init__.py
│   │   ├── time_anomalies.py
│   │   └── pattern_anomalies.py
│   ├── visualize/           # 可视化
│   │   ├── __init__.py
│   │   ├── graph.py
│   │   └── diff.py
│   └── reports/             # 报告生成
│       ├── __init__.py
│       ├── markdown_report.py
│       ├── json_report.py
│       └── html_report.py
├── tests/                   # 测试文件
│   ├── test_csv_loader.py
│   ├── test_json_loader.py
│   ├── test_excel_loader.py
│   ├── test_diff_engine.py
│   ├── test_version_graph.py
│   ├── test_time_anomalies.py
│   ├── test_pattern_anomalies.py
│   ├── test_anomaly_detector.py
│   ├── test_blame.py
│   ├── test_graph_visualizer.py
│   ├── test_diff_visualizer.py
│   ├── test_cli.py
│   ├── test_llm_reporter.py
│   ├── test_json_report.py
│   ├── test_html_report.py
│   └── integration/
│       └── test_full_pipeline.py
├── data/                   # 示例数据
├── buymeacoffee.png        # 打赏图片
├── requirements.txt        # 依赖列表
├── .gitignore             # Git 忽略规则
└── README.md              # 本文件
```

## 异常检测类型

| 异常类型 | 说明 | 严重程度 |
|---------|------|---------|
| TimeReversal | 时间戳倒流，后续版本的时间早于前一个版本 | Critical |
| RushModification | 短时间内（默认5分钟）大量修改 | Warning |
| OffHoursModification | 在非工作时间（默认8:00-18:00外）修改 | Warning |
| CopyPaste | 连续版本内容高度相似（默认>95%） | Warning |

## 配置

### 环境变量

```bash
# Anthropic API Key（用于 LLM 报告生成）
ANTHROPIC_API_KEY=your_api_key_here

# 或 OpenAI API Key
OPENAI_API_KEY=your_api_key_here
```

### CLI 参数

- `--input`: 输入数据文件路径
- `--output`: 输出报告路径
- `--format`: 报告格式（markdown/json/html）
- `--llm`: 启用 LLM 报告生成
- `--model`: LLM 模型选择
- `--fast`: 快速模式（跳过 LLM 生成）

## 示例报告

分析完成后，会生成类似以下格式的报告：

### Markdown 报告

```markdown
# 病历版本审计报告

## 摘要
- 患者数量：20
- 总版本数：156
- 检测到异常：12

## 异常详情

### 时间倒流异常（2例）
1. **患者 P003** - 严重程度: Critical
   - 版本 V015 时间早于 V014
   - 涉及作者：王医生

### 非工作时间修改（3例）
...

## Blame 统计
| 作者 | 修改次数 | 添加行数 | 删除行数 |
|------|---------|---------|---------|
| 张医生 | 45 | 1200 | 800 |
...
```

## 常见问题

**Q: 支持哪些数据格式？**
A: 目前支持 CSV、JSON 和 Excel（.xlsx/.xls）格式。

**Q: 如何处理大量数据？**
A: 可使用 `--fast` 模式跳过 LLM 报告生成，或使用 `--parallel` 启用并行处理。

**Q: LLM 报告生成需要 API Key 吗？**
A: 是的，需要配置 Anthropic 或 OpenAI 的 API Key。也可使用 `--no-llm` 跳过此功能。

## 详细使用示例

### 分析特定患者

```bash
# 分析特定患者的病历版本
python -m src.cli analyze --input data/sample_emr_versions.csv --patient P003

# 生成特定患者的详细报告
python -m src.cli analyze --input data/sample_emr_versions.csv --patient P003 --output patient_p003_report.md
```

### 批量分析

```bash
# 分析目录下所有CSV文件
python -m src.cli analyze --input data/

# 生成JSON格式批量报告
python -m src.cli analyze --input data/ --format json --output all_reports.json
```

### 交互式浏览

```bash
# 启动交互式模式
python -m src.cli interactive --input data/sample_emr_versions.csv
```

### 查看特定版本的Diff

```bash
# 查看两个版本间的详细差异
python -m src.cli diff --input data/sample_emr_versions.csv --from V001 --to V003 --format side-by-side

# 查看并高亮异常区域
python -m src.cli diff --input data/sample_emr_versions.csv --from V001 --to V003 --highlight-anomalies
```

### 性能模式

```bash
# 快速模式（跳过LLM生成，适合大数据量）
python -m src.cli analyze --input data/sample_emr_versions.csv --fast

# 指定并行线程数
python -m src.cli analyze --input data/sample_emr_versions.csv --parallel 4
```

## 故障排查指南

### 常见问题

| 问题 | 可能原因 | 解决方案 |
|------|---------|---------|
| `ModuleNotFoundError: No module named 'src'` | 未从正确目录运行 | 在 `emr-version-auditor/` 目录下运行 |
| `ImportError: openpyxl not found` | 缺少Excel支持库 | 运行 `pip install openpyxl` |
| `FileNotFoundError: data/sample_emr_versions.csv` | 数据文件路径错误 | 检查文件是否存在，或使用绝对路径 |
| `API Key error` | LLM API Key未配置或已过期 | 设置正确的环境变量或使用 `--fast` 模式 |
| `MemoryError` on large files | 数据量超过内存限制 | 使用 `--parallel` 分片处理，或先过滤数据 |

### 性能问题

**问题**：处理10000+版本时速度很慢

**解决方案**：
1. 使用 `--fast` 模式跳过LLM生成
2. 使用 `--parallel 4` 启用多线程
3. 分批次处理数据
4. 首次分析后会自动缓存，后续分析会更快

**问题**：HTML报告生成超时

**解决方案**：
1. 减少分析的数据量（使用 `--patient` 过滤）
2. 使用 `--format markdown` 生成文本报告

### 数据格式问题

**问题**：CSV文件解析失败

**解决方案**：
1. 确保CSV文件编码为UTF-8
2. 检查列名是否与要求的格式匹配
3. 确保 timestamp 字段符合 ISO 8601 格式（如 `2024-01-15 08:30:00`）
4. 确保 parent_version_id 为 `null`（小写）或空

**问题**：JSON文件解析失败

**解决方案**：
1. 确保JSON为数组格式 `[]`
2. 每个对象包含必要字段
3. 支持嵌套和平铺两种结构

## 输出报告解读指南

### Markdown报告结构

```
# 病历版本审计报告
├── 摘要              # 总体统计：患者数、版本数、异常数
├── 版本图            # Mermaid语法的版本树
├── 异常分析          # 各类异常的详细列表
│   ├── 时间倒流      # Critical级别，用红色标记
│   ├── 突击补写      # Warning级别，用黄色标记
│   ├── 非工作时间    # Warning级别
│   └── 大量复制粘贴  # Warning级别
├── Blame统计         # 作者活动汇总表
└── 建议              # 基于异常检测的改进建议
```

### JSON报告结构

```json
{
  "summary": {
    "total_patients": 20,
    "total_versions": 90,
    "total_anomalies": 12
  },
  "versions": [...],           // 所有版本记录
  "modifications": [...],      // 版本间的修改记录
  "anomalies": [...],          // 异常列表
  "author_stats": [...],       // 作者统计
  "graph": {...}               // 版本图结构
}
```

### 异常严重程度说明

| 级别 | 含义 | 建议操作 |
|------|------|---------|
| Critical | 严重违规，可能涉及病历伪造 | 立即核查，保留证据 |
| Warning | 需要关注，可能存在问题 | 进一步调查，结合临床判断 |
| Info | 正常操作，仅供参考 | 无需行动 |

### 版本图符号说明

```
● - 版本节点（正常）
◉ - 异常版本节点
│ - 版本连线
├─ - 分支
└─ - 合并
```

## 支持的EMR系统数据格式说明

本工具支持从多种格式导入病历版本数据。

### 1. CSV格式（推荐）

最简单直接的格式，适用于大多数场景。

**必需字段**：
- `patient_id`：患者唯一标识
- `record_id`：病历记录ID
- `version_id`：版本唯一标识
- `timestamp`：版本创建时间（ISO 8601格式）
- `author_id`：操作者ID
- `author_name`：操作者姓名
- `content_snapshot`：病历内容快照
- `parent_version_id`：父版本ID（首个版本填 `null`）

**示例**：
```csv
patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot,parent_version_id
P001,R001,V001,2024-01-15 08:30:00,DR001,张医生,患者主诉：头痛3天...,null
P001,R001,V002,2024-01-15 09:00:00,DR001,张医生,患者主诉：头痛3天，伴恶心...,V001
```

### 2. JSON格式

适用于已有API或数据库导出的场景。

**平铺结构**：
```json
[
  {
    "patient_id": "P001",
    "record_id": "R001",
    "version_id": "V001",
    "timestamp": "2024-01-15T08:30:00",
    "author_id": "DR001",
    "author_name": "张医生",
    "content_snapshot": "患者主诉：头痛3天...",
    "parent_version_id": null
  }
]
```

**嵌套结构**（可选）：
```json
{
  "patient_id": "P001",
  "record_id": "R001",
  "versions": [
    {
      "version_id": "V001",
      "timestamp": "2024-01-15T08:30:00",
      "author": {
        "id": "DR001",
        "name": "张医生"
      },
      "content_snapshot": "患者主诉：头痛3天...",
      "parent_version_id": null
    }
  ]
}
```

### 3. Excel格式

适用于从Excel表格导出的数据。

**支持格式**：`.xlsx`、`.xls`

**要求**：
- 第一个工作表包含数据
- 表头在第一行
- 必需字段与CSV格式相同

**多工作表支持**：
如果Excel文件有多个工作表，会提示选择或默认使用第一个。

### 4. 自定义格式扩展

如需支持其他格式，可继承 `BaseLoader` 类实现自定义加载器：

```python
from src.loaders import BaseLoader

class CustomLoader(BaseLoader):
    def load(self, file_path: str) -> List[VersionRecord]:
        # 实现自定义解析逻辑
        pass
```

## 适用场景

- 等级评审准备（病历时间维度合规性）
- 飞行检查应对
- 医疗质量控制
- 病历书写规范性审计
- 医生操作行为分析

## License

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
