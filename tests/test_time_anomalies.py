"""
EMR Version Control Auditor - Time Anomaly Detector Tests
病历版本控制审计器 - 时间异常检测器单元测试
"""

import pytest
from datetime import datetime

from src.anomaly_detector.time_anomalies import TimeAnomalyDetector
from src.models import VersionRecord, TimeAnomaly, OffHoursAnomaly, RushAnomaly


@pytest.fixture
def time_detector():
    """创建TimeAnomalyDetector实例"""
    return TimeAnomalyDetector(work_start=8, work_end=18, rush_threshold_minutes=5)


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
def time_reversal_versions():
    """创建包含时间倒流的版本序列"""
    return [
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v1",
            timestamp=datetime(2024, 1, 15, 10, 0, 0),
            author_id="A001", author_name="张三",
            content_snapshot="第一行",
            parent_version_id=None
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v2",
            timestamp=datetime(2024, 1, 15, 9, 0, 0),  # 时间倒流
            author_id="A001", author_name="张三",
            content_snapshot="第一行\n第二行",
            parent_version_id="v1"
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v3",
            timestamp=datetime(2024, 1, 15, 11, 0, 0),
            author_id="A001", author_name="张三",
            content_snapshot="第一行\n第二行\n第三行",
            parent_version_id="v2"
        ),
    ]


@pytest.fixture
def off_hours_versions():
    """创建包含非工作时间修改的版本"""
    return [
        # 工作时间内的修改
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v1",
            timestamp=datetime(2024, 1, 15, 10, 0, 0),
            author_id="A001", author_name="张三",
            content_snapshot="第一行",
            parent_version_id=None
        ),
        # 早上8点前
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v2",
            timestamp=datetime(2024, 1, 15, 7, 30, 0),
            author_id="A001", author_name="张三",
            content_snapshot="第一行\n第二行",
            parent_version_id="v1"
        ),
        # 晚上18点后
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v3",
            timestamp=datetime(2024, 1, 15, 20, 0, 0),
            author_id="A001", author_name="张三",
            content_snapshot="第一行\n第二行\n第三行",
            parent_version_id="v2"
        ),
        # 周末
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v4",
            timestamp=datetime(2024, 1, 13, 10, 0, 0),  # 周六
            author_id="A001", author_name="张三",
            content_snapshot="第一行\n第二行\n第三行\n第四行",
            parent_version_id="v3"
        ),
    ]


@pytest.fixture
def rush_modification_versions():
    """创建包含突击补写的版本"""
    return [
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v1",
            timestamp=datetime(2024, 1, 15, 9, 0, 0),
            author_id="A001", author_name="张三",
            content_snapshot="第1行",
            parent_version_id=None
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v2",
            timestamp=datetime(2024, 1, 15, 9, 1, 0),  # 1分钟后
            author_id="A001", author_name="张三",
            content_snapshot="第1行\n第2行",
            parent_version_id="v1"
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v3",
            timestamp=datetime(2024, 1, 15, 9, 2, 0),  # 2分钟后
            author_id="A001", author_name="张三",
            content_snapshot="第1行\n第2行\n第3行",
            parent_version_id="v2"
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v4",
            timestamp=datetime(2024, 1, 15, 9, 3, 0),  # 3分钟后
            author_id="A001", author_name="张三",
            content_snapshot="第1行\n第2行\n第3行\n第4行",
            parent_version_id="v3"
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v5",
            timestamp=datetime(2024, 1, 15, 9, 10, 0),  # 10分钟后，正常间隔
            author_id="A001", author_name="张三",
            content_snapshot="第1行\n第2行\n第3行\n第4行\n第5行",
            parent_version_id="v4"
        ),
    ]


