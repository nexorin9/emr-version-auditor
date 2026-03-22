# 示例数据说明

## 文件说明

- `sample_emr_versions.csv` - 病历版本历史示例数据集

## CSV 格式

| 字段 | 说明 |
|------|------|
| patient_id | 患者ID |
| record_id | 病历记录ID |
| version_id | 版本ID |
| timestamp | 版本时间戳（ISO 8601格式） |
| author_id | 操作者ID |
| author_name | 操作者姓名 |
| content_snapshot | 病历内容快照 |
| parent_version_id | 父版本ID（用于构建版本树） |

## 数据集概况

- **患者数量**：20名
- **病历记录**：20条（每名患者1条）
- **版本总数**：约90个版本（每条记录3-9个版本）

## 包含的异常模式

### 1. 时间倒流（2例）
- **P003**：v3时间戳(15:00)早于v2(16:00)
- **P006**：v6时间戳(09:15)早于v5(08:00次日)

### 2. 突击补写（2例）
- **P002**：在5分钟内连续创建5个版本（14:00-14:15）
- **P010**：在25分钟内连续创建6个版本（10:30-10:55），每次仅添加少量内容

### 3. 非工作时间修改（3例）
- **P004**：23:30 和 02:00 修改（夜间）
- **P007**：02:30 修改（凌晨）

### 4. 大量复制粘贴（2例）
- **P002**：连续5个版本内容高度相似，仅做小幅增量修改
- **P010**：连续6个版本内容几乎相同，每次仅增加一句话

## 正常修改模式

其余病历记录（P001、P003部分、P004部分、P005-P009、P011-P020）呈现正常修改模式：
- 时间递增
- 合理的时间间隔（数小时至数天）
- 内容变化量与时间间隔成正比

## 用途

此数据集用于：
1. 测试病历版本控制审计器的异常检测功能
2. 演示版本图构建和可视化
3. 验证Diff引擎和Blame分析功能
4. CLI工具完整流程测试

## 使用方法

```bash
# 分析示例数据
python -m emr_version_auditor analyze --input data/sample_emr_versions.csv

# 生成Markdown报告
python -m emr_version_auditor analyze --input data/sample_emr_versions.csv --format markdown --output report.md

# 生成JSON报告
python -m emr_version_auditor analyze --input data/sample_emr_versions.csv --format json --output report.json

# 查看版本图
python -m emr_version_auditor graph --input data/sample_emr_versions.csv --patient P002
```
