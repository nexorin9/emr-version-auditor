"""
EMR Version Control Auditor - Anomaly Detector Integrator Tests
病历版本控制审计器 - 异常检测器整合器单元测试
"""

import pytest
from datetime import datetime

from src.anomaly_detector import AnomalyDetector
from src.models import (
    VersionRecord,
    TimeAnomaly,
    OffHoursAnomaly,
    RushAnomaly,
    CopyAnomaly,
    AnomalyType,
    AnomalySeverity,
)


@pytest.fixture
def detector():
    """创建AnomalyDetector实例"""
    return AnomalyDetector(work_start=8, work_end=18, rush_threshold_minutes=5)


@pytest.fixture
def normal_versions():
    """创建正常的时间序列版本"""
    return [
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v1",
            timestamp=datetime(2024, 1, 15, 9, 0, 0),
            author_id="A001", author_name="张三",
            content_snapshot="第一行\n第二行\n第三行",
            parent_version_id=None
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v2",
            timestamp=datetime(2024, 1, 15, 10, 0, 0),
            author_id="A001", author_name="张三",
            content_snapshot="第一行\n第二行修改\n第三行\n第四行",
            parent_version_id="v1"
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v3",
            timestamp=datetime(2024, 1, 15, 11, 0, 0),
            author_id="A001", author_name="张三",
            content_snapshot="第一行\n第二行修改\n第三行修改\n第四行\n第五行",
            parent_version_id="v2"
        ),
    ]


@pytest.fixture
def versions_with_time_reversal():
    """创建包含时间倒流的版本序列（倒流超过1小时则为CRITICAL）"""
    return [
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v1",
            timestamp=datetime(2024, 1, 15, 12, 0, 0),
            author_id="A001", author_name="张三",
            content_snapshot="第一行",
            parent_version_id=None
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v2",
            timestamp=datetime(2024, 1, 15, 9, 0, 0),  # 时间倒流3小时，超过1小时阈值，为CRITICAL
            author_id="A001", author_name="张三",
            content_snapshot="第一行\n第二行",
            parent_version_id="v1"
        ),
    ]


@pytest.fixture
def versions_with_off_hours():
    """创建包含非工作时间修改的版本"""
    return [
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v1",
            timestamp=datetime(2024, 1, 15, 20, 0, 0),  # 晚8点，非工作时间
            author_id="A001", author_name="张三",
            content_snapshot="第一行",
            parent_version_id=None
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v2",
            timestamp=datetime(2024, 1, 15, 7, 30, 0),  # 早7:30，非工作时间
            author_id="A001", author_name="张三",
            content_snapshot="第一行\n第二行",
            parent_version_id="v1"
        ),
    ]


@pytest.fixture
def versions_with_copy_paste():
    """创建包含大量复制粘贴的版本序列"""
    content = "病历内容\n诊断：上呼吸道感染\n治疗：休息，多喝水\n"
    return [
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v1",
            timestamp=datetime(2024, 1, 15, 9, 0, 0),
            author_id="A001", author_name="张三",
            content_snapshot=content,
            parent_version_id=None
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v2",
            timestamp=datetime(2024, 1, 15, 9, 1, 0),
            author_id="A001", author_name="张三",
            content_snapshot=content,  # 完全相同
            parent_version_id="v1"
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v3",
            timestamp=datetime(2024, 1, 15, 9, 2, 0),
            author_id="A001", author_name="张三",
            content_snapshot=content,  # 完全相同
            parent_version_id="v2"
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v4",
            timestamp=datetime(2024, 1, 15, 9, 3, 0),
            author_id="A001", author_name="张三",
            content_snapshot=content,  # 完全相同
            parent_version_id="v3"
        ),
    ]


class TestAnomalyDetectorInit:
    """测试AnomalyDetector初始化"""

    def test_init_default_params(self, detector):
        """测试默认参数初始化"""
        assert detector.time_detector.work_start == 8
        assert detector.time_detector.work_end == 18
        assert detector.time_detector.rush_threshold_minutes == 5
        assert detector.pattern_detector.similarity_threshold == 0.95

    def test_init_custom_params(self):
        """测试自定义参数初始化"""
        detector = AnomalyDetector(
            work_start=9,
            work_end=20,
            rush_threshold_minutes=10,
            similarity_threshold=0.90
        )
        assert detector.time_detector.work_start == 9
        assert detector.time_detector.work_end == 20
        assert detector.time_detector.rush_threshold_minutes == 10
        assert detector.pattern_detector.similarity_threshold == 0.90