class TestTimeReversalDetection:
    """测试时间倒流检测"""

    def test_detect_no_reversal(self, time_detector, normal_versions):
        """测试正常时间序列无异常"""
        anomalies = time_detector.detect_time_reversal(normal_versions)
        assert len(anomalies) == 0

    def test_detect_time_reversal(self, time_detector, time_reversal_versions):
        """测试检测时间倒流"""
        anomalies = time_detector.detect_time_reversal(time_reversal_versions)
        assert len(anomalies) == 1
        assert isinstance(anomalies[0], TimeAnomaly)
        assert anomalies[0].anomaly_type.value == "time_reversal"

    def test_time_reversal_severity(self, time_detector, time_reversal_versions):
        """测试时间倒流的严重程度判断"""
        anomalies = time_detector.detect_time_reversal(time_reversal_versions)
        # 倒流1小时以上应该是CRITICAL
        assert anomalies[0].severity.value in ["warning", "critical"]

    def test_multiple_record_ids(self, time_detector):
        """测试多病历记录的时间倒流检测"""
        versions = [
            # R001 有时间倒流
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v1",
                timestamp=datetime(2024, 1, 15, 10, 0, 0),
                author_id="A001", author_name="张三",
                content_snapshot="内容",
                parent_version_id=None
            ),
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v2",
                timestamp=datetime(2024, 1, 15, 9, 0, 0),  # 倒流
                author_id="A001", author_name="张三",
                content_snapshot="内容2",
                parent_version_id="v1"
            ),
            # R002 正常
            VersionRecord(
                patient_id="P001", record_id="R002", version_id="v3",
                timestamp=datetime(2024, 1, 15, 10, 0, 0),
                author_id="A001", author_name="张三",
                content_snapshot="内容",
                parent_version_id=None
            ),
            VersionRecord(
                patient_id="P001", record_id="R002", version_id="v4",
                timestamp=datetime(2024, 1, 15, 11, 0, 0),
                author_id="A001", author_name="张三",
                content_snapshot="内容2",
                parent_version_id="v3"
            ),
        ]
        anomalies = time_detector.detect_time_reversal(versions)
        assert len(anomalies) == 1


class TestOffHoursDetection:
    """测试非工作时间检测"""

    def test_detect_no_off_hours(self, time_detector, normal_versions):
        """测试正常工作时间内无异常"""
        anomalies = time_detector.detect_off_hours(normal_versions)
        assert len(anomalies) == 0

    def test_detect_off_hours_early_morning(self, time_detector):
        """测试检测早上非工作时间"""
        versions = [
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v1",
                timestamp=datetime(2024, 1, 15, 7, 0, 0),
                author_id="A001", author_name="张三",
                content_snapshot="内容",
                parent_version_id=None
            ),
        ]
        anomalies = time_detector.detect_off_hours(versions)
        assert len(anomalies) == 1
        assert isinstance(anomalies[0], OffHoursAnomaly)

    def test_detect_off_hours_late_night(self, time_detector):
        """测试检测晚上非工作时间"""
        versions = [
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v1",
                timestamp=datetime(2024, 1, 15, 20, 0, 0),
                author_id="A001", author_name="张三",
                content_snapshot="内容",
                parent_version_id=None
            ),
        ]
        anomalies = time_detector.detect_off_hours(versions)
        assert len(anomalies) == 1
        assert anomalies[0].anomaly_type.value == "off_hours"

    def test_detect_off_hours_weekend(self, time_detector):
        """测试检测周末修改"""
        # 2024-01-13 是周六
        versions = [
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v1",
                timestamp=datetime(2024, 1, 13, 10, 0, 0),
                author_id="A001", author_name="张三",
                content_snapshot="内容",
                parent_version_id=None
            ),
        ]
        anomalies = time_detector.detect_off_hours(versions)
        assert len(anomalies) == 1

    def test_custom_work_hours(self, time_detector):
        """测试自定义工作时间"""
        versions = [
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v1",
                timestamp=datetime(2024, 1, 15, 8, 0, 0),
                author_id="A001", author_name="张三",
                content_snapshot="内容",
                parent_version_id=None
            ),
        ]
        # 工作时间设为9-18，则8点应该是off-hours
        anomalies = time_detector.detect_off_hours(versions, work_start=9, work_end=18)
        assert len(anomalies) == 1


