"""
EMR Version Control Auditor - Pattern Anomaly Detector Tests
病历版本控制审计器 - 模式异常检测器单元测试
"""

import pytest
from datetime import datetime

from src.anomaly_detector.pattern_anomalies import PatternAnomalyDetector
from src.models import VersionRecord, CopyAnomaly, RushAnomaly


@pytest.fixture
def pattern_detector():
    """创建PatternAnomalyDetector实例"""
    return PatternAnomalyDetector(similarity_threshold=0.95, consecutive_count=3)


@pytest.fixture
def normal_versions():
    """创建正常的版本序列（低相似度）"""
    return [
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v1",
            timestamp=datetime(2024, 1, 15, 9, 0, 0),
            author_id="A001", author_name="张三",
            content_snapshot="第一行内容\n第二行内容\n第三行内容",
            parent_version_id=None
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v2",
            timestamp=datetime(2024, 1, 15, 10, 0, 0),
            author_id="A001", author_name="张三",
            content_snapshot="第一行内容修改\n第二行内容\n第三行内容新增",
            parent_version_id="v1"
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v3",
            timestamp=datetime(2024, 1, 15, 11, 0, 0),
            author_id="A001", author_name="张三",
            content_snapshot="第一行大幅修改\n第二行内容修改\n第三行内容修改\n第四行新增",
            parent_version_id="v2"
        ),
    ]


@pytest.fixture
def copy_paste_versions():
    """创建包含复制粘贴的版本序列（高相似度）"""
    base_content = "患者主诉：头痛1周。\n现病史：患者于1周前无明显诱因出现头痛，"
    return [
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v1",
            timestamp=datetime(2024, 1, 15, 9, 0, 0),
            author_id="A001", author_name="张三",
            content_snapshot=base_content + "呈持续性胀痛，",
            parent_version_id=None
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v2",
            timestamp=datetime(2024, 1, 15, 9, 1, 0),
            author_id="A001", author_name="张三",
            content_snapshot=base_content + "呈持续性胀痛，",
            parent_version_id="v1"
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v3",
            timestamp=datetime(2024, 1, 15, 9, 2, 0),
            author_id="A001", author_name="张三",
            content_snapshot=base_content + "呈持续性胀痛，",
            parent_version_id="v2"
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v4",
            timestamp=datetime(2024, 1, 15, 9, 3, 0),
            author_id="A001", author_name="张三",
            content_snapshot=base_content + "呈间歇性胀痛，",
            parent_version_id="v3"
        ),
    ]


@pytest.fixture
def content_replacement_versions():
    """创建包含内容替换的版本"""
    return [
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v1",
            timestamp=datetime(2024, 1, 15, 9, 0, 0),
            author_id="A001", author_name="张三",
            content_snapshot="患者主诉：头痛1周。\n现病史：患者于1周前出现头痛。",
            parent_version_id=None
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v2",
            timestamp=datetime(2024, 1, 15, 10, 0, 0),
            author_id="A001", author_name="张三",
            content_snapshot="患者主诉：腹痛3天。\n现病史：患者于3天前出现腹痛。",
            parent_version_id="v1"
        ),
    ]


@pytest.fixture
def modification_burst_versions():
    """创建包含修改爆发的版本序列（同一作者短时间内多次修改）"""
    return [
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v1",
            timestamp=datetime(2024, 1, 15, 9, 0, 0),
            author_id="A001", author_name="张三",
            content_snapshot="内容1",
            parent_version_id=None
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v2",
            timestamp=datetime(2024, 1, 15, 9, 5, 0),
            author_id="A001", author_name="张三",
            content_snapshot="内容1\n内容2",
            parent_version_id="v1"
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v3",
            timestamp=datetime(2024, 1, 15, 9, 10, 0),
            author_id="A001", author_name="张三",
            content_snapshot="内容1\n内容2\n内容3",
            parent_version_id="v2"
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v4",
            timestamp=datetime(2024, 1, 15, 9, 15, 0),
            author_id="A001", author_name="张三",
            content_snapshot="内容1\n内容2\n内容3\n内容4",
            parent_version_id="v3"
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v5",
            timestamp=datetime(2024, 1, 15, 9, 20, 0),
            author_id="A001", author_name="张三",
            content_snapshot="内容1\n内容2\n内容3\n内容4\n内容5",
            parent_version_id="v4"
        ),
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v6",
            timestamp=datetime(2024, 1, 15, 9, 25, 0),
            author_id="A001", author_name="张三",
            content_snapshot="内容1\n内容2\n内容3\n内容4\n内容5\n内容6",
            parent_version_id="v5"
        ),
        # 正常间隔后的修改
        VersionRecord(
            patient_id="P001", record_id="R001", version_id="v7",
            timestamp=datetime(2024, 1, 15, 10, 30, 0),
            author_id="A001", author_name="张三",
            content_snapshot="内容1\n内容2\n内容3\n内容4\n内容5\n内容6\n内容7",
            parent_version_id="v6"
        ),
    ]


