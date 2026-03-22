"""
EMR Version Control Auditor - JSON Report Generator Tests
病历版本控制审计器 - JSON报告生成器测试
"""

import pytest
import json
from datetime import datetime, timedelta
from unittest.mock import Mock, MagicMock

from src.models import (
    VersionRecord, Modification, Anomaly, AuthorStats, AnalysisResult,
    AnomalyType, AnomalySeverity
)
from src.reports.json_report import (
    JSONReportGenerator, create_json_report, save_json_report
)


class TestJSONReportGenerator:
    """测试JSONReportGenerator类"""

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

    def _create_sample_modifications(self):
        """创建示例修改记录"""
        return [
            Modification(
                version_from="v1",
                version_to="v2",
                diff_type="modified",
                lines_added=5,
                lines_removed=1,
            ),
            Modification(
                version_from="v2",
                version_to="v3",
                diff_type="modified",
                lines_added=10,
                lines_removed=2,
            ),
        ]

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
        """创建示例作者统计"""
        base_time = datetime(2024, 1, 1, 10, 0, 0)
        return {
            "A001": AuthorStats(
                author_id="A001",
                author_name="张三",
                total_modifications=5,
                total_lines_added=50,
                total_lines_removed=10,
                last_activity=base_time + timedelta(hours=2),
            ),
            "A002": AuthorStats(
                author_id="A002",
                author_name="李四",
                total_modifications=3,
                total_lines_added=30,
                total_lines_removed=5,
                last_activity=base_time + timedelta(hours=2),
            ),
        }

    def _create_sample_analysis_result(self):
        """创建完整的示例分析结果"""
        versions = self._create_sample_versions()
        modifications = self._create_sample_modifications()
        anomalies = self._create_sample_anomalies()
        author_stats = self._create_sample_author_stats()

        # 创建mock版本图
        mock_graph = MagicMock()
        mock_graph.get_graph_info.return_value = {
            'node_count': 3,
            'edge_count': 2,
            'branch_count': 0,
            'merge_count': 0,
            'is_dag': True,
        }
        mock_graph.find_branches.return_value = []
        mock_graph.find_merges.return_value = []
        mock_graph._graph = MagicMock()
        mock_graph._graph.edges.return_value = [("v1", "v2"), ("v2", "v3")]

        return AnalysisResult(
            versions=versions,
            modifications=modifications,
            anomalies=anomalies,
            author_stats=author_stats,
            version_graph=mock_graph,
        )

    def test_to_json_pretty(self):
        """测试pretty print格式的JSON输出"""
        generator = JSONReportGenerator()
        result = self._create_sample_analysis_result()

        json_str = generator.to_json(result, pretty=True)

        # 验证是有效JSON
        data = json.loads(json_str)
        assert isinstance(data, dict)

        # 验证pretty print格式（包含缩进）
        assert '\n' in json_str
        assert '  ' in json_str  # 缩进

    def test_to_json_compact(self):
        """测试compact格式的JSON输出"""
        generator = JSONReportGenerator()
        result = self._create_sample_analysis_result()

        json_str = generator.to_json(result, pretty=False)

        # 验证是有效JSON
        data = json.loads(json_str)
        assert isinstance(data, dict)

        # 验证compact格式（无缩进，无多余空格）
        lines = json_str.split('\n')
        assert len(lines) == 1  # 单行

    def test_json_structure(self):
        """测试JSON报告的完整结构"""
        generator = JSONReportGenerator()
        result = self._create_sample_analysis_result()

        json_str = generator.to_json(result, pretty=True)
        data = json.loads(json_str)

        # 验证顶层字段
        assert "schema_version" in data
        assert "generated_at" in data
        assert "summary" in data
        assert "versions" in data
        assert "modifications" in data
        assert "anomalies" in data
        assert "author_stats" in data
        assert "graph" in data

        # 验证版本列表
        assert len(data["versions"]) == 3
        assert data["versions"][0]["version_id"] == "v1"

        # 验证修改记录
        assert len(data["modifications"]) == 2

        # 验证异常记录
        assert len(data["anomalies"]) == 2
        assert data["anomalies"][0]["anomaly_type"] == "time_reversal"
        assert data["anomalies"][0]["severity"] == "critical"

        # 验证作者统计
        assert len(data["author_stats"]) == 2
        assert "A001" in data["author_stats"]

        # 验证图结构
        assert "info" in data["graph"]
        assert "nodes" in data["graph"]
        assert "edges" in data["graph"]

    def test_summary_stats(self):
        """测试摘要统计的准确性"""
        generator = JSONReportGenerator()
        result = self._create_sample_analysis_result()

        json_str = generator.to_json(result, pretty=True)
        data = json.loads(json_str)

        summary = data["summary"]
        assert summary["total_versions"] == 3
        assert summary["total_patients"] == 1
        assert summary["total_records"] == 1
        assert summary["total_modifications"] == 2
        assert summary["total_anomalies"] == 2
        assert summary["total_authors"] == 2

        # 验证异常分类统计
        assert "time_reversal" in summary["anomaly_count_by_type"]
        assert "off_hours" in summary["anomaly_count_by_type"]
        assert "critical" in summary["anomaly_count_by_severity"]
        assert "warning" in summary["anomaly_count_by_severity"]

    def test_empty_analysis_result(self):
        """测试空分析结果的JSON输出"""
        generator = JSONReportGenerator()
        result = AnalysisResult()

        json_str = generator.to_json(result, pretty=True)
        data = json.loads(json_str)

        # 验证空报告结构
        assert data["summary"]["total_versions"] == 0
        assert data["summary"]["total_anomalies"] == 0
        assert data["versions"] == []
        assert data["modifications"] == []
        assert data["anomalies"] == []
        assert data["author_stats"] == {}

    def test_create_json_report_function(self):
        """测试便捷函数create_json_report"""
        result = self._create_sample_analysis_result()
        json_str = create_json_report(result, pretty=True)

        data = json.loads(json_str)
        assert data["summary"]["total_versions"] == 3

    def test_get_schema(self):
        """测试获取JSON Schema"""
        generator = JSONReportGenerator()
        schema = generator.get_schema()

        assert "$schema" in schema
        assert schema["title"] == "EMR Version Audit Report"
        assert "properties" in schema
        assert "versions" in schema["properties"]
        assert "anomalies" in schema["properties"]

    def test_version_to_dict_fields(self):
        """测试版本记录的字典序列化字段"""
        generator = JSONReportGenerator()
        result = self._create_sample_analysis_result()

        json_str = generator.to_json(result, pretty=True)
        data = json.loads(json_str)

        version = data["versions"][0]
        assert "patient_id" in version
        assert "record_id" in version
        assert "version_id" in version
        assert "timestamp" in version
        assert "author_id" in version
        assert "author_name" in version
        assert "content_snapshot" in version
        assert "parent_version_id" in version

    def test_anomaly_to_dict_fields(self):
        """测试异常记录的字典序列化字段"""
        generator = JSONReportGenerator()
        result = self._create_sample_analysis_result()

        json_str = generator.to_json(result, pretty=True)
        data = json.loads(json_str)

        anomaly = data["anomalies"][0]
        assert "anomaly_type" in anomaly
        assert "severity" in anomaly
        assert "version_ids" in anomaly
        assert "description" in anomaly
        assert "details" in anomaly
        assert "timestamp" in anomaly

    def test_author_stats_fields(self):
        """测试作者统计的字段完整性"""
        generator = JSONReportGenerator()
        result = self._create_sample_analysis_result()

        json_str = generator.to_json(result, pretty=True)
        data = json.loads(json_str)

        author = data["author_stats"]["A001"]
        assert author["author_id"] == "A001"
        assert author["author_name"] == "张三"
        assert author["total_modifications"] == 5
        assert author["total_lines_added"] == 50
        assert author["total_lines_removed"] == 10
        assert "net_lines" in author
        assert "last_activity" in author

    def test_modification_fields(self):
        """测试修改记录的字段完整性"""
        generator = JSONReportGenerator()
        result = self._create_sample_analysis_result()

        json_str = generator.to_json(result, pretty=True)
        data = json.loads(json_str)

        mod = data["modifications"][0]
        assert "version_from" in mod
        assert "version_to" in mod
        assert "diff_type" in mod
        assert "lines_added" in mod
        assert "lines_removed" in mod
        assert "content_delta" in mod


