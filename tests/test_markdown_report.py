"""
EMR Version Control Auditor - Markdown Report Generator Tests
病历版本控制审计器 - Markdown报告生成器测试
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, MagicMock

from src.models import (
    VersionRecord, Anomaly, AuthorStats, AnalysisResult,
    AnomalyType, AnomalySeverity
)
from src.reports.markdown_report import (
    MarkdownReportGenerator, create_markdown_report
)


class TestMarkdownReportGenerator:
    """测试MarkdownReportGenerator类"""

    def _create_sample_versions(self):
        """创建示例版本数据"""
        base_time = datetime(2024, 1, 1, 10, 0, 0)
        versions = [
            VersionRecord(
                patient_id="P001",
                record_id="R001",
                version_id="v1",
                timestamp=base_time,
                author_id="A001",
                author_name="张三",
                content_snapshot="病历内容第一版",
                parent_version_id=None
            ),
            VersionRecord(
                patient_id="P001",
                record_id="R001",
                version_id="v2",
                timestamp=base_time + timedelta(hours=1),
                author_id="A001",
                author_name="张三",
                content_snapshot="病历内容第二版",
                parent_version_id="v1"
            ),
            VersionRecord(
                patient_id="P001",
                record_id="R001",
                version_id="v3",
                timestamp=base_time + timedelta(hours=2),
                author_id="A002",
                author_name="李四",
                content_snapshot="病历内容第三版",
                parent_version_id="v2"
            ),
        ]
        return versions

    def _create_sample_anomalies(self):
        """创建示例异常数据"""
        base_time = datetime(2024, 1, 1, 10, 0, 0)
        return [
            Anomaly(
                anomaly_type=AnomalyType.TIME_REVERSAL,
                severity=AnomalySeverity.CRITICAL,
                version_ids=["v2"],
                description="时间倒流异常",
                timestamp=base_time - timedelta(hours=1),
                details={
                    'expected_timestamp': base_time.isoformat(),
                    'actual_timestamp': (base_time - timedelta(hours=1)).isoformat(),
                    'time_delta_seconds': -3600,
                }
            ),
            Anomaly(
                anomaly_type=AnomalyType.OFF_HOURS,
                severity=AnomalySeverity.WARNING,
                version_ids=["v3"],
                description="非工作时间修改",
                timestamp=datetime(2024, 1, 1, 3, 0, 0),
                details={
                    'work_start': 8,
                    'work_end': 18,
                    'modification_hour': 3,
                }
            ),
        ]

    def _create_sample_author_stats(self):
        """创建示例作者统计数据"""
        return {
            "A001": AuthorStats(
                author_id="A001",
                author_name="张三",
                total_modifications=5,
                total_lines_added=100,
                total_lines_removed=20,
                last_activity=datetime(2024, 1, 1, 12, 0, 0)
            ),
            "A002": AuthorStats(
                author_id="A002",
                author_name="李四",
                total_modifications=3,
                total_lines_added=50,
                total_lines_removed=10,
                last_activity=datetime(2024, 1, 1, 14, 0, 0)
            ),
        }

    def _create_analysis_result(self):
        """创建示例分析结果"""
        versions = self._create_sample_versions()
        anomalies = self._create_sample_anomalies()
        author_stats = self._create_sample_author_stats()

        result = AnalysisResult(
            versions=versions,
            modifications=[],
            anomalies=anomalies,
            author_stats=author_stats,
            version_graph=None
        )
        return result

    def test_init(self):
        """测试初始化"""
        generator = MarkdownReportGenerator()
        assert generator._analysis_result is None
        assert generator._llm_reporter is None

        mock_llm = Mock()
        generator = MarkdownReportGenerator(llm_reporter=mock_llm)
        assert generator._llm_reporter is mock_llm

    def test_generate_title(self):
        """测试标题生成"""
        generator = MarkdownReportGenerator()
        title = generator._generate_title()
        assert "病历版本控制审计报告" in title
        assert "EMR Version Control Audit Report" in title

    def test_generate_footer(self):
        """测试页脚生成"""
        generator = MarkdownReportGenerator()
        footer = generator._generate_footer()
        assert "报告说明" in footer
        assert "CRITICAL" in footer
        assert "WARNING" in footer

    def test_generate_summary_section_no_data(self):
        """测试摘要章节（无数据）"""
        generator = MarkdownReportGenerator()
        section = generator.generate_summary_section()
        assert "## 一、审计概览" in section
        assert "*无可用数据*" in section

    def test_generate_summary_section_with_data(self):
        """测试摘要章节（有数据）"""
        result = self._create_analysis_result()
        generator = MarkdownReportGenerator()
        generator._analysis_result = result

        section = generator.generate_summary_section()
        assert "## 一、审计概览" in section
        assert "P001" not in section  # patient_id is P001, should not appear directly
        assert "涉及作者数 | 2" in section  # author count should appear
        assert "严重异常" in section
        assert "时间倒流" in section

    def test_generate_anomaly_section_no_data(self):
        """测试异常分析章节（无数据）"""
        generator = MarkdownReportGenerator()
        section = generator.generate_anomaly_section()
        assert "## 二、异常分析详情" in section
        assert "*无可用数据*" in section

    def test_generate_anomaly_section_with_data(self):
        """测试异常分析章节（有数据）"""
        result = self._create_analysis_result()
        generator = MarkdownReportGenerator()
        generator._analysis_result = result

        section = generator.generate_anomaly_section()
        assert "## 二、异常分析详情" in section
        assert "时间倒流异常" in section
        assert "非工作时间修改异常" in section
        assert "v2" in section  # version with anomaly

    def test_generate_blame_section_no_data(self):
        """测试Blame归因章节（无数据）"""
        generator = MarkdownReportGenerator()
        section = generator.generate_blame_section()
        assert "## 三、作者归因分析" in section
        assert "*无可用数据*" in section

    def test_generate_blame_section_no_stats(self):
        """测试Blame归因章节（无作者统计）"""
        result = AnalysisResult(
            versions=self._create_sample_versions(),
            modifications=[],
            anomalies=[],
            author_stats={},
            version_graph=None
        )
        generator = MarkdownReportGenerator()
        generator._analysis_result = result

        section = generator.generate_blame_section()
        assert "## 三、作者归因分析" in section
        assert "*无可用的作者统计数据*" in section

    def test_generate_blame_section_with_data(self):
        """测试Blame归因章节（有数据）"""
        result = self._create_analysis_result()
        generator = MarkdownReportGenerator()
        generator._analysis_result = result

        section = generator.generate_blame_section()
        assert "## 三、作者归因分析" in section
        assert "张三" in section
        assert "李四" in section
        assert "作者活动统计" in section
        assert "活跃度分析" in section

    def test_generate_graph_section_no_data(self):
        """测试版本图章节（无数据）"""
        generator = MarkdownReportGenerator()
        section = generator.generate_graph_section()
        assert "## 四、版本图" in section
        assert "*无可用数据*" in section

    def test_generate_full_report_no_data(self):
        """测试完整报告（无数据）"""
        generator = MarkdownReportGenerator()
        report = generator.generate_full_report(AnalysisResult())
        assert "病历版本控制审计报告" in report
        assert "## 一、审计概览" in report
        assert "## 二、异常分析详情" in report
        assert "## 三、作者归因分析" in report
        assert "## 四、版本图" in report

    def test_generate_full_report_with_data(self):
        """测试完整报告（有数据）"""
        result = self._create_analysis_result()
        generator = MarkdownReportGenerator()
        report = generator.generate_full_report(result)

        assert "病历版本控制审计报告" in report
        assert "## 一、审计概览" in report
        assert "## 二、异常分析详情" in report
        assert "## 三、作者归因分析" in report
        assert "## 四、版本图" in report
        assert "张三" in report
        assert "时间倒流" in report

    def test_generate_full_report_without_llm_narrative(self):
        """测试完整报告（不包含LLM叙事）"""
        result = self._create_analysis_result()
        generator = MarkdownReportGenerator()
        report = generator.generate_full_report(result, include_llm_narrative=False)

        assert "## 五、LLM智能分析" not in report

    def test_generate_full_report_with_mock_llm(self):
        """测试完整报告（包含Mock LLM）"""
        result = self._create_analysis_result()

        mock_llm = Mock()
        mock_llm.generate_audit_narrative.return_value = "这是LLM生成的审计叙事。"
        mock_llm.generate_blame_narrative.return_value = "这是LLM生成的Blame叙事。"

        generator = MarkdownReportGenerator(llm_reporter=mock_llm)
        report = generator.generate_full_report(result, include_llm_narrative=True)

        assert "## 五、LLM智能分析" in report
        assert "这是LLM生成的审计叙事" in report
        mock_llm.generate_audit_narrative.assert_called_once()
        mock_llm.generate_blame_narrative.assert_called_once()

    def test_generate_full_report_without_graph(self):
        """测试完整报告（不包含版本图）"""
        result = self._create_analysis_result()
        generator = MarkdownReportGenerator()
        report = generator.generate_full_report(result, include_graph=False)

        assert "## 一、审计概览" in report
        assert "## 四、版本图" not in report

    def test_generate_full_report_without_blame(self):
        """测试完整报告（不包含Blame）"""
        result = self._create_analysis_result()
        generator = MarkdownReportGenerator()
        report = generator.generate_full_report(result, include_blame=False)

        assert "## 一、审计概览" in report
        assert "## 三、作者归因分析" not in report

    def test_create_markdown_report_function(self):
        """测试便捷函数"""
        result = self._create_analysis_result()
        report = create_markdown_report(result)

        assert "病历版本控制审计报告" in report
        assert "## 一、审计概览" in report


class TestMarkdownReportGeneratorEdgeCases:
    """测试MarkdownReportGenerator边界情况"""

    def test_empty_versions(self):
        """测试空版本列表"""
        result = AnalysisResult(
            versions=[],
            modifications=[],
            anomalies=[],
            author_stats={},
            version_graph=None
        )
        generator = MarkdownReportGenerator()
        generator._analysis_result = result

        section = generator.generate_summary_section()
        assert "审计版本数 | 0" in section
        assert "涉及患者数 | 0" in section

    def test_all_anomaly_types(self):
        """测试所有异常类型"""
        base_time = datetime(2024, 1, 1, 10, 0, 0)
        anomalies = [
            Anomaly(
                anomaly_type=AnomalyType.TIME_REVERSAL,
                severity=AnomalySeverity.CRITICAL,
                version_ids=["v1"],
                description="时间倒流",
                timestamp=base_time,
                details={}
            ),
            Anomaly(
                anomaly_type=AnomalyType.RUSH_MODIFICATION,
                severity=AnomalySeverity.WARNING,
                version_ids=["v2"],
                description="突击补写",
                timestamp=base_time,
                details={'time_window_minutes': 5, 'modifications_count': 10, 'lines_changed': 100}
            ),
            Anomaly(
                anomaly_type=AnomalyType.OFF_HOURS,
                severity=AnomalySeverity.WARNING,
                version_ids=["v3"],
                description="非工作时间",
                timestamp=base_time,
                details={'work_start': 8, 'work_end': 18, 'modification_hour': 3}
            ),
            Anomaly(
                anomaly_type=AnomalyType.COPY_PASTE,
                severity=AnomalySeverity.WARNING,
                version_ids=["v4"],
                description="大量复制",
                timestamp=base_time,
                details={'similarity': 0.98, 'versions_count': 5}
            ),
            Anomaly(
                anomaly_type=AnomalyType.CONTENT_REPLACEMENT,
                severity=AnomalySeverity.CRITICAL,
                version_ids=["v5"],
                description="内容替换",
                timestamp=base_time,
                details={'old_content_length': 1000, 'new_content_length': 800, 'similarity_before': 0.3}
            ),
        ]

        result = AnalysisResult(
            versions=[],
            modifications=[],
            anomalies=anomalies,
            author_stats={},
            version_graph=None
        )
        generator = MarkdownReportGenerator()
        generator._analysis_result = result

        section = generator.generate_anomaly_section()
        assert "时间倒流异常" in section
        assert "突击补写异常" in section
        assert "非工作时间修改异常" in section
        assert "大量复制异常" in section
        assert "内容替换异常" in section

    def test_many_authors(self):
        """测试多作者情况"""
        author_stats = {}
        for i in range(10):
            author_stats[f"A{i:03d}"] = AuthorStats(
                author_id=f"A{i:03d}",
                author_name=f"作者{i}",
                total_modifications=i * 10,
                total_lines_added=i * 100,
                total_lines_removed=i * 20,
                last_activity=datetime(2024, 1, 1, 12, 0, 0)
            )

        result = AnalysisResult(
            versions=[],
            modifications=[],
            anomalies=[],
            author_stats=author_stats,
            version_graph=None
        )
        generator = MarkdownReportGenerator()
        generator._analysis_result = result

        section = generator.generate_blame_section()
        assert "## 三、作者归因分析" in section
        assert "涉及 **10** 位作者" in section

    def test_llm_narrative_failure(self):
        """测试LLM叙事生成失败"""
        result = AnalysisResult(
            versions=[],
            modifications=[],
            anomalies=[],
            author_stats={},
            version_graph=None
        )

        mock_llm = Mock()
        mock_llm.generate_audit_narrative.side_effect = Exception("API Error")

        generator = MarkdownReportGenerator(llm_reporter=mock_llm)
        generator._analysis_result = result

        section = generator._generate_llm_section()
        assert "LLM分析生成失败" in section

    def test_multiple_records(self):
        """测试多病历记录"""
        versions = []
        for i in range(3):
            for j in range(3):
                versions.append(VersionRecord(
                    patient_id=f"P{i:03d}",
                    record_id=f"R{i:03d}",
                    version_id=f"v{i}{j}",
                    timestamp=datetime(2024, 1, i+1, 10, 0, 0),
                    author_id=f"A{i:03d}",
                    author_name=f"医生{i}",
                    content_snapshot=f"病历{i}-{j}内容",
                    parent_version_id=f"v{i}{j-1}" if j > 0 else None
                ))

        result = AnalysisResult(
            versions=versions,
            modifications=[],
            anomalies=[],
            author_stats={},
            version_graph=None
        )
        generator = MarkdownReportGenerator()
        generator._analysis_result = result

        section = generator.generate_summary_section()
        assert "涉及患者数 | 3" in section
        assert "涉及病历数 | 3" in section


if __name__ == "__main__":
    pytest.main([__file__, "-v"])