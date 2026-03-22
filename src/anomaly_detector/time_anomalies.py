"""
EMR Version Control Auditor - Time Anomaly Detector
病历版本控制审计器 - 时间异常检测器

检测时间倒流、非工作时间修改、突击补写等时间维度异常
"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta

from src.models import (
    VersionRecord,
    TimeAnomaly,
    OffHoursAnomaly,
    RushAnomaly,
    AnomalySeverity,
    AnomalyType,
)


class TimeAnomalyDetector:
    """
    时间异常检测器

    检测以下类型的异常:
    - TIME_REVERSAL: 时间倒流（前一个版本的时间晚于后一个版本）
    - OFF_HOURS: 非工作时间修改（早8点前或晚18点后的修改）
    - RUSH_MODIFICATION: 突击补写（短时间内大量修改）
    """

    def __init__(self, work_start: int = 8, work_end: int = 18,
                 rush_threshold_minutes: int = 5):
        """
        初始化时间异常检测器

        Args:
            work_start: 工作开始时间（小时，0-23），默认8点
            work_end: 工作结束时间（小时，0-23），默认18点
            rush_threshold_minutes: 突击补写的阈值时间（分钟），默认5分钟
        """
        self.work_start = work_start
        self.work_end = work_end
        self.rush_threshold_minutes = rush_threshold_minutes

    def detect_time_reversal(self, versions: List[VersionRecord]) -> List[TimeAnomaly]:
        """
        检测时间倒流异常

        时间倒流指后创建的版本的时间戳早于先创建的版本的时间戳。
        这可能表明篡改时间或数据录入错误。

        Args:
            versions: 版本记录列表（应按时间排序或按record_id分组）

        Returns:
            检测到的时间倒流异常列表
        """
        anomalies = []

        # 按 record_id 分组
        record_groups = self._group_by_record(versions)

        for record_id, version_list in record_groups.items():
            # 构建 version_id -> VersionRecord 的映射
            version_map = {v.version_id: v for v in version_list}

            # 构建版本链（按 parent_version_id 连接）
            root_versions = [v for v in version_list if v.parent_version_id is None]

            for root in root_versions:
                # 使用栈进行深度优先遍历，检查所有分支
                stack = [root]
                visited = set()

                while stack:
                    current = stack.pop()
                    if current.version_id in visited:
                        continue
                    visited.add(current.version_id)

                    # 查找子版本（parent_version_id 指向当前版本）
                    children = [v for v in version_list
                                if v.parent_version_id == current.version_id
                                and v.version_id not in visited]

                    for child in children:
                        # 子版本的时间应该晚于父版本
                        if child.timestamp < current.timestamp:
                            anomaly = TimeAnomaly(
                                version_ids=[current.version_id, child.version_id],
                                expected=current.timestamp,
                                actual=child.timestamp,
                            )
                            anomalies.append(anomaly)
                        # 将子版本加入栈中以便继续遍历
                        stack.append(child)

        return anomalies

    def detect_off_hours(self, versions: List[VersionRecord],
                         work_start: Optional[int] = None,
                         work_end: Optional[int] = None) -> List[OffHoursAnomaly]:
        """
        检测非工作时间修改异常

        非工作时间包括:
        - 工作时间开始前（默认早8点前）
        - 工作时间结束后（默认晚18点后）
        - 周末（周六、周日）

        Args:
            versions: 版本记录列表
            work_start: 工作开始时间（小时），覆盖默认值
            work_end: 工作结束时间（小时），覆盖默认值

        Returns:
            检测到的非工作时间异常列表
        """
        anomalies = []

        start_hour = work_start if work_start is not None else self.work_start
        end_hour = work_end if work_end is not None else self.work_end

        for version in versions:
            hour = version.timestamp.hour
            weekday = version.timestamp.weekday()  # 0=Monday, 6=Sunday

            # 检查是否在工作时间外
            is_off_hours = hour < start_hour or hour >= end_hour
            # 检查是否在周末
            is_weekend = weekday >= 5  # Saturday=5, Sunday=6

            if is_off_hours or is_weekend:
                anomaly = OffHoursAnomaly(
                    version_ids=[version.version_id],
                    modification_time=version.timestamp,
                    work_start=start_hour,
                    work_end=end_hour,
                )
                anomalies.append(anomaly)

        return anomalies

    def detect_rushed_modifications(self, versions: List[VersionRecord],
                                    threshold_minutes: Optional[int] = None
                                    ) -> List[RushAnomaly]:
        """
        检测突击补写异常

        突击补写指在极短时间内发生大量修改，可能表明:
        - 代写病历
        - 事后补写
        - 批量复制粘贴

        Args:
            versions: 版本记录列表
            threshold_minutes: 时间窗口阈值（分钟），覆盖默认值

        Returns:
            检测到的突击补写异常列表
        """
        anomalies = []
        threshold = threshold_minutes if threshold_minutes is not None else self.rush_threshold_minutes

        # 按 record_id 分组
        record_groups = self._group_by_record(versions)

        for record_id, version_list in record_groups.items():
            if len(version_list) < 2:
                continue

            # 按时间排序
            sorted_versions = sorted(version_list, key=lambda v: v.timestamp)

            # 滑动窗口检测
            i = 0
            while i < len(sorted_versions):
                window_start = sorted_versions[i]
                j = i + 1
                window_versions = [window_start]

                # 扩展窗口直到超过阈值
                while j < len(sorted_versions):
                    time_diff = (sorted_versions[j].timestamp - window_start.timestamp).total_seconds() / 60
                    if time_diff <= threshold:
                        window_versions.append(sorted_versions[j])
                        j += 1
                    else:
                        break

                # 如果窗口内有超过1个版本，且时间跨度内修改次数过多
                if len(window_versions) >= 3:
                    lines_changed = self._estimate_lines_changed(window_versions)

                    anomaly = RushAnomaly(
                        version_ids=[v.version_id for v in window_versions],
                        time_window=threshold,
                        mod_count=len(window_versions),
                        lines=lines_changed,
                        timestamp=window_start.timestamp,
                    )
                    anomalies.append(anomaly)

                # 移动窗口起始点
                i += 1

        return anomalies

    def _group_by_record(self, versions: List[VersionRecord]) -> Dict[str, List[VersionRecord]]:
        """按 record_id 分组版本"""
        groups: Dict[str, List[VersionRecord]] = {}
        for version in versions:
            if version.record_id not in groups:
                groups[version.record_id] = []
            groups[version.record_id].append(version)
        return groups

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

    def detect_all(self, versions: List[VersionRecord]) -> Dict[str, List]:
        """
        检测所有类型的时间异常

        Args:
            versions: 版本记录列表

        Returns:
            包含各类异常列表的字典
        """
        return {
            'time_reversal': self.detect_time_reversal(versions),
            'off_hours': self.detect_off_hours(versions),
            'rushed_modifications': self.detect_rushed_modifications(versions),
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
            'time_reversal': len(anomalies.get('time_reversal', [])),
            'off_hours': len(anomalies.get('off_hours', [])),
            'rushed_modifications': len(anomalies.get('rushed_modifications', [])),
            'total': sum(len(v) for v in anomalies.values()),
        }
