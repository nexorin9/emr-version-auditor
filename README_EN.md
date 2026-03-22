# EMR Version Control Auditor

Models EMR (Electronic Medical Record) modification history as a Git-style version tree, generates Diff views, Blame reports, and version graphs, detects anomalous modification patterns (timestamp reversal, proxy writing, rushed completion), and assists the quality control department in conducting time-dimension compliance audits of medical records.

## Core Features

- **Version Graph Construction**: Builds the EMR modification history as a Directed Acyclic Graph (DAG), similar to Git's version tree
- **Diff Engine**: Calculates differences between versions and generates Unified Diff output
- **Blame Attribution**: Attributes each modification to the specific operator
- **Anomaly Detection**:
  - Timestamp Reversal
  - Rushed Modification
  - Off-Hours Modification
  - Copy-Paste Pattern
- **LLM Report Generation**: Uses large language models to generate natural language audit reports

## Supported Formats

- CSV files
- JSON files
- Excel files (.xlsx/.xls)

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd emr-version-auditor

# Create a virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
.\venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
```

## Quick Start

### 1. Prepare Data

Create a CSV file with the following format:

```csv
patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot,parent_version_id
P001,R001,V001,2024-01-15 08:30:00,DR001,Zhang Doctor,Medical record content...,null
P001,R001,V002,2024-01-15 09:00:00,DR001,Zhang Doctor,Medical record content (modified)...,V001
```

### 2. Run Analysis

```bash
# Basic analysis
python -m src.cli analyze --input data/sample_emr_versions.csv

# Generate Markdown report
python -m src.cli analyze --input data/sample_emr_versions.csv --output report.md --format markdown

# Generate JSON report
python -m src.cli analyze --input data/sample_emr_versions.csv --output report.json --format json

# Use LLM to generate natural language report (requires API Key configuration)
python -m src.cli analyze --input data/sample_emr_versions.csv --llm --model claude-3-5-sonnet
```

### 3. View Version Graph

```bash
# Generate ASCII version graph
python -m src.cli graph --input data/sample_emr_versions.csv

# Generate Mermaid syntax version graph
python -m src.cli graph --input data/sample_emr_versions.csv --format mermaid

# Generate HTML interactive version graph
python -m src.cli graph --input data/sample_emr_versions.csv --format html --output graph.html
```

### 4. View Diff

```bash
# View differences between two versions
python -m src.cli diff --input data/sample_emr_versions.csv --from V001 --to V003
```

### 5. View Blame Report

```bash
# Generate Blame report
python -m src.cli blame --input data/sample_emr_versions.csv
```

## Project Structure

```
emr-version-auditor/
├── src/
│   ├── __init__.py
│   ├── models.py           # Data model definitions
│   ├── diff_engine.py      # Diff engine
│   ├── version_graph.py    # Version graph construction
│   ├── blame.py            # Blame attribution analysis
│   ├── cli.py              # Command-line entry point
│   ├── llm_reporter.py     # LLM report generation
│   ├── loaders/            # Data loaders
│   │   ├── __init__.py
│   │   ├── csv_loader.py
│   │   ├── json_loader.py
│   │   └── excel_loader.py
│   ├── anomaly_detector/   # Anomaly detection
│   │   ├── __init__.py
│   │   ├── time_anomalies.py
│   │   └── pattern_anomalies.py
│   ├── visualize/         # Visualization
│   │   ├── __init__.py
│   │   ├── graph.py
│   │   └── diff.py
│   └── reports/            # Report generation
│       ├── __init__.py
│       ├── markdown_report.py
│       ├── json_report.py
│       └── html_report.py
├── tests/                  # Test files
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
├── data/                   # Sample data
├── buymeacoffee.png        # Donation image
├── requirements.txt        # Dependency list
├── .gitignore              # Git ignore rules
└── README.md               # This file
```

## Anomaly Detection Types

| Anomaly Type | Description | Severity |
|-------------|-------------|----------|
| TimeReversal | Timestamp reversal - a later version has an earlier timestamp than its predecessor | Critical |
| RushModification | Large modifications within a short time (default 5 minutes) | Warning |
| OffHoursModification | Modifications outside working hours (default 8:00-18:00) | Warning |
| CopyPaste | Highly similar content across consecutive versions (default >95%) | Warning |

## Configuration

### Environment Variables

```bash
# Anthropic API Key (for LLM report generation)
ANTHROPIC_API_KEY=your_api_key_here