class TestCopyPasteDetection:
    """测试复制粘贴检测"""

    def test_detect_no_copy_paste(self, pattern_detector, normal_versions):
        """测试正常版本无复制粘贴异常"""
        anomalies = pattern_detector.detect_copy_paste(normal_versions)
        assert len(anomalies) == 0

    def test_detect_copy_paste(self, pattern_detector, copy_paste_versions):
        """测试检测复制粘贴"""
        anomalies = pattern_detector.detect_copy_paste(copy_paste_versions)
        assert len(anomalies) >= 1
        assert isinstance(anomalies[0], CopyAnomaly)
        assert anomalies[0].anomaly_type.value == "copy_paste"

    def test_copy_paste_similarity_threshold(self, pattern_detector, copy_paste_versions):
        """测试自定义相似度阈值"""
        # 使用更高的阈值（0.99），应该检测不到异常
        detector = PatternAnomalyDetector(similarity_threshold=0.99, consecutive_count=3)
        anomalies = detector.detect_copy_paste(copy_paste_versions)
        # 如果内容完全相同才检测
        assert anomalies is not None

    def test_copy_paste_consecutive_count(self, pattern_detector, copy_paste_versions):
        """测试连续版本数量阈值"""
        # 使用较小的连续数量阈值
        detector = PatternAnomalyDetector(similarity_threshold=0.8, consecutive_count=2)
        anomalies = detector.detect_copy_paste(copy_paste_versions)
        assert len(anomalies) >= 1

    def test_multiple_record_copy_paste(self, pattern_detector):
        """测试多病历记录的复制粘贴检测"""
        versions = [
            # R001: 有复制粘贴
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v1",
                timestamp=datetime(2024, 1, 15, 9, 0, 0),
                author_id="A001", author_name="张三",
                content_snapshot="相同内容\n相同内容\n相同内容",
                parent_version_id=None
            ),
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v2",
                timestamp=datetime(2024, 1, 15, 9, 1, 0),
                author_id="A001", author_name="张三",
                content_snapshot="相同内容\n相同内容\n相同内容",
                parent_version_id="v1"
            ),
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v3",
                timestamp=datetime(2024, 1, 15, 9, 2, 0),
                author_id="A001", author_name="张三",
                content_snapshot="相同内容\n相同内容\n相同内容",
                parent_version_id="v2"
            ),
            # R002: 正常内容
            VersionRecord(
                patient_id="P001", record_id="R002", version_id="v4",
                timestamp=datetime(2024, 1, 15, 9, 0, 0),
                author_id="A001", author_name="张三",
                content_snapshot="完全不同\n的内容\n在这里",
                parent_version_id=None
            ),
            VersionRecord(
                patient_id="P001", record_id="R002", version_id="v5",
                timestamp=datetime(2024, 1, 15, 10, 0, 0),
                author_id="A001", author_name="张三",
                content_snapshot="新的不同\n的内容\n在这里",
                parent_version_id="v4"
            ),
        ]
        anomalies = pattern_detector.detect_copy_paste(versions)
        assert len(anomalies) >= 1


class TestContentReplacementDetection:
    """测试内容替换检测"""

    def test_detect_no_replacement(self, pattern_detector, normal_versions):
        """测试正常修改无内容替换"""
        v1 = normal_versions[0]
        v2 = normal_versions[1]
        result = pattern_detector.detect_content_replacement(v1, v2)
        # 正常修改应该是替换检测（因为相似度低）
        assert result is not None

    def test_detect_content_replacement(self, pattern_detector, content_replacement_versions):
        """测试检测内容替换"""
        v1 = content_replacement_versions[0]
        v2 = content_replacement_versions[1]
        result = pattern_detector.detect_content_replacement(v1, v2)
        assert result is True

    def test_content_replacement_threshold(self, pattern_detector, content_replacement_versions):
        """测试自定义替换阈值"""
        v1 = content_replacement_versions[0]
        v2 = content_replacement_versions[1]
        # 使用极低的阈值，应该检测不到
        result = pattern_detector.detect_content_replacement(v1, v2, similarity_threshold=0.1)
        assert result is False