class TestJSONReportEdgeCases:
    """测试JSON报告生成器的边界情况"""

    def test_none_analysis_result(self):
        """测试None分析结果处理"""
        generator = JSONReportGenerator()
        generator._analysis_result = None

        data = generator._build_report_data()

        assert data["summary"]["total_versions"] == 0
        assert data["versions"] == []

    def test_unicode_content(self):
        """测试Unicode内容处理"""
        generator = JSONReportGenerator()

        versions = [
            VersionRecord(
                patient_id="P001",
                record_id="R001",
                version_id="v1",
                timestamp=datetime(2024, 1, 1, 10, 0, 0),
                author_id="A001",
                author_name="张三",
                content_snapshot="病历内容包含中文和特殊字符：@#$%^&*()",
                parent_version_id=None
            ),
        ]

        result = AnalysisResult(versions=versions)
        json_str = generator.to_json(result, pretty=True)
        data = json.loads(json_str)

        # 验证Unicode内容正确解析
        assert data["versions"][0]["author_name"] == "张三"
        assert "中文" in data["versions"][0]["content_snapshot"]

    def test_large_content(self):
        """测试大内容处理"""
        generator = JSONReportGenerator()

        large_content = "x" * 100000  # 10万字符

        versions = [
            VersionRecord(
                patient_id="P001",
                record_id="R001",
                version_id="v1",
                timestamp=datetime(2024, 1, 1, 10, 0, 0),
                author_id="A001",
                author_name="张三",
                content_snapshot=large_content,
                parent_version_id=None
            ),
        ]

        result = AnalysisResult(versions=versions)
        json_str = generator.to_json(result, pretty=False)  # compact模式

        data = json.loads(json_str)
        assert len(data["versions"][0]["content_snapshot"]) == 100000