# Or OpenAI API Key
OPENAI_API_KEY=your_api_key_here
```

### CLI Parameters

- `--input`: Input data file path
- `--output`: Output report path
- `--format`: Report format (markdown/json/html)
- `--llm`: Enable LLM report generation
- `--model`: LLM model selection
- `--fast`: Fast mode (skip LLM generation)

## Sample Reports

After analysis, reports in the following format will be generated:

### Markdown Report

```markdown
# EMR Version Audit Report

## Summary
- Number of patients: 20
- Total versions: 156
- Anomalies detected: 12

## Anomaly Details

### Timestamp Reversal Anomalies (2 cases)
1. **Patient P003** - Severity: Critical
   - Version V015 timestamp is earlier than V014
   - Author involved: Dr. Wang

### Off-Hours Modifications (3 cases)
...

## Blame Statistics
| Author | Modifications | Lines Added | Lines Deleted |
|--------|--------------|-------------|---------------|
| Dr. Zhang | 45 | 1200 | 800 |
...
```

## FAQ

**Q: What data formats are supported?**
A: Currently supports CSV, JSON, and Excel (.xlsx/.xls) formats.

**Q: How to handle large data volumes?**
A: Use `--fast` mode to skip LLM report generation, or use `--parallel` to enable parallel processing.

**Q: Is an API Key required for LLM report generation?**
A: Yes, you need to configure an Anthropic or OpenAI API Key. You can also use `--no-llm` to skip this feature.

## Detailed Usage Examples

### Analyze Specific Patient

```bash
# Analyze medical record versions for a specific patient
python -m src.cli analyze --input data/sample_emr_versions.csv --patient P003

# Generate detailed report for a specific patient
python -m src.cli analyze --input data/sample_emr_versions.csv --patient P003 --output patient_p003_report.md
```

### Batch Analysis

```bash
# Analyze all CSV files in the directory
python -m src.cli analyze --input data/

# Generate JSON format batch report
python -m src.cli analyze --input data/ --format json --output all_reports.json
```

### Interactive Browsing

```bash
# Start interactive mode
python -m src.cli interactive --input data/sample_emr_versions.csv
```

### View Diff for Specific Versions

```bash
# View detailed differences between two versions
python -m src.cli diff --input data/sample_emr_versions.csv --from V001 --to V003 --format side-by-side

# View and highlight anomaly regions
python -m src.cli diff --input data/sample_emr_versions.csv --from V001 --to V003 --highlight-anomalies
```

### Performance Mode

```bash
# Fast mode (skip LLM generation, suitable for large data volumes)
python -m src.cli analyze --input data/sample_emr_versions.csv --fast

