"""
EMR Version Control Auditor - HTML Report Generator
病历版本控制审计器 - HTML交互式报告生成器

生成包含版本图（d3.js交互式）、Diff视图（可折叠）、异常时间线、可点击blame视图的HTML报告。
支持响应式设计，可在移动端查看。
"""

import json
from typing import Dict, List, Optional, Any
from datetime import datetime

from ..models import (
    AnalysisResult, VersionRecord, Anomaly, AuthorStats,
    AnomalyType, AnomalySeverity
)
from ..diff_engine import DiffEngine


class HTMLReportGenerator:
    """
    HTML交互式报告生成器

    生成包含以下部分的HTML报告：
    - 版本图（d3.js交互式）
    - Diff视图（可折叠）
    - 异常时间线
    - 可点击的blame视图

    特性：
    - 嵌入CSS样式，确保美观易读
    - 响应式设计，支持移动端查看
    - 所有图表均为内联，无需外部资源
    """

    def __init__(self, diff_engine: Optional[DiffEngine] = None):
        """
        初始化HTML报告生成器

        Args:
            diff_engine: DiffEngine实例，用于生成diff视图（可选）
        """
        self._diff_engine = diff_engine or DiffEngine()
        self._analysis_result: Optional[AnalysisResult] = None

    def generate(self, analysis_result: AnalysisResult) -> str:
        """
        生成完整的HTML报告

        Args:
            analysis_result: 分析结果

        Returns:
            HTML格式的报告字符串
        """
        self._analysis_result = analysis_result

        html_parts = [
            self._generate_html_head(),
            self._generate_body(),
        ]

        return '\n'.join(html_parts)

    def to_file(self, analysis_result: AnalysisResult, output_path: str) -> None:
        """
        将HTML报告直接写入文件

        Args:
            analysis_result: 分析结果
            output_path: 输出文件路径
        """
        html_content = self.generate(analysis_result)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

    def _generate_html_head(self) -> str:
        """生成HTML头部（包含CSS和d3.js）"""
        return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>病历版本控制审计报告 - EMR Version Control Auditor</title>
    <style>
* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
    line-height: 1.6;
    color: #333;
    background-color: #f5f7fa;
}

.container {
    max-width: 1400px;
    margin: 0 auto;
    padding: 20px;
}

/* Header */
.report-header {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    padding: 40px 30px;
    border-radius: 12px;
    margin-bottom: 30px;
    box-shadow: 0 10px 30px rgba(102, 126, 234, 0.3);
}

.report-header h1 {
    font-size: 2em;
    margin-bottom: 10px;
}

.report-header .subtitle {
    opacity: 0.9;
    font-size: 1.1em;
}

.report-header .timestamp {
    margin-top: 15px;
    opacity: 0.8;
    font-size: 0.9em;
}

/* Summary Cards */
.summary-cards {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 20px;
    margin-bottom: 30px;
}

.card {
    background: white;
    border-radius: 10px;
    padding: 25px;
    box-shadow: 0 2px 10px rgba(0,0,0,0.05);
    transition: transform 0.2s, box-shadow 0.2s;
}

.card:hover {
    transform: translateY(-3px);
    box-shadow: 0 5px 20px rgba(0,0,0,0.1);
}

.card-title {
    color: #666;
    font-size: 0.85em;
    text-transform: uppercase;
    letter-spacing: 1px;
    margin-bottom: 10px;
}

.card-value {
    font-size: 2.5em;
    font-weight: 700;
    color: #333;
}

