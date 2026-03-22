"""
EMR Version Control Auditor - Markdown Report Generator
病历版本控制审计器 - Markdown报告生成器

生成完整的Markdown格式审计报告，包含摘要、异常分析、blame归因和版本图。
支持嵌入LLM生成的叙事内容。
"""

from typing import Dict, List, Optional, Any
from datetime import datetime

from ..models import (
    AnalysisResult, VersionRecord, Anomaly, AuthorStats,
    AnomalyType, AnomalySeverity
)
from ..llm_reporter import LLMReporter
from ..visualize.graph import GraphVisualizer


class MarkdownReportGenerator:
    """
    Markdown报告生成器

    生成完整的Markdown格式审计报告，包含：
    - 摘要章节
    - 异常分析章节
    - Blame归因章节
    - 版本图章节（含Mermaid图）
    - LLM生成的叙事内容
    """

    def __init__(self, llm_reporter: Optional[LLMReporter] = None):
        """
        初始化Markdown报告生成器

        Args:
            llm_reporter: LLMReporter实例，用于生成叙事内容（可选）
        """
        self._llm_reporter = llm_reporter
        self._analysis_result: Optional[AnalysisResult] = None
        self._graph_visualizer: Optional[GraphVisualizer] = None

    def generate_full_report(
        self,
        analysis_result: AnalysisResult,
        include_llm_narrative: bool = True,
        include_graph: bool = True,
        include_blame: bool = True
    ) -> str:
        """
        生成完整报告

        Args:
            analysis_result: 分析结果
            include_llm_narrative: 是否包含LLM生成的叙事内容
            include_graph: 是否包含版本图章节
            include_blame: 是否包含blame归因章节

        Returns:
            完整的Markdown格式报告字符串
        """
        self._analysis_result = analysis_result

        sections: List[str] = []

        # 标题
        sections.append(self._generate_title())

        # 摘要章节
        sections.append(self.generate_summary_section())

        # LLM叙事内容
        if include_llm_narrative and self._llm_reporter:
            sections.append(self._generate_llm_section())

        # 异常分析章节
        sections.append(self.generate_anomaly_section())

        # Blame归因章节
        if include_blame:
            sections.append(self.generate_blame_section())

        # 版本图章节
        if include_graph:
            sections.append(self.generate_graph_section())

        # 页脚
        sections.append(self._generate_footer())

        return "\n\n".join(sections)

    def generate_summary_section(self) -> str:
        """
        生成摘要章节

        Returns:
            摘要章节的Markdown字符串
        """
        if not self._analysis_result:
            return "## 一、审计概览\n\n*无可用数据*"

        result = self._analysis_result
        versions = result.versions
        anomalies = result.anomalies

        # 基本统计
        unique_patients = len(set(v.patient_id for v in versions))
        unique_records = len(set(v.record_id for v in versions))
        unique_authors = len(set(v.author_id for v in versions))

        # 异常统计
        critical_count = sum(1 for a in anomalies if a.severity == AnomalySeverity.CRITICAL)
        warning_count = sum(1 for a in anomalies if a.severity == AnomalySeverity.WARNING)
        anomaly_by_type = result.get_anomaly_count_by_type()

        lines = [
            "## 一、审计概览",
            "",
            f"本报告针对 **{unique_patients}** 位患者的 **{unique_records}** 份病历进行了版本控制审计，",
            f"共分析了 **{len(versions)}** 个病历版本，旨在发现病历修改过程中的异常模式，",
            "为质控科提供时间维度合规性审计依据。",
            "",
            "### 1.1 数据统计",
            "",
            "| 指标 | 数值 |",
            "|------|------|",
            f"| 审计版本数 | {len(versions)} |",
            f"| 涉及患者数 | {unique_patients} |",
            f"| 涉及病历数 | {unique_records} |",
            f"| 涉及作者数 | {unique_authors} |",
            "",
            "### 1.2 异常统计",
            "",
            f"本次审计共发现异常 **{len(anomalies)}** 处：",
            "",
            f"- **严重异常(CRITICAL)**: {critical_count} 例",
            f"- **警告异常(WARNING)**: {warning_count} 例",
            "",
        ]

        # 异常类型分布
        if anomaly_by_type:
            lines.append("#### 异常类型分布")
            lines.append("")
            lines.append("| 异常类型 | 数量 |")
            lines.append("|----------|------|")

            type_names = {
                "time_reversal": "时间倒流",
                "rush_modification": "突击补写",
                "copy_paste": "大量复制",
                "off_hours": "非工作时间修改",
                "content_replacement": "内容替换",
            }
            for atype, count in sorted(anomaly_by_type.items(), key=lambda x: x[1], reverse=True):
                type_name = type_names.get(atype, atype)
                lines.append(f"| {type_name} | {count} |")
            lines.append("")

        # 整体结论
        lines.extend([
            "### 1.3 审计结论",
            "",
        ])

        if critical_count > 0:
            lines.append(f"> ⚠️ **严重警告**: 本次审计发现 **{critical_count}** 例严重异常，需要立即关注和处理。")
        elif warning_count > 0:
            lines.append(f"> 💡 **建议关注**: 本次审计发现 **{warning_count}** 例警告级别异常，建议进一步核查。")
        else:
            lines.append(f"> ✅ **审计通过**: 本次审计未发现明显异常，病历版本修改记录基本正常。")

        return "\n".join(lines)

    def generate_anomaly_section(self) -> str:
        """
        生成异常分析章节

        Returns:
            异常分析章节的Markdown字符串
        """
        if not self._analysis_result:
            return "## 二、异常分析详情\n\n*无可用数据*"

        result = self._analysis_result
        anomalies = result.anomalies

        lines = [
            "## 二、异常分析详情",
            "",
        ]

        if not anomalies:
            lines.append("*本次审计未发现异常*")
            return "\n".join(lines)

        # 按类型分组
        time_anomalies = [a for a in anomalies if a.anomaly_type == AnomalyType.TIME_REVERSAL]
        rush_anomalies = [a for a in anomalies if a.anomaly_type == AnomalyType.RUSH_MODIFICATION]
        off_hours_anomalies = [a for a in anomalies if a.anomaly_type == AnomalyType.OFF_HOURS]
        copy_anomalies = [a for a in anomalies if a.anomaly_type == AnomalyType.COPY_PASTE]
        replacement_anomalies = [a for a in anomalies if a.anomaly_type == AnomalyType.CONTENT_REPLACEMENT]

        # 时间倒流异常
        if time_anomalies:
            lines.extend([
                "### 2.1 时间倒流异常",
                "",
                f"检测到 **{len(time_anomalies)}** 例时间倒流异常，这违反了病历书写的时间逻辑。",
                "",
                "| 版本ID | 严重程度 | 发现时间 | 描述 |",
                "|--------|----------|----------|------|",
            ])
            for a in time_anomalies[:10]:
                severity_icon = "🔴" if a.severity == AnomalySeverity.CRITICAL else "🟡"
                ts = a.timestamp.strftime('%Y-%m-%d %H:%M:%S') if a.timestamp else "未知"
                lines.append(f"| {a.version_ids[0] if a.version_ids else 'N/A'} | {severity_icon} {a.severity.value} | {ts} | {a.description[:50]}... |")
            lines.append("")

        # 突击补写异常
        if rush_anomalies:
            lines.extend([
                "### 2.2 突击补写异常",
                "",
                f"检测到 **{len(rush_anomalies)}** 例突击补写异常，短时间内发生了大量修改。",
                "",
                "| 版本ID | 严重程度 | 时间窗口(分钟) | 修改次数 | 变化行数 |",
                "|--------|----------|----------------|----------|----------|",
            ])
            for a in rush_anomalies[:10]:
                severity_icon = "🔴" if a.severity == AnomalySeverity.CRITICAL else "🟡"
                time_window = a.details.get('time_window_minutes', 'N/A')
                mod_count = a.details.get('modifications_count', 'N/A')
                lines_changed = a.details.get('lines_changed', 'N/A')
                lines.append(f"| {a.version_ids[0] if a.version_ids else 'N/A'} | {severity_icon} {a.severity.value} | {time_window} | {mod_count} | {lines_changed} |")
            lines.append("")

        # 非工作时间异常
        if off_hours_anomalies:
            lines.extend([
                "### 2.3 非工作时间修改异常",
                "",
                f"检测到 **{len(off_hours_anomalies)}** 例非工作时间修改异常。",
                "",
                "| 版本ID | 修改时间 | 工作时间 |",
                "|--------|----------|----------|",
            ])
            for a in off_hours_anomalies[:10]:
                hour = a.details.get('modification_hour', 'N/A')
                work_start = a.details.get('work_start', 8)
                work_end = a.details.get('work_end', 18)
                lines.append(f"| {a.version_ids[0] if a.version_ids else 'N/A'} | {hour}:00 | {work_start}:00-{work_end}:00 |")
            lines.append("")

        # 大量复制异常
        if copy_anomalies:
            lines.extend([
                "### 2.4 大量复制异常",
                "",
                f"检测到 **{len(copy_anomalies)}** 例大量复制异常，高度相似的连续版本。",
                "",
                "| 版本ID | 相似度 | 涉及版本数 |",
                "|--------|--------|------------|",
            ])
            for a in copy_anomalies[:10]:
                similarity = a.details.get('similarity', 0)
                versions_count = a.details.get('versions_count', 'N/A')
                lines.append(f"| {a.version_ids[0] if a.version_ids else 'N/A'} | {similarity:.2%} | {versions_count} |")
            lines.append("")

        # 内容替换异常
        if replacement_anomalies:
            lines.extend([
                "### 2.5 内容替换异常",
                "",
                f"检测到 **{len(replacement_anomalies)}** 例大规模内容替换异常。",
                "",
                "| 版本ID | 严重程度 | 原长度 | 新长度 | 替换率 |",
                "|--------|----------|--------|--------|--------|",
            ])
            for a in replacement_anomalies[:10]:
                severity_icon = "🔴" if a.severity == AnomalySeverity.CRITICAL else "🟡"
                old_len = a.details.get('old_content_length', 'N/A')
                new_len = a.details.get('new_content_length', 'N/A')
                similarity = a.details.get('similarity_before', 0)
                replace_rate = (1 - similarity) * 100
                lines.append(f"| {a.version_ids[0] if a.version_ids else 'N/A'} | {severity_icon} {a.severity.value} | {old_len} | {new_len} | {replace_rate:.1f}% |")
            lines.append("")

        return "\n".join(lines)

    def generate_blame_section(self) -> str:
        """
        生成blame归因章节

        Returns:
            Blame归因章节的Markdown字符串
        """
        if not self._analysis_result:
            return "## 三、作者归因分析\n\n*无可用数据*"

        result = self._analysis_result
        author_stats = result.author_stats

        lines = [
            "## 三、作者归因分析",
            "",
        ]

        if not author_stats:
            lines.append("*无可用的作者统计数据*")
            return "\n".join(lines)

        lines.append(f"本次审计涉及 **{len(author_stats)}** 位作者：")
        lines.append("")

        # 按修改次数排序
        sorted_authors = sorted(
            author_stats.values(),
            key=lambda x: x.total_modifications,
            reverse=True
        )

        # 作者详细统计表
        lines.extend([
            "### 3.1 作者活动统计",
            "",
            "| 作者 | 修改次数 | 新增行 | 删除行 | 净增行 | 最后活动 |",
            "|------|----------|--------|--------|--------|----------|",
        ])

        for stats in sorted_authors:
            last_activity = stats.last_activity.strftime('%Y-%m-%d %H:%M') if stats.last_activity else "未知"
            lines.append(f"| {stats.author_name} | {stats.total_modifications} | {stats.total_lines_added} | {stats.total_lines_removed} | {stats.net_lines} | {last_activity} |")

        lines.append("")

        # 活跃度分析
        if sorted_authors:
            most_active = sorted_authors[0]
            least_active = sorted_authors[-1]
            total_modifications = sum(s.total_modifications for s in sorted_authors)

            lines.extend([
                "### 3.2 活跃度分析",
                "",
                f"- **最活跃作者**: {most_active.author_name}（{most_active.total_modifications}次修改）",
                f"- **最少活跃作者**: {least_active.author_name}（{least_active.total_modifications}次修改）",
                f"- **平均修改次数**: {total_modifications / len(sorted_authors):.1f}次",
                "",
            ])

        # 版本归属表
        lines.extend([
            "### 3.3 版本归属概览",
            "",
            "以下是各版本的主要作者分布：",
            "",
        ])

        # 按病历分组显示版本
        versions_by_record: Dict[str, List[VersionRecord]] = {}
        for v in result.versions:
            if v.record_id not in versions_by_record:
                versions_by_record[v.record_id] = []
            versions_by_record[v.record_id].append(v)

        for record_id, vers in sorted(versions_by_record.items())[:5]:
            lines.append(f"**病历 {record_id}**：")
            for v in sorted(vers, key=lambda x: x.timestamp):
                ts = v.timestamp.strftime('%m-%d %H:%M')
                lines.append(f"- {v.version_id} @ {ts} - {v.author_name}")
            lines.append("")

        return "\n".join(lines)

    def generate_graph_section(self) -> str:
        """
        生成版本图章节（含Mermaid图）

        Returns:
            版本图章节的Markdown字符串
        """
        if not self._analysis_result:
            return "## 四、版本图\n\n*无可用数据*"

        result = self._analysis_result
        version_graph = result.version_graph

        lines = [
            "## 四、版本图",
            "",
        ]

        if not version_graph:
            lines.append("*无可用的版本图数据*")
            return "\n".join(lines)

        # 创建GraphVisualizer来生成Mermaid图
        if self._graph_visualizer is None:
            self._graph_visualizer = GraphVisualizer(version_graph)

        # 设置异常
        if result.anomalies:
            self._graph_visualizer.set_anomalies(result.anomalies)

        # 获取图信息
        graph_info = version_graph.get_graph_info()

        lines.extend([
            f"版本图统计：{graph_info.get('node_count', 0)} 个节点，{graph_info.get('edge_count', 0)} 条边",
            "",
            f"- 分支数：{graph_info.get('branch_count', 0)}",
            f"- 合并数：{graph_info.get('merge_count', 0)}",
            "",
            "### 4.1 版本树状图（Mermaid）",
            "",
            "以下Mermaid图展示了病历版本的演进过程，红色节点标记的版本存在异常：",
            "",
        ])

        # 生成Mermaid图
        mermaid = self._graph_visualizer.to_mermaid()
        lines.append(mermaid)
        lines.append("")

        # ASCII版本树
        lines.extend([
            "### 4.2 ASCII版本树",
            "",
            "```",
            self._graph_visualizer.to_ascii(),
            "```",
            "",
        ])

        # 分支和合并详情
        branches = version_graph.find_branches()
        merges = version_graph.find_merges()

        if branches:
            lines.extend([
                "### 4.3 分支详情",
                "",
            ])
            for i, branch in enumerate(branches[:5], 1):
                lines.append(f"**分支 {i}**：")
                for v in branch[:5]:
                    lines.append(f"- {v.version_id} @ {v.timestamp.strftime('%Y-%m-%d %H:%M')} - {v.author_name}")
                if len(branch) > 5:
                    lines.append(f"- ... 共 {len(branch)} 个版本")
                lines.append("")

        if merges:
            lines.extend([
                "### 4.4 合并详情",
                "",
            ])
            for child, parents in merges[:5]:
                parent_ids = ", ".join(p.version_id for p in parents)
                lines.append(f"- **{child.version_id}** 合并了：{parent_ids}")
            lines.append("")

        return "\n".join(lines)

    def _generate_title(self) -> str:
        """生成报告标题"""
        return """# 病历版本控制审计报告

EMR Version Control Audit Report

---

**生成时间**: {timestamp}

**报告类型**: 病历版本合规性审计

---

> 本报告由 EMR Version Control Auditor 自动生成。报告旨在帮助质控科进行病历时间维度合规性审计，检测异常修改模式（时间倒流、突击补写、非工作时间修改等）。
> """.format(timestamp=datetime.now().strftime('%Y-%m-%d %H:%M:%S'))

    def _generate_footer(self) -> str:
        """生成报告页脚"""
        return """
---

## 报告说明

本报告基于病历版本历史数据自动生成，包含以下分析维度：

1. **时间维度分析**：检测时间倒流、突击补写、非工作时间修改等时间相关异常
2. **内容模式分析**：检测大量复制、内容替换等异常修改模式
3. **作者归因分析**：将修改责任归因到具体操作者
4. **版本图分析**：可视化病历版本的演进过程

### 异常严重程度说明

- **CRITICAL（严重）**：需要立即关注，可能违反病历书写规范
- **WARNING（警告）**：建议进一步核查，可能存在合规风险

### 如何解读本报告

1. 首先查看"审计概览"了解总体情况
2. 重点关注"严重异常"部分的描述
3. 在"作者归因分析"中查看高频修改作者
4. 通过"版本图"理解病历的演进历史

---

*本报告由 EMR Version Control Auditor 自动生成*
"""

    def _generate_llm_section(self) -> str:
        """生成LLM叙事内容章节"""
        if not self._analysis_result or not self._llm_reporter:
            return ""

        lines = [
            "## 五、LLM智能分析",
            "",
            "*以下内容由人工智能辅助生成，提供更深入的分析洞察*",
            "",
        ]

        try:
            # 生成审计叙事
            narrative = self._llm_reporter.generate_audit_narrative(
                self._analysis_result,
                include_graph=True,
                include_blame=True
            )
            lines.append(narrative)
        except Exception as e:
            lines.append(f"*LLM分析生成失败：{str(e)}*")

        lines.append("")

        # 生成blame叙事
        if self._analysis_result.author_stats:
            try:
                blame_narrative = self._llm_reporter.generate_blame_narrative(
                    self._analysis_result.author_stats
                )
                lines.append(blame_narrative)
            except Exception as e:
                lines.append(f"*Blame分析生成失败：{str(e)}*")

        return "\n".join(lines)


def create_markdown_report(
    analysis_result: AnalysisResult,
    llm_reporter: Optional[LLMReporter] = None,
    include_llm_narrative: bool = True,
    include_graph: bool = True,
    include_blame: bool = True
) -> str:
    """
    创建Markdown报告的便捷函数

    Args:
        analysis_result: 分析结果
        llm_reporter: LLMReporter实例
        include_llm_narrative: 是否包含LLM生成的叙事内容
        include_graph: 是否包含版本图章节
        include_blame: 是否包含blame归因章节

    Returns:
        Markdown格式报告字符串
    """
    generator = MarkdownReportGenerator(llm_reporter=llm_reporter)
    return generator.generate_full_report(
        analysis_result,
        include_llm_narrative=include_llm_narrative,
        include_graph=include_graph,
        include_blame=include_blame
    )