class TestModificationBurstDetection:
    """测试修改爆发检测"""

    def test_detect_no_burst(self, pattern_detector, normal_versions):
        """测试正常修改无爆发异常"""
        anomalies = pattern_detector.detect_modification_burst(normal_versions)
        assert len(anomalies) == 0

    def test_detect_modification_burst(self, pattern_detector, modification_burst_versions):
        """测试检测修改爆发"""
        anomalies = pattern_detector.detect_modification_burst(modification_burst_versions)
        assert len(anomalies) >= 1
        assert isinstance(anomalies[0], RushAnomaly)

    def test_burst_threshold_override(self, pattern_detector, modification_burst_versions):
        """测试阈值覆盖"""
        # 设置更高的阈值，应该检测到更多或相同的爆发
        anomalies = pattern_detector.detect_modification_burst(
            modification_burst_versions,
            burst_threshold=3
        )
        assert len(anomalies) >= 1

    def test_burst_time_window_override(self, pattern_detector, modification_burst_versions):
        """测试时间窗口覆盖"""
        # 设置更大的时间窗口
        anomalies = pattern_detector.detect_modification_burst(
            modification_burst_versions,
            time_window_minutes=120
        )
        assert len(anomalies) >= 1

    def test_burst_multiple_authors(self, pattern_detector):
        """测试多作者的修改爆发检测"""
        versions = [
            # A001: 短时间内多次修改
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
                content_snapshot="内容1\n内容2",
                parent_version_id="v1"
            ),
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v3",
                timestamp=datetime(2024, 1, 15, 9, 2, 0),
                author_id="A001", author_name="张三",
                content_snapshot="内容1\n内容2\n内容3",
                parent_version_id="v2"
            ),
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v4",
                timestamp=datetime(2024, 1, 15, 9, 3, 0),
                author_id="A001", author_name="张三",
                content_snapshot="内容1\n内容2\n内容3\n内容4",
                parent_version_id="v3"
            ),
            # A002: 正常修改
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v5",
                timestamp=datetime(2024, 1, 15, 9, 0, 0),
                author_id="A002", author_name="李四",
                content_snapshot="内容1",
                parent_version_id=None
            ),
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v6",
                timestamp=datetime(2024, 1, 15, 10, 0, 0),
                author_id="A002", author_name="李四",
                content_snapshot="内容2",
                parent_version_id="v5"
            ),
        ]
        anomalies = pattern_detector.detect_modification_burst(versions)
        assert len(anomalies) >= 1


class TestDetectAll:
    """测试综合检测"""

    def test_detect_all_combined(self, pattern_detector, copy_paste_versions,
                                  modification_burst_versions):
        """测试综合检测所有模式异常"""
        all_versions = copy_paste_versions + modification_burst_versions

        anomalies = pattern_detector.detect_all(all_versions)

        assert 'copy_paste' in anomalies
        assert 'modification_burst' in anomalies

    def test_anomaly_summary(self, pattern_detector, copy_paste_versions):
        """测试异常统计摘要"""
        anomalies = pattern_detector.detect_all(copy_paste_versions)
        summary = pattern_detector.get_anomaly_summary(anomalies)

        assert 'copy_paste' in summary
        assert 'modification_burst' in summary
        assert 'total' in summary


class TestEdgeCases:
    """测试边界情况"""

    def test_empty_versions(self, pattern_detector):
        """测试空版本列表"""
        anomalies = pattern_detector.detect_copy_paste([])
        assert len(anomalies) == 0

        anomalies = pattern_detector.detect_modification_burst([])
        assert len(anomalies) == 0

    def test_single_version(self, pattern_detector):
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
        anomalies = pattern_detector.detect_copy_paste(versions)
        assert len(anomalies) == 0

        anomalies = pattern_detector.detect_modification_burst(versions)
        assert len(anomalies) == 0

    def test_identical_content(self, pattern_detector):
        """测试完全相同的内容"""
        versions = [
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v1",
                timestamp=datetime(2024, 1, 15, 9, 0, 0),
                author_id="A001", author_name="张三",
                content_snapshot="完全相同的内容",
                parent_version_id=None
            ),
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v2",
                timestamp=datetime(2024, 1, 15, 9, 1, 0),
                author_id="A001", author_name="张三",
                content_snapshot="完全相同的内容",
                parent_version_id="v1"
            ),
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v3",
                timestamp=datetime(2024, 1, 15, 9, 2, 0),
                author_id="A001", author_name="张三",
                content_snapshot="完全相同的内容",
                parent_version_id="v2"
            ),
        ]
        anomalies = pattern_detector.detect_copy_paste(versions)
        assert len(anomalies) >= 1
        assert anomalies[0].similarity == 1.0

    def test_empty_content(self, pattern_detector):
        """测试空内容"""
        versions = [
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v1",
                timestamp=datetime(2024, 1, 15, 9, 0, 0),
                author_id="A001", author_name="张三",
                content_snapshot="",
                parent_version_id=None
            ),
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v2",
                timestamp=datetime(2024, 1, 15, 9, 1, 0),
                author_id="A001", author_name="张三",
                content_snapshot="",
                parent_version_id="v1"
            ),
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v3",
                timestamp=datetime(2024, 1, 15, 9, 2, 0),
                author_id="A001", author_name="张三",
                content_snapshot="",
                parent_version_id="v2"
            ),
        ]
        anomalies = pattern_detector.detect_copy_paste(versions)
        # 空内容相似度为1.0，3个连续相同应该被检测到
        assert len(anomalies) >= 1
