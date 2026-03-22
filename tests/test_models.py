"""
Tests for data models
"""

import pytest
from datetime import datetime
from src.models import (
    VersionRecord,
    Modification,
    AuthorStats,
    Anomaly,
    AnomalySeverity,
    AnomalyType,
    TimeAnomaly,
    RushAnomaly,
    CopyAnomaly,
    OffHoursAnomaly,
    ContentReplacementAnomaly,
    AnalysisResult,
)


class TestVersionRecord:
    """测试 VersionRecord 类"""

    def test_create_version_record(self):
        """测试创建版本记录"""
        vr = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="V001",
            timestamp=datetime(2024, 1, 15, 10, 30, 0),
            author_id="A001",
            author_name="张三",
            content_snapshot="这是一份病历内容",
            parent_version_id=None,
        )
        assert vr.patient_id == "P001"
        assert vr.record_id == "R001"
        assert vr.version_id == "V001"
        assert vr.author_name == "张三"

    def test_to_dict(self):
        """测试转换为字典"""
        vr = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="V001",
            timestamp=datetime(2024, 1, 15, 10, 30, 0),
            author_id="A001",
            author_name="张三",
            content_snapshot="病历内容",
        )
        d = vr.to_dict()
        assert d['patient_id'] == "P001"
        assert 'timestamp' in d


class TestModification:
    """测试 Modification 类"""

    def test_create_modification(self):
        """测试创建修改记录"""
        mod = Modification(
            version_from="V001",
            version_to="V002",
            diff_type="modified",
            lines_added=10,
            lines_removed=5,
        )
        assert mod.total_changes == 15
        assert mod.content_delta == 5


class TestAuthorStats:
    """测试 AuthorStats 类"""

    def test_create_author_stats(self):
        """测试创建作者统计"""
        stats = AuthorStats(
            author_id="A001",
            author_name="张三",
            total_modifications=10,
            total_lines_added=100,
            total_lines_removed=20,
            last_activity=datetime(2024, 1, 15, 18, 0, 0),
        )
        assert stats.net_lines == 80


class TestAnomalyClasses:
    """测试异常类"""

    def test_time_anomaly(self):
        """测试时间倒流异常"""
        expected = datetime(2024, 1, 15, 12, 0, 0)
        actual = datetime(2024, 1, 15, 10, 0, 0)
        anomaly = TimeAnomaly(
            version_ids=["V002"],
            expected=expected,
            actual=actual,
        )
        assert anomaly.anomaly_type == AnomalyType.TIME_REVERSAL
        assert anomaly.time_delta_seconds == -7200  # 2小时倒流

    def test_rush_anomaly(self):
        """测试突击补写异常"""
        anomaly = RushAnomaly(
            version_ids=["V001", "V002", "V003"],
            time_window=5,
            mod_count=5,
            lines=300,
        )
        assert anomaly.anomaly_type == AnomalyType.RUSH_MODIFICATION
        assert anomaly.modifications_count == 5

    def test_copy_anomaly(self):
        """测试大量复制异常"""
        anomaly = CopyAnomaly(
            version_ids=["V001", "V002", "V003"],
            similarity=0.98,
            versions_count=3,
        )
        assert anomaly.anomaly_type == AnomalyType.COPY_PASTE
        assert anomaly.similarity == 0.98

    def test_off_hours_anomaly(self):
        """测试非工作时间异常"""
        anomaly = OffHoursAnomaly(
            version_ids=["V001"],
            modification_time=datetime(2024, 1, 15, 2, 30, 0),
            work_start=8,
            work_end=18,
        )
        assert anomaly.anomaly_type == AnomalyType.OFF_HOURS
        assert anomaly.modification_hour == 2

    def test_content_replacement_anomaly(self):
        """测试内容替换异常"""
        anomaly = ContentReplacementAnomaly(
            version_ids=["V001", "V002"],
            old_len=1000,
            new_len=950,
            similarity=0.3,
        )
        assert anomaly.anomaly_type == AnomalyType.CONTENT_REPLACEMENT


class TestAnalysisResult:
    """测试 AnalysisResult 类"""

    def test_create_analysis_result(self):
        """测试创建分析结果"""
        result = AnalysisResult()
        assert len(result.versions) == 0
        assert len(result.anomalies) == 0

    def test_anomaly_count_by_type(self):
        """测试按类型统计异常"""
        result = AnalysisResult()
        result.anomalies = [
            TimeAnomaly(["V001"], datetime(2024, 1, 1), datetime(2024, 1, 1)),
            RushAnomaly(["V002"], 5, 10, 500),
            TimeAnomaly(["V003"], datetime(2024, 1, 1), datetime(2024, 1, 1)),
        ]
        counts = result.get_anomaly_count_by_type()
        assert counts['time_reversal'] == 2
        assert counts['rush_modification'] == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