# Specify number of parallel threads
python -m src.cli analyze --input data/sample_emr_versions.csv --parallel 4
```

## Troubleshooting Guide

### Common Issues

| Issue | Possible Cause | Solution |
|-------|---------------|----------|
| `ModuleNotFoundError: No module named 'src'` | Not running from the correct directory | Run from the `emr-version-auditor/` directory |
| `ImportError: openpyxl not found` | Missing Excel support library | Run `pip install openpyxl` |
| `FileNotFoundError: data/sample_emr_versions.csv` | Incorrect data file path | Check if the file exists, or use an absolute path |
| `API Key error` | LLM API Key not configured or expired | Set the correct environment variable or use `--fast` mode |
| `MemoryError` on large files | Data volume exceeds memory limit | Use `--parallel` for sharded processing, or filter data first |

### Performance Issues

**Issue**: Very slow when processing 10000+ versions

**Solutions**:
1. Use `--fast` mode to skip LLM generation
2. Use `--parallel 4` to enable multi-threading
3. Process data in batches
4. Automatic caching after first analysis makes subsequent analysis faster

**Issue**: HTML report generation timeout

**Solutions**:
1. Reduce the data volume for analysis (use `--patient` filter)
2. Use `--format markdown` to generate text reports

### Data Format Issues

**Issue**: CSV file parsing fails

**Solutions**:
1. Ensure the CSV file is encoded in UTF-8
2. Check if column names match the required format
3. Ensure the timestamp field conforms to ISO 8601 format (e.g., `2024-01-15 08:30:00`)
4. Ensure parent_version_id is `null` (lowercase) or empty

**Issue**: JSON file parsing fails

**Solutions**:
1. Ensure JSON is in array format `[]`
2. Each object contains required fields
3. Both nested and flat structures are supported

## Output Report Interpretation Guide

### Markdown Report Structure

```
# EMR Version Audit Report
├── Summary               # Overall statistics: patient count, version count, anomaly count
├── Version Graph         # Version tree in Mermaid syntax
├── Anomaly Analysis      # Detailed list of various anomaly types
│   ├── Timestamp Reversal    # Critical level, marked in red
│   ├── Rush Modification      # Warning level, marked in yellow
│   ├── Off-Hours Modification # Warning level
│   └── Copy-Paste             # Warning level
├── Blame Statistics      # Author activity summary table
└── Recommendations       # Improvement suggestions based on anomaly detection
```

### JSON Report Structure

```json
{
  "summary": {
    "total_patients": 20,
    "total_versions": 90,
    "total_anomalies": 12
  },
  "versions": [...],           // All version records
  "modifications": [...],      // Modification records between versions
  "anomalies": [...],          // Anomaly list
  "author_stats": [...],       // Author statistics
  "graph": {...}               // Version graph structure
}
```

### Anomaly Severity Levels

| Level | Meaning | Recommended Action |
|-------|---------|-------------------|
| Critical | Serious violation, possibly involving medical record forgery | Immediate investigation, preserve evidence |
| Warning | Requires attention, possible issues | Further investigation, combined with clinical judgment |
| Info | Normal operation, for reference only | No action required |

### Version Graph Symbol Legend

```
● - Version node (normal)
◉ - Anomaly version node
│ - Version connection line
├─ - Branch
└─ - Merge
```

## Supported EMR System Data Format Documentation

This tool supports importing EMR version data from multiple formats.

### 1. CSV Format (Recommended)

The simplest and most straightforward format, suitable for most scenarios.

**Required fields**:
- `patient_id`: Patient unique identifier
- `record_id`: Medical record ID
- `version_id`: Version unique identifier
- `timestamp`: Version creation time (ISO 8601 format)
- `author_id`: Operator ID
- `author_name`: Operator name
- `content_snapshot`: Medical record content snapshot
- `parent_version_id`: Parent version ID (use `null` for the first version)

**Example**:
```csv
patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot,parent_version_id
P001,R001,V001,2024-01-15 08:30:00,DR001,Zhang Doctor,Patient complaint: headache for 3 days...,null
P001,R001,V002,2024-01-15 09:00:00,DR001,Zhang Doctor,Patient complaint: headache for 3 days, with nausea...,V001
```

### 2. JSON Format

Suitable for scenarios with existing API or database exports.

**Flat structure**:
```json
[
  {
    "patient_id": "P001",
    "record_id": "R001",
    "version_id": "V001",
    "timestamp": "2024-01-15T08:30:00",
    "author_id": "DR001",
    "author_name": "Zhang Doctor",
    "content_snapshot": "Patient complaint: headache for 3 days...",
    "parent_version_id": null
  }
]
```

**Nested structure** (optional):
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
        "name": "Zhang Doctor"
      },
      "content_snapshot": "Patient complaint: headache for 3 days...",
      "parent_version_id": null
    }
  ]
}
```

### 3. Excel Format

Suitable for data exported from Excel spreadsheets.

**Supported formats**: `.xlsx`, `.xls`

**Requirements**:
- First worksheet contains data
- Header is in the first row
- Required fields are the same as CSV format

**Multiple worksheet support**:
If the Excel file has multiple worksheets, you will be prompted to select or the first one will be used by default.

### 4. Custom Format Extension

To support other formats, you can implement a custom loader by inheriting from the `BaseLoader` class:

```python
from src.loaders import BaseLoader

class CustomLoader(BaseLoader):
    def load(self, file_path: str) -> List[VersionRecord]:
        # Implement custom parsing logic
        pass
```

## Use Cases

- Hospital accreditation preparation (medical record time-dimension compliance)
-应对飞行检查 (Responding to unannounced inspections)
- Medical quality control
- Medical record writing compliance auditing
- Doctor operation behavior analysis

## License

MIT License