class TestRushModificationDetection:
    """测试突击补写检测"""

    def test_detect_no_rush(self, time_detector, normal_versions):
        """测试正常时间间隔无异常"""
        anomalies = time_detector.detect_rushed_modifications(normal_versions)
        assert len(anomalies) == 0

    def test_detect_rush_modification(self, time_detector, rush_modification_versions):
        """测试检测突击补写"""
        anomalies = time_detector.detect_rushed_modifications(rush_modification_versions)
        # 4次修改在5分钟内
        assert len(anomalies) >= 1
        assert isinstance(anomalies[0], RushAnomaly)

    def test_rush_threshold_override(self, time_detector, rush_modification_versions):
        """测试阈值覆盖"""
        # 设置更大的阈值，应该检测到更多
        anomalies = time_detector.detect_rushed_modifications(
            rush_modification_versions,
            threshold_minutes=15
        )
        # v1到v5都在10分钟内
        assert len(anomalies) >= 1

    def test_rush_multiple_records(self, time_detector):
        """测试多病历记录的突击补写检测"""
        versions = [
            # R001: 短时间内多次修改
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v1",
                timestamp=datetime(2024, 1, 15, 9, 0, 0),
                author_id="A001", author_name="张三",
                content_snapshot="内容1",
                parent_version_id=None
            ),
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v2",
                timestamp=datetime(2024, 1, 15, 9, 1, 0),
                author_id="A001", author_name="张三",
                content_snapshot="内容2",
                parent_version_id="v1"
            ),
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v3",
                timestamp=datetime(2024, 1, 15, 9, 2, 0),
                author_id="A001", author_name="张三",
                content_snapshot="内容3",
                parent_version_id="v2"
            ),
            # R002: 正常间隔
            VersionRecord(
                patient_id="P001", record_id="R002", version_id="v4",
                timestamp=datetime(2024, 1, 15, 9, 0, 0),
                author_id="A001", author_name="张三",
                content_snapshot="内容1",
                parent_version_id=None
            ),
            VersionRecord(
                patient_id="P001", record_id="R002", version_id="v5",
                timestamp=datetime(2024, 1, 15, 10, 0, 0),
                author_id="A001", author_name="张三",
                content_snapshot="内容2",
                parent_version_id="v4"
            ),
        ]
        anomalies = time_detector.detect_rushed_modifications(versions)
        assert len(anomalies) >= 1


class TestDetectAll:
    """测试综合检测"""

    def test_detect_all_combined(self, time_detector, time_reversal_versions,
                                  off_hours_versions, rush_modification_versions):
        """测试综合检测所有异常"""
        # 合并所有测试数据
        all_versions = time_reversal_versions + off_hours_versions + rush_modification_versions

        anomalies = time_detector.detect_all(all_versions)

        assert 'time_reversal' in anomalies
        assert 'off_hours' in anomalies
        assert 'rushed_modifications' in anomalies

    def test_anomaly_summary(self, time_detector, time_reversal_versions):
        """测试异常统计摘要"""
        anomalies = time_detector.detect_all(time_reversal_versions)
        summary = time_detector.get_anomaly_summary(anomalies)

        assert 'time_reversal' in summary
        assert 'off_hours' in summary
        assert 'rushed_modifications' in summary
        assert 'total' in summary
        assert summary['total'] == sum([
            summary['time_reversal'],
            summary['off_hours'],
            summary['rushed_modifications'],
        ])


class TestEdgeCases:
    """测试边界情况"""

    def test_empty_versions(self, time_detector):
        """测试空版本列表"""
        anomalies = time_detector.detect_time_reversal([])
        assert len(anomalies) == 0

        anomalies = time_detector.detect_off_hours([])
        assert len(anomalies) == 0

        anomalies = time_detector.detect_rushed_modifications([])
        assert len(anomalies) == 0

    def test_single_version(self, time_detector):
        """测试单个版本"""
        versions = [
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v1",
                timestamp=datetime(2024, 1, 15, 10, 0, 0),
                author_id="A001", author_name="张三",
                content_snapshot="内容",
                parent_version_id=None
            ),
        ]
        anomalies = time_detector.detect_time_reversal(versions)
        assert len(anomalies) == 0

        anomalies = time_detector.detect_rushed_modifications(versions)
        assert len(anomalies) == 0

    def test_same_timestamp(self, time_detector):
        """测试相同时间戳（无异常）"""
        versions = [
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v1",
                timestamp=datetime(2024, 1, 15, 10, 0, 0),
                author_id="A001", author_name="张三",
                content_snapshot="内容1",
                parent_version_id=None
            ),
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v2",
                timestamp=datetime(2024, 1, 15, 10, 0, 0),  # 相同时间
                author_id="A001", author_name="张三",
                content_snapshot="内容2",
                parent_version_id="v1"
            ),
        ]
        anomalies = time_detector.detect_time_reversal(versions)
        # 相同时间不是倒流
        assert len(anomalies) == 0
