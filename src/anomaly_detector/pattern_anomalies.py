"""
EMR Version Control Auditor - Pattern Anomaly Detector
病历版本控制审计器 - 模式异常检测器

检测复制粘贴模式和异常修改模式
"""

from typing import List, Dict, Optional
from datetime import datetime

from src.models import (
    VersionRecord,
    CopyAnomaly,
    ContentReplacementAnomaly,
    RushAnomaly,
    AnomalySeverity,
    AnomalyType,
)
from src.diff_engine import DiffEngine


class PatternAnomalyDetector:
    """
    模式异常检测器

    检测以下类型的异常:
    - COPY_PASTE: 大量复制（高度相似的连续版本）
    - CONTENT_REPLACEMENT: 内容替换（大规模内容替换）
    - MODIFICATION_BURST: 修改爆发（单个作者短时间内大量修改）
    """

    # 连续版本相似度阈值，超过此值认为是复制粘贴
    DEFAULT_SIMILARITY_THRESHOLD = 0.95

    # 连续版本数阈值，超过此数量认为是异常复制
    DEFAULT_CONSECUTIVE_COUNT = 3

    def __init__(self, similarity_threshold: float = DEFAULT_SIMILARITY_THRESHOLD,
                 consecutive_count: int = DEFAULT_CONSECUTIVE_COUNT):
        """
        初始化模式异常检测器

        Args:
            similarity_threshold: 相似度阈值（0-1），默认0.95
            consecutive_count: 连续高相似度版本数量阈值，默认3
        """
        self.similarity_threshold = similarity_threshold
        self.consecutive_count = consecutive_count
        self.diff_engine = DiffEngine()

    def detect_copy_paste(self, versions: List[VersionRecord]) -> List[CopyAnomaly]:
        """
        检测大量复制粘贴异常

        当连续多个版本的相似度都非常高时，可能表明复制粘贴行为。

        Args:
            versions: 版本记录列表

        Returns:
            检测到的复制粘贴异常列表
        """
        anomalies = []

        # 按 record_id 分组
        record_groups = self._group_by_record(versions)

        for record_id, version_list in record_groups.items():
            if len(version_list) < 2:
                continue

            # 按时间排序
            sorted_versions = sorted(version_list, key=lambda v: v.timestamp)

            # 检测连续高相似度版本
            consecutive_versions = []
            consecutive_indices = []

            for i in range(len(sorted_versions) - 1):
                v1 = sorted_versions[i]
                v2 = sorted_versions[i + 1]

                similarity = DiffEngine.similarity(v1, v2)

                if similarity >= self.similarity_threshold:
                    if not consecutive_versions:
                        consecutive_versions = [v1, v2]
                        consecutive_indices = [i, i + 1]
                    else:
                        consecutive_versions.append(v2)
                        consecutive_indices.append(i + 1)
                else:
                    # 检查是否形成异常
                    if len(consecutive_versions) >= self.consecutive_count:
                        avg_similarity = self._calculate_avg_similarity(consecutive_versions)
                        anomaly = CopyAnomaly(
                            version_ids=[v.version_id for v in consecutive_versions],
                            similarity=avg_similarity,
                            versions_count=len(consecutive_versions),
                        )
                        anomalies.append(anomaly)
                    consecutive_versions = []
                    consecutive_indices = []

            # 处理末尾的连续版本
            if len(consecutive_versions) >= self.consecutive_count:
                avg_similarity = self._calculate_avg_similarity(consecutive_versions)
                anomaly = CopyAnomaly(
                    version_ids=[v.version_id for v in consecutive_versions],
                    similarity=avg_similarity,
                    versions_count=len(consecutive_versions),
                )
                anomalies.append(anomaly)

        return anomalies

    def detect_content_replacement(self, v1: VersionRecord, v2: VersionRecord,
                                   similarity_threshold: float = 0.95) -> bool:
        """
        检测内容替换异常

        当两个版本之间的相似度低于阈值时，可能表明发生了大规模内容替换。

        Args:
            v1: 源版本
            v2: 目标版本
            similarity_threshold: 相似度阈值（0-1），默认0.95

        Returns:
            如果检测到内容替换返回True，否则返回False
        """
        similarity = DiffEngine.similarity(v1, v2)
        return similarity < similarity_threshold

    def detect_modification_burst(self, author_versions: List[VersionRecord],
                                  burst_threshold: int = 5,
                                  time_window_minutes: int = 60) -> List[RushAnomaly]:
        """
        检测单个作者短时间内大量修改的异常

        当某个作者在短时间内提交大量修改时，可能表明异常行为。

        Args:
            author_versions: 某个作者的所有版本记录（应按时间排序）
            burst_threshold: 爆发阈值（此时间窗口内的修改次数超过此值认为是异常），默认5
            time_window_minutes: 时间窗口（分钟），默认60

        Returns:
            检测到的修改爆发异常列表
        """
        anomalies = []

        if len(author_versions) < 2:
            return anomalies

        # 按时间排序
        sorted_versions = sorted(author_versions, key=lambda v: v.timestamp)

        # 使用滑动窗口检测
        i = 0
        while i < len(sorted_versions):
            window_start = sorted_versions[i]
            window_versions = [window_start]
            window_start_time = window_start.timestamp

            j = i + 1
            while j < len(sorted_versions):
                time_diff = (sorted_versions[j].timestamp - window_start_time).total_seconds() / 60
                if time_diff <= time_window_minutes:
                    window_versions.append(sorted_versions[j])
                    j += 1
                else:
                    break

            # 检查是否超过阈值
            if len(window_versions) >= burst_threshold:
                # 估算变化的行数
                lines_changed = self._estimate_lines_changed(window_versions)

                anomaly = RushAnomaly(
                    version_ids=[v.version_id for v in window_versions],
                    time_window=time_window_minutes,
                    mod_count=len(window_versions),
                    lines=lines_changed,
                    timestamp=window_start_time,
                )
                anomalies.append(anomaly)

            i += 1

        return anomalies

    def detect_all(self, versions: List[VersionRecord]) -> Dict[str, List]:
        """
        检测所有类型的模式异常

        Args:
            versions: 版本记录列表

        Returns:
            包含各类异常列表的字典
        """
        # 检测复制粘贴
        copy_paste_anomalies = self.detect_copy_paste(versions)

        # 按作者分组，检测修改爆发
        author_groups = self._group_by_author(versions)
        burst_anomalies = []
        for author_id, author_versions in author_groups.items():
            bursts = self.detect_modification_burst(author_versions)
            burst_anomalies.extend(bursts)

        return {
            'copy_paste': copy_paste_anomalies,
            'modification_burst': burst_anomalies,
        }

    def get_anomaly_summary(self, anomalies: Dict[str, List]) -> Dict[str, int]:
        """
        生成异常统计摘要

        Args:
            anomalies: detect_all 返回的异常字典

        Returns:
            各类异常的数量统计
        """
        return {
            'copy_paste': len(anomalies.get('copy_paste', [])),
            'modification_burst': len(anomalies.get('modification_burst', [])),
            'total': sum(len(v) for v in anomalies.values()),
        }

    def _group_by_record(self, versions: List[VersionRecord]) -> Dict[str, List[VersionRecord]]:
        """按 record_id 分组版本"""
        groups: Dict[str, List[VersionRecord]] = {}
        for version in versions:
            if version.record_id not in groups:
                groups[version.record_id] = []
            groups[version.record_id].append(version)
        return groups

    def _group_by_author(self, versions: List[VersionRecord]) -> Dict[str, List[VersionRecord]]:
        """按 author_id 分组版本"""
        groups: Dict[str, List[VersionRecord]] = {}
        for version in versions:
            if version.author_id not in groups:
                groups[version.author_id] = []
            groups[version.author_id].append(version)
        return groups

    def _calculate_avg_similarity(self, versions: List[VersionRecord]) -> float:
        """计算连续版本列表的平均相似度"""
        if len(versions) < 2:
            return 1.0

        total_similarity = 0.0
        count = 0

        for i in range(len(versions) - 1):
            similarity = DiffEngine.similarity(versions[i], versions[i + 1])
            total_similarity += similarity
            count += 1

        return total_similarity / count if count > 0 else 1.0

    def _estimate_lines_changed(self, versions: List[VersionRecord]) -> int:
        """估算版本列表的总变化行数"""
        total = 0
        for i in range(len(versions) - 1):
            v1_content = versions[i].content_snapshot or ""
            v2_content = versions[i + 1].content_snapshot or ""
            lines1 = v1_content.count('\n') + (1 if v1_content else 0)
            lines2 = v2_content.count('\n') + (1 if v2_content else 0)
            total += abs(lines2 - lines1)
        return total