class TestDetectAll:
    """测试detect_all方法"""

    def test_detect_all_normal_versions(self, detector, normal_versions):
        """测试正常版本序列"""
        result = detector.detect_all(normal_versions)

        assert isinstance(result, dict)
        assert 'time_reversal' in result
        assert 'off_hours' in result
        assert 'rushed_modifications' in result
        assert 'copy_paste' in result
        assert 'modification_burst' in result

        # 正常版本应该没有异常
        assert len(result['time_reversal']) == 0
        assert len(result['off_hours']) == 0

    def test_detect_all_time_reversal(self, detector, versions_with_time_reversal):
        """测试检测时间倒流"""
        result = detector.detect_all(versions_with_time_reversal)

        assert len(result['time_reversal']) == 1
        anomaly = result['time_reversal'][0]
        assert isinstance(anomaly, TimeAnomaly)
        assert anomaly.anomaly_type == AnomalyType.TIME_REVERSAL

    def test_detect_all_off_hours(self, detector, versions_with_off_hours):
        """测试检测非工作时间修改"""
        result = detector.detect_all(versions_with_off_hours)

        assert len(result['off_hours']) == 2
        for anomaly in result['off_hours']:
            assert isinstance(anomaly, OffHoursAnomaly)
            assert anomaly.anomaly_type == AnomalyType.OFF_HOURS

    def test_detect_all_copy_paste(self, detector, versions_with_copy_paste):
        """测试检测复制粘贴"""
        result = detector.detect_all(versions_with_copy_paste)

        assert len(result['copy_paste']) >= 1
        anomaly = result['copy_paste'][0]
        assert isinstance(anomaly, CopyAnomaly)
        assert anomaly.anomaly_type == AnomalyType.COPY_PASTE

    def test_detect_all_stores_results(self, detector, normal_versions):
        """测试detect_all会保存结果供后续方法使用"""
        detector.detect_all(normal_versions)
        assert len(detector._last_results) > 0


class TestGetAnomalySummary:
    """测试get_anomaly_summary方法"""

    def test_summary_with_no_anomalies(self, detector, normal_versions):
        """测试无异常时的摘要"""
        anomalies = detector.detect_all(normal_versions)
        summary = detector.get_anomaly_summary(anomalies)

        assert 'time_reversal' in summary
        assert 'off_hours' in summary
        assert 'rushed_modifications' in summary
        assert 'copy_paste' in summary
        assert 'modification_burst' in summary
        assert 'total' in summary
        assert summary['total'] >= 0

    def test_summary_with_anomalies(self, detector, versions_with_time_reversal):
        """测试有异常时的摘要"""
        anomalies = detector.detect_all(versions_with_time_reversal)
        summary = detector.get_anomaly_summary(anomalies)

        assert summary['time_reversal'] == 1
        assert summary['total'] >= 1

    def test_summary_uses_last_results(self, detector, normal_versions):
        """测试不传参数时使用最近一次结果"""
        detector.detect_all(normal_versions)
        summary = detector.get_anomaly_summary()

        assert 'total' in summary


class TestGetAnomalyTimeline:
    """测试get_anomaly_timeline方法"""

    def test_timeline_empty(self, detector, normal_versions):
        """测试无异常时的时间线"""
        anomalies = detector.detect_all(normal_versions)
        timeline = detector.get_anomaly_timeline(anomalies)

        assert isinstance(timeline, list)
        assert len(timeline) == 0

    def test_timeline_sorted(self, detector, versions_with_off_hours):
        """测试时间线按时间排序"""
        anomalies = detector.detect_all(versions_with_off_hours)
        timeline = detector.get_anomaly_timeline(anomalies)

        # versions_with_off_hours 有 1个time_reversal + 2个off_hours = 3个异常
        assert len(timeline) == 3
        # 应该按时间排序
        for i in range(len(timeline) - 1):
            assert timeline[i][0] <= timeline[i + 1][0]

    def test_timeline_format(self, detector, versions_with_off_hours):
        """测试时间线格式"""
        anomalies = detector.detect_all(versions_with_off_hours)
        timeline = detector.get_anomaly_timeline(anomalies)

        for timestamp, anomaly in timeline:
            assert isinstance(timestamp, datetime)
            assert hasattr(anomaly, 'anomaly_type')


class TestGetCriticalAndWarningAnomalies:
    """测试get_critical_anomalies和get_warning_anomalies方法"""

    def test_critical_anomalies(self, detector, versions_with_time_reversal):
        """测试获取严重异常"""
        anomalies = detector.detect_all(versions_with_time_reversal)
        critical = detector.get_critical_anomalies(anomalies)

        assert len(critical) >= 1
        for a in critical:
            assert a.severity == AnomalySeverity.CRITICAL

    def test_warning_anomalies(self, detector, versions_with_off_hours):
        """测试获取警告异常"""
        anomalies = detector.detect_all(versions_with_off_hours)
        warnings = detector.get_warning_anomalies(anomalies)

        for a in warnings:
            assert a.severity == AnomalySeverity.WARNING

    def test_all_anomalies(self, detector, versions_with_time_reversal):
        """测试获取所有异常"""
        anomalies = detector.detect_all(versions_with_time_reversal)
        all_anomalies = detector.get_all_anomalies(anomalies)

        assert len(all_anomalies) >= 1


class TestIntegration:
    """集成测试"""

    def test_full_workflow(self, detector, versions_with_time_reversal, versions_with_off_hours):
        """测试完整工作流"""
        # 合并两种异常
        all_versions = versions_with_time_reversal + versions_with_off_hours

        # 检测
        anomalies = detector.detect_all(all_versions)

        # 获取摘要
        summary = detector.get_anomaly_summary(anomalies)
        assert summary['total'] >= 3  # 至少1个时间倒流 + 2个非工作时间

        # 获取时间线
        timeline = detector.get_anomaly_timeline(anomalies)
        assert len(timeline) >= 3

        # 获取严重和警告
        critical = detector.get_critical_anomalies(anomalies)
        warnings = detector.get_warning_anomalies(anomalies)
        assert len(critical) >= 1
        assert len(warnings) >= 2