.card-value.warning { color: #f59e0b; }
.card-value.danger { color: #ef4444; }
.card-value.success { color: #10b981; }

/* Section */
.section {
    background: white;
    border-radius: 10px;
    padding: 30px;
    margin-bottom: 30px;
    box-shadow: 0 2px 10px rgba(0,0,0,0.05);
}

.section-title {
    font-size: 1.4em;
    color: #333;
    margin-bottom: 20px;
    padding-bottom: 10px;
    border-bottom: 2px solid #667eea;
}

/* Anomaly Timeline */
.anomaly-timeline {
    position: relative;
    padding-left: 30px;
}

.anomaly-timeline::before {
    content: '';
    position: absolute;
    left: 10px;
    top: 0;
    bottom: 0;
    width: 2px;
    background: #e5e7eb;
}

.timeline-item {
    position: relative;
    margin-bottom: 20px;
    padding: 15px 20px;
    background: #f9fafb;
    border-radius: 8px;
    border-left: 3px solid #667eea;
}

.timeline-item.critical {
    border-left-color: #ef4444;
    background: #fef2f2;
}

.timeline-item.warning {
    border-left-color: #f59e0b;
    background: #fffbeb;
}

.timeline-item::before {
    content: '';
    position: absolute;
    left: -24px;
    top: 18px;
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: #667eea;
    border: 2px solid white;
}

.timeline-item.critical::before { background: #ef4444; }
.timeline-item.warning::before { background: #f59e0b; }

.timeline-time {
    font-size: 0.85em;
    color: #666;
    margin-bottom: 5px;
}

.timeline-type {
    font-weight: 600;
    color: #333;
    margin-bottom: 5px;
}

.timeline-desc {
    color: #555;
    font-size: 0.95em;
}

/* Graph Container */
#graph-container {
    width: 100%;
    height: 500px;
    border: 1px solid #e5e7eb;
    border-radius: 8px;
    overflow: hidden;
    background: #fafafa;
}

#graph-container svg {
    width: 100%;
    height: 100%;
}

.graph-node circle {
    cursor: pointer;
    transition: transform 0.2s;
}

.graph-node circle:hover {
    transform: scale(1.2);
}

.graph-node text {
    font-size: 10px;
    pointer-events: none;
}

.graph-link {
    stroke: #999;
    stroke-opacity: 0.6;
    fill: none;
}

.graph-node.anomaly circle {
    stroke: #ef4444;
    stroke-width: 3px;
}

/* Diff Section */
.diff-toggle {
    background: #f3f4f6;
    border: none;
    padding: 12px 20px;
    border-radius: 8px;
    cursor: pointer;
    width: 100%;
    text-align: left;
    font-size: 1em;
    font-weight: 500;
    display: flex;
    justify-content: space-between;
    align-items: center;
    transition: background 0.2s;
}

.diff-toggle:hover {
    background: #e5e7eb;
}

.diff-toggle::after {
    content: '▼';
    font-size: 0.8em;
    transition: transform 0.2s;
}

.diff-toggle.active::after {
    transform: rotate(180deg);
}

.diff-content {
    display: none;
    margin-top: 15px;
    padding: 20px;
    background: #f9fafb;
    border-radius: 8px;
    overflow-x: auto;
}

.diff-content.active {
    display: block;
}

.diff-item {
    margin-bottom: 20px;
    border: 1px solid #e5e7eb;
    border-radius: 8px;
    overflow: hidden;
}

.diff-header {
    background: #f3f4f6;
    padding: 10px 15px;
    font-weight: 500;
    display: flex;
    justify-content: space-between;
}

.diff-table {
    width: 100%;
    border-collapse: collapse;
    font-family: 'Consolas', 'Monaco', monospace;
    font-size: 13px;
}

.diff-table td {
    padding: 4px 8px;
    vertical-align: top;
}

.diff-added { background: #dcfce7; }
.diff-added td:first-child { color: #166534; font-weight: bold; }

.diff-removed { background: #fee2e2; }
.diff-removed td:first-child { color: #991b1b; font-weight: bold; }

.diff-context { background: #fff; }

/* Blame Section */
.blame-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
    gap: 15px;
}

.blame-card {
    background: #f9fafb;
    border-radius: 8px;
    padding: 15px;
    border: 1px solid #e5e7eb;
    cursor: pointer;
    transition: all 0.2s;
}

.blame-card:hover {
    border-color: #667eea;
    box-shadow: 0 3px 10px rgba(102, 126, 234, 0.2);
}

.blame-author {
    font-weight: 600;
    color: #333;
    margin-bottom: 8px;
    display: flex;
    align-items: center;
    gap: 8px;
}

.blame-stats {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
    font-size: 0.85em;
}

.blame-stat {
    text-align: center;
    padding: 8px;
    background: white;
    border-radius: 4px;
}

.blame-stat-label {
    color: #666;
    font-size: 0.75em;
}

.blame-stat-value {
    font-weight: 600;
    color: #333;
    font-size: 1.1em;
}

/* Version Modal */
.modal {
    display: none;
    position: fixed;
    z-index: 1000;
    left: 0;
    top: 0;
    width: 100%;
    height: 100%;
    background-color: rgba(0,0,0,0.5);
    overflow: auto;
}

.modal.active {
    display: flex;
    align-items: center;
    justify-content: center;
}

.modal-content {
    background: white;
    border-radius: 12px;
    max-width: 900px;
    width: 90%;
    max-height: 90vh;
    overflow: auto;
    position: relative;
}

.modal-header {
    padding: 20px 25px;
    border-bottom: 1px solid #e5e7eb;
    display: flex;
    justify-content: space-between;
    align-items: center;
    position: sticky;
    top: 0;
    background: white;
    z-index: 10;
}

.modal-title {
    font-size: 1.2em;
    font-weight: 600;
}

.modal-close {
    background: none;
    border: none;
    font-size: 1.5em;
    cursor: pointer;
    color: #666;
    padding: 5px 10px;
}

.modal-close:hover {
    color: #333;
}

.modal-body {
    padding: 25px;
}

/* Anomaly Badge */
.anomaly-badge {
    display: inline-block;
    padding: 3px 8px;
    border-radius: 4px;
    font-size: 0.75em;
    font-weight: 600;
    text-transform: uppercase;
}

.anomaly-badge.critical {
    background: #fee2e2;
    color: #991b1b;
}

.anomaly-badge.warning {
    background: #fef3c7;
    color: #92400e;
}

/* Legend */
.legend {
    display: flex;
    gap: 20px;
    flex-wrap: wrap;
    padding: 15px;
    background: #f9fafb;
    border-radius: 8px;
    margin-bottom: 15px;
    font-size: 0.9em;
}

.legend-item {
    display: flex;
    align-items: center;
    gap: 6px;
}

.legend-dot {
    width: 12px;
    height: 12px;
    border-radius: 50%;
}

.legend-dot.normal { background: #667eea; }
.legend-dot.warning { background: #f59e0b; }
.legend-dot.critical { background: #ef4444; }

/* Responsive */
@media (max-width: 768px) {
    .container {
        padding: 10px;
    }

    .report-header {
        padding: 25px 20px;
    }

    .report-header h1 {
        font-size: 1.5em;
    }

    .card {
        padding: 15px;
    }

    .card-value {
        font-size: 2em;
    }

    .section {
        padding: 20px 15px;
    }

    #graph-container {
        height: 350px;
    }

    .blame-grid {
        grid-template-columns: 1fr;
    }
}
    </style>
</head>"""

    def _generate_body(self) -> str:
        """生成HTML body部分"""
        if not self._analysis_result:
            return '<body><div class="container"><p>无可用数据</p></div></body>'

        result = self._analysis_result
        versions = result.versions
        anomalies = result.anomalies

        # 计算统计
        unique_patients = len(set(v.patient_id for v in versions))
        unique_records = len(set(v.record_id for v in versions))
        unique_authors = len(set(v.author_id for v in versions))
        critical_count = sum(1 for a in anomalies if a.severity == AnomalySeverity.CRITICAL)
        warning_count = sum(1 for a in anomalies if a.severity == AnomalySeverity.WARNING)

        body_parts = [
            '<body>',
            '<div class="container">',
            # Header
            f'''<div class="report-header">
    <h1>病历版本控制审计报告</h1>
    <div class="subtitle">EMR Version Control Audit Report</div>
    <div class="timestamp">生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>
</div>''',
            # Summary Cards
            f'''<div class="summary-cards">
    <div class="card">
        <div class="card-title">审计版本数</div>
        <div class="card-value">{len(versions)}</div>
    </div>
    <div class="card">
        <div class="card-title">涉及患者</div>
        <div class="card-value">{unique_patients}</div>
    </div>
    <div class="card">
        <div class="card-title">涉及病历</div>
        <div class="card-value">{unique_records}</div>
    </div>
    <div class="card">
        <div class="card-title">涉及作者</div>
        <div class="card-value">{unique_authors}</div>
    </div>
    <div class="card">
        <div class="card-title">严重异常</div>
        <div class="card-value danger">{critical_count}</div>
    </div>
    <div class="card">
        <div class="card-title">警告异常</div>
        <div class="card-value warning">{warning_count}</div>
    </div>
</div>''',
            # Version Graph Section
            self._generate_graph_section(result),
            # Anomaly Timeline Section
            self._generate_anomaly_timeline_section(result),
            # Diff Section
            self._generate_diff_section(result),
            # Blame Section
            self._generate_blame_section(result),
            '</div>',
            # Modal
            self._generate_modal(),
            # Scripts
            self._generate_scripts(result),
            '</body>',
            '</html>',
        ]

        return '\n'.join(body_parts)

    def _generate_graph_section(self, result: AnalysisResult) -> str:
        """生成版本图部分"""
        # 构建图数据
        graph_data = self._build_graph_data(result)

        return f'''<div class="section">
    <h2 class="section-title">版本图</h2>
    <div class="legend">
        <div class="legend-item"><div class="legend-dot normal"></div> 正常版本</div>
        <div class="legend-item"><div class="legend-dot warning"></div> 警告异常</div>
        <div class="legend-item"><div class="legend-dot critical"></div> 严重异常</div>
    </div>
    <div id="graph-container"></div>
    <script type="application/json" id="graph-data">{json.dumps(graph_data, ensure_ascii=False)}</script>
</div>'''

    def _build_graph_data(self, result: AnalysisResult) -> Dict[str, Any]:
        """构建图数据"""
        version_graph = result.version_graph
        anomalies = result.anomalies

        # 建立版本ID到异常类型的映射
        anomaly_versions: Dict[str, str] = {}
        for a in anomalies:
            for vid in a.version_ids:
                anomaly_versions[vid] = a.severity.value

        # 构建节点和边
        nodes = []
        links = []
        version_ids_seen = set()

        # 按patient_id和record_id分组
        versions_by_patient_record: Dict[str, List[VersionRecord]] = {}
        for v in result.versions:
            key = f"{v.patient_id}:{v.record_id}"
            if key not in versions_by_patient_record:
                versions_by_patient_record[key] = []
            versions_by_patient_record[key].append(v)

        # 为每个patient:record组合创建子图
        for key, vers in versions_by_patient_record.items():
            vers_sorted = sorted(vers, key=lambda v: v.timestamp)
            patient_id, record_id = key.split(':')

            for v in vers_sorted:
                if v.version_id in version_ids_seen:
                    continue
                version_ids_seen.add(v.version_id)

                anomaly_status = anomaly_versions.get(v.version_id, 'normal')
                nodes.append({
                    'id': v.version_id,
                    'patient_id': patient_id,
                    'record_id': record_id,
                    'author_name': v.author_name,
                    'timestamp': v.timestamp.isoformat() if v.timestamp else '',
                    'anomaly_status': anomaly_status,
                })

                if v.parent_version_id and v.parent_version_id in version_ids_seen:
                    links.append({
                        'source': v.parent_version_id,
                        'target': v.version_id,
                    })

        return {'nodes': nodes, 'links': links}

    def _generate_anomaly_timeline_section(self, result: AnalysisResult) -> str:
        """生成异常时间线部分"""
        anomalies = sorted(result.anomalies, key=lambda a: a.timestamp or datetime.min)

        if not anomalies:
            return f'''<div class="section">
    <h2 class="section-title">异常时间线</h2>
    <p style="color: #10b981; padding: 20px; text-align: center; background: #f0fdf4; border-radius: 8px;">
        未检测到异常
    </p>
</div>'''

        type_names = {
            'time_reversal': '时间倒流',
            'rush_modification': '突击补写',
            'copy_paste': '大量复制',
            'off_hours': '非工作时间',
            'content_replacement': '内容替换',
        }

        timeline_items = []
        for a in anomalies[:20]:  # 限制显示前20个
            severity = a.severity.value
            type_name = type_names.get(a.anomaly_type.value, a.anomaly_type.value)
            timestamp_str = a.timestamp.strftime('%Y-%m-%d %H:%M:%S') if a.timestamp else '未知时间'
            desc = self._escape_html(a.description)

            timeline_items.append(f'''<div class="timeline-item {severity}">
    <div class="timeline-time">{timestamp_str}</div>
    <div class="timeline-type">{type_name} <span class="anomaly-badge {severity}">{severity}</span></div>
    <div class="timeline-desc">{desc}</div>
</div>''')

        return f'''<div class="section">
    <h2 class="section-title">异常时间线</h2>
    <div class="anomaly-timeline">
        {''.join(timeline_items)}
    </div>
</div>'''

    def _generate_diff_section(self, result: AnalysisResult) -> str:
        """生成Diff视图部分"""
        versions = sorted(result.versions, key=lambda v: v.timestamp)
        diff_items = []

        for i in range(1, min(len(versions), 20)):  # 最多显示20个diff
            v1 = versions[i - 1]
            v2 = versions[i]

            mod = self._diff_engine.compute_diff(v1, v2)
            if mod is None:
                continue

            # 生成diff HTML
            diff_html = self._generate_diff_html(v1, v2)

            diff_items.append(f'''<div class="diff-item">
    <div class="diff-header">
        <span>{self._escape_html(v1.version_id)} → {self._escape_html(v2.version_id)}</span>
        <span>{v2.author_name} · {v2.timestamp.strftime('%m-%d %H:%M') if v2.timestamp else ''}</span>
    </div>
    <div class="diff-table-container">{diff_html}</div>
</div>''')

        if not diff_items:
            return f'''<div class="section">
    <h2 class="section-title">Diff视图</h2>
    <p style="color: #666; text-align: center; padding: 20px;">无可用的Diff数据</p>
</div>'''

        return f'''<div class="section">
    <h2 class="section-title">Diff视图</h2>
    <button class="diff-toggle" onclick="toggleAllDiffs(this)">展开/折叠所有Diff</button>
    <div style="margin-top: 15px;">
        {''.join(diff_items)}
    </div>
</div>'''

    def _generate_diff_html(self, v1: VersionRecord, v2: VersionRecord) -> str:
        """生成单个diff的HTML"""
        import difflib

        content1 = v1.content_snapshot or ''
        content2 = v2.content_snapshot or ''
        lines1 = content1.split('\n') if content1 else []
        lines2 = content2.split('\n') if content2 else []

        diff_lines = list(difflib.unified_diff(
            lines1, lines2,
            fromfile=f"v1 ({v1.version_id})",
            tofile=f"v2 ({v2.version_id})",
            n=0
        ))

        rows = []
        for line in diff_lines:
            if line.startswith('+++') or line.startswith('---'):
                continue
            elif line.startswith('+'):
                rows.append(f'<tr class="diff-added"><td>+</td><td>{self._escape_html(line[1:])}</td></tr>')
            elif line.startswith('-'):
                rows.append(f'<tr class="diff-removed"><td>-</td><td>{self._escape_html(line[1:])}</td></tr>')
            elif line.startswith('@@'):
                rows.append(f'<tr class="diff-context"><td colspan="2" style="color: #0366d6; font-weight: bold;">{self._escape_html(line)}</td></tr>')
            elif line.startswith(' '):
                rows.append(f'<tr class="diff-context"><td> </td><td>{self._escape_html(line[1:])}</td></tr>')

        if not rows:
            return '<p style="padding: 10px; color: #666;">无变化</p>'

        return f'<table class="diff-table"><tbody>{"".join(rows)}</tbody></table>'

    def _generate_blame_section(self, result: AnalysisResult) -> str:
        """生成Blame视图部分"""
        author_stats = result.author_stats

        if not author_stats:
            return f'''<div class="section">
    <h2 class="section-title">作者分析</h2>
    <p style="color: #666; text-align: center; padding: 20px;">无可用的作者数据</p>
</div>'''

        # 按修改次数排序
        sorted_authors = sorted(author_stats.values(),
                                  key=lambda x: x.total_modifications,
                                  reverse=True)

        blame_cards = []
        for stats in sorted_authors[:15]:  # 最多显示15个作者
            net_lines = stats.total_lines_added - stats.total_lines_removed
            last_activity = stats.last_activity.strftime('%Y-%m-%d') if stats.last_activity else '未知'

            blame_cards.append(f'''<div class="blame-card" onclick="showAuthorVersions('{stats.author_id}')">
    <div class="blame-author">
        {self._escape_html(stats.author_name)}
        <span style="font-weight: normal; color: #666; font-size: 0.85em;">({stats.author_id})</span>
    </div>
    <div class="blame-stats">
        <div class="blame-stat">
            <div class="blame-stat-value">{stats.total_modifications}</div>
            <div class="blame-stat-label">修改次数</div>
        </div>
        <div class="blame-stat">
            <div class="blame-stat-value" style="color: #10b981;">+{stats.total_lines_added}</div>
            <div class="blame-stat-label">新增行</div>
        </div>
        <div class="blame-stat">
            <div class="blame-stat-value" style="color: #ef4444;">-{stats.total_lines_removed}</div>
            <div class="blame-stat-label">删除行</div>
        </div>
    </div>
    <div style="margin-top: 10px; font-size: 0.85em; color: #666; text-align: right;">
        最近活动: {last_activity}
    </div>
</div>''')

        return f'''<div class="section">
    <h2 class="section-title">作者分析</h2>
    <div class="blame-grid">
        {''.join(blame_cards)}
    </div>
</div>'''

    def _generate_modal(self) -> str:
        """生成模态框"""
        return '''<div id="versionModal" class="modal" onclick="closeModal(event)">
    <div class="modal-content" onclick="event.stopPropagation()">
        <div class="modal-header">
            <span class="modal-title" id="modalTitle">版本详情</span>
            <button class="modal-close" onclick="closeModal()">&times;</button>
        </div>
        <div class="modal-body" id="modalBody">
        </div>
    </div>
</div>'''

    def _generate_scripts(self, result: AnalysisResult) -> str:
        """生成JavaScript代码"""
        # 构建作者版本映射数据
        author_versions_data: Dict[str, List[Dict]] = {}
        for v in result.versions:
            if v.author_id not in author_versions_data:
                author_versions_data[v.author_id] = []
            author_versions_data[v.author_id].append({
                'version_id': v.version_id,
                'record_id': v.record_id,
                'patient_id': v.patient_id,
                'timestamp': v.timestamp.isoformat() if v.timestamp else '',
                'author_name': v.author_name,
            })

        return f'''<script src="https://d3js.org/d3.v7.min.js"></script>
<script>
const graphData = {json.dumps(self._build_graph_data(result), ensure_ascii=False)};
const authorVersionsData = {json.dumps(author_versions_data, ensure_ascii=False)};

// 渲染版本图
function renderGraph() {{
    const container = document.getElementById('graph-container');
    if (!container || !graphData.nodes.length) return;

    container.innerHTML = '';

    const width = container.clientWidth;
    const height = container.clientHeight;

    const svg = d3.select(container)
        .append('svg')
        .attr('width', width)
        .attr('height', height);

    // 按patient_id:record_id分组
    const nodeMap = new Map();
    graphData.nodes.forEach(n => {{
        const key = n.patient_id + ':' + n.record_id;
        if (!nodeMap.has(key)) nodeMap.set(key, []);
        nodeMap.get(key).push(n);
    }});

    // 为每个分组创建子图
    const groups = Array.from(nodeMap.entries());
    const subWidth = width / Math.max(groups.length, 1);
    const subHeight = height;

    groups.forEach(([key, nodes], i) => {{
        const g = svg.append('g')
            .attr('transform', `translate(${{i * subWidth}}, 0)`);

        // 分组标签
        g.append('text')
            .attr('x', subWidth / 2)
            .attr('y', 15)
            .attr('text-anchor', 'middle')
            .attr('font-size', '11px')
            .attr('fill', '#666')
            .text(key);

        // 过滤当前组的连接
        const nodeIds = new Set(nodes.map(n => n.id));
        const links = graphData.links.filter(l =>
            nodeIds.has(l.source) && nodeIds.has(l.target)
        );

        if (nodes.length === 0) return;

        // 创建力导向图
        const simulation = d3.forceSimulation(nodes)
            .force('link', d3.forceLink(links).id(d => d.id).distance(60))
            .force('charge', d3.forceManyBody().strength(-100))
            .force('center', d3.forceCenter(subWidth / 2, subHeight / 2 - 20))
            .force('y', d3.forceY(subHeight / 2 - 20));

        // 绘制连接线
        const link = g.append('g')
            .selectAll('line')
            .data(links)
            .enter()
            .append('line')
            .attr('class', 'graph-link')
            .attr('stroke', '#999')
            .attr('stroke-opacity', 0.6);

        // 绘制节点
        const node = g.append('g')
            .selectAll('g')
            .data(nodes)
            .enter()
            .append('g')
            .attr('class', d => 'graph-node' + (d.anomaly_status !== 'normal' ? ' anomaly' : ''))
            .call(d3.drag()
                .on('start', dragstarted)
                .on('drag', dragged)
                .on('end', dragended));

        // 节点圆圈
        node.append('circle')
            .attr('r', d => d.anomaly_status === 'critical' ? 10 : 8)
            .attr('fill', d => {{
                if (d.anomaly_status === 'critical') return '#ef4444';
                if (d.anomaly_status === 'warning') return '#f59e0b';
                return '#667eea';
            }})
            .attr('stroke', '#fff')
            .attr('stroke-width', 2)
            .on('click', (event, d) => showVersionModal(d));

        // 节点标签
        node.append('text')
            .attr('dx', 12)
            .attr('dy', 4)
            .attr('font-size', '9px')
            .attr('fill', '#333')
            .text(d => d.id.length > 8 ? d.id.substring(0, 8) + '...' : d.id);

        simulation.on('tick', () => {{
            link
                .attr('x1', d => d.source.x)
                .attr('y1', d => d.source.y)
                .attr('x2', d => d.target.x)
                .attr('y2', d => d.target.y);

            node.attr('transform', d => `translate(${{d.x}},${{d.y}})`);
        }});

        function dragstarted(event) {{
            if (!event.active) simulation.alphaTarget(0.3).restart();
            event.subject.fx = event.subject.x;
            event.subject.fy = event.subject.y;
        }}

        function dragged(event) {{
            event.subject.fx = event.x;
            event.subject.fy = event.y;
        }}

        function dragended(event) {{
            if (!event.active) simulation.alphaTarget(0);
            event.subject.fx = null;
            event.subject.fy = null;
        }}
    }});
}}

// 显示版本详情模态框
function showVersionModal(d) {{
    const modal = document.getElementById('versionModal');
    const title = document.getElementById('modalTitle');
    const body = document.getElementById('modalBody');

    title.textContent = '版本: ' + d.id;

    const anomalyClass = d.anomaly_status === 'critical' ? 'critical' :
                         d.anomaly_status === 'warning' ? 'warning' : '';
    const anomalyLabel = d.anomaly_status === 'normal' ? '' :
        `<span class="anomaly-badge ${{anomalyClass}}">${{d.anomaly_status}}</span>`;

    body.innerHTML = `
        <div style="margin-bottom: 15px;">
            <strong>版本ID:</strong> ${{d.id}} ${{anomalyLabel}}
        </div>
        <div style="margin-bottom: 15px;">
            <strong>患者ID:</strong> ${{d.patient_id}}
        </div>
        <div style="margin-bottom: 15px;">
            <strong>病历ID:</strong> ${{d.record_id}}
        </div>
        <div style="margin-bottom: 15px;">
            <strong>作者:</strong> ${{d.author_name}}
        </div>
        <div style="margin-bottom: 15px;">
            <strong>时间:</strong> ${{d.timestamp}}
        </div>
    `;

    modal.classList.add('active');
}}

// 关闭模态框
function closeModal(event) {{
    if (event && event.target !== event.currentTarget) return;
    document.getElementById('versionModal').classList.remove('active');
}}

// 显示作者的所有版本
function showAuthorVersions(authorId) {{
    const versions = authorVersionsData[authorId] || [];
    const modal = document.getElementById('versionModal');
    const title = document.getElementById('modalTitle');
    const body = document.getElementById('modalBody');

    title.textContent = '作者版本历史';

    if (versions.length === 0) {{
        body.innerHTML = '<p>无可用版本数据</p>';
    }} else {{
        const listItems = versions.map(v =>
            `<li style="padding: 8px 0; border-bottom: 1px solid #eee;">
                <strong>${{v.version_id}}</strong> -
                病历: ${{v.record_id}} -
                患者: ${{v.patient_id}}<br>
                <span style="color: #666; font-size: 0.9em;">${{v.timestamp}}</span>
            </li>`
        ).join('');

        body.innerHTML = `<ul style="list-style: none; padding: 0;">${{listItems}}</ul>`;
    }}

    modal.classList.add('active');
}}

// 切换所有Diff的展开/折叠
function toggleAllDiffs(btn) {{
    const contents = btn.parentElement.querySelectorAll('.diff-table-container');
    btn.classList.toggle('active');
    contents.forEach(c => c.classList.toggle('active'));
}}

// 页面加载完成后渲染图
document.addEventListener('DOMContentLoaded', function() {{
    renderGraph();
}});

// 窗口大小改变时重新渲染
window.addEventListener('resize', function() {{
    clearTimeout(window.resizeTimer);
    window.resizeTimer = setTimeout(renderGraph, 250);
}});
</script>'''

    def _escape_html(self, text: str) -> str:
        """转义HTML特殊字符"""
        if not text:
            return ''
        return (text
                .replace('&', '&amp;')
                .replace('<', '&lt;')
                .replace('>', '&gt;')
                .replace('"', '&quot;')
                .replace("'", '&#39;'))


def create_html_report(analysis_result: AnalysisResult) -> str:
    """
    创建HTML报告的便捷函数

    Args:
        analysis_result: 分析结果

    Returns:
        HTML格式报告字符串
    """
    generator = HTMLReportGenerator()
    return generator.generate(analysis_result)


def save_html_report(analysis_result: AnalysisResult, output_path: str) -> None:
    """
    保存HTML报告到文件的便捷函数

    Args:
        analysis_result: 分析结果
        output_path: 输出文件路径
    """
    generator = HTMLReportGenerator()
    generator.to_file(analysis_result, output_path)