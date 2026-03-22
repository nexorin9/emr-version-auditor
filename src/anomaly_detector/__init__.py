"""
EMR Version Control Auditor - Anomaly Detector Integrator
病历版本控制审计器 - 异常检测器整合器

整合时间异常检测器和模式异常检测器，生成统一的异常报告
"""

from typing import Dict, List, Tuple
from datetime import datetime

from src.models import (
    VersionRecord,
    Anomaly,
    TimeAnomaly,
    RushAnomaly,
    OffHoursAnomaly,
    CopyAnomaly,
    ContentReplacementAnomaly,
)
from src.anomaly_detector.time_anomalies import TimeAnomalyDetector
from src.anomaly_detector.pattern_anomalies import PatternAnomalyDetector


class AnomalyDetector:
    """
    异常检测器整合器

    整合时间异常检测器和模式异常检测器，提供统一的异常检测接口。
    """

    def __init__(self,
                 work_start: int = 8,
                 work_end: int = 18,
                 rush_threshold_minutes: int = 5,
                 similarity_threshold: float = 0.95):
        """
        初始化异常检测器整合器

        Args:
            work_start: 工作开始时间（小时，0-23），默认8点
            work_end: 工作结束时间（小时，0-23），默认18点
            rush_threshold_minutes: 突击补写的阈值时间（分钟），默认5分钟
            similarity_threshold: 相似度阈值（0-1），默认0.95
        """
        self.time_detector = TimeAnomalyDetector(
            work_start=work_start,
            work_end=work_end,
            rush_threshold_minutes=rush_threshold_minutes,
        )
        self.pattern_detector = PatternAnomalyDetector(
            similarity_threshold=similarity_threshold,
        )
        self._last_results: Dict[str, List[Anomaly]] = {}

    def detect_all(self, versions: List[VersionRecord]) -> Dict[str, List[Anomaly]]:
        """
        检测所有类型的异常

        Args:
            versions: 版本记录列表

        Returns:
            包含各类异常列表的字典，键为异常类型，值为异常列表
        """
        # 时间异常检测
        time_anomalies = self.time_detector.detect_all(versions)

        # 模式异常检测
        pattern_anomalies = self.pattern_detector.detect_all(versions)

        # 整合结果
        all_anomalies: Dict[str, List[Anomaly]] = {}
        all_anomalies.update(time_anomalies)
        all_anomalies.update(pattern_anomalies)

        self._last_results = all_anomalies
        return all_anomalies

    def get_anomaly_summary(self, anomalies: Dict[str, List[Anomaly]] = None) -> Dict[str, int]:
        """
        生成异常统计摘要

        Args:
            anomalies: 异常字典，如果为None则使用最近一次检测结果

        Returns:
            各类异常的数量统计
        """
        if anomalies is None:
            anomalies = self._last_results

        summary: Dict[str, int] = {
            'time_reversal': 0,
            'off_hours': 0,
            'rushed_modifications': 0,
            'copy_paste': 0,
            'modification_burst': 0,
            'total': 0,
        }

        # 从 time_anomalies 获取统计
        time_summary = self.time_detector.get_anomaly_summary(
            {k: v for k, v in anomalies.items()
             if k in ('time_reversal', 'off_hours', 'rushed_modifications')}
        )
        for key in ('time_reversal', 'off_hours', 'rushed_modifications'):
            if key in time_summary:
                summary[key] = time_summary[key]

        # 从 pattern_anomalies 获取统计
        pattern_summary = self.pattern_detector.get_anomaly_summary(
            {k: v for k, v in anomalies.items()
             if k in ('copy_paste', 'modification_burst')}
        )
        for key in ('copy_paste', 'modification_burst'):
            if key in pattern_summary:
                summary[key] = pattern_summary[key]

        summary['total'] = sum(summary.values())
        return summary

    def get_anomaly_timeline(self, anomalies: Dict[str, List[Anomaly]] = None
                            ) -> List[Tuple[datetime, Anomaly]]:
        """
        获取按时间排序的异常列表

        Args:
            anomalies: 异常字典，如果为None则使用最近一次检测结果

        Returns:
            按时间排序的 (时间戳, 异常) 元组列表
        """
        if anomalies is None:
            anomalies = self._last_results

        timeline: List[Tuple[datetime, Anomaly]] = []

        for anomaly_list in anomalies.values():
            for anomaly in anomaly_list:
                if anomaly.timestamp is not None:
                    timeline.append((anomaly.timestamp, anomaly))

        # 按时间排序
        timeline.sort(key=lambda x: x[0])
        return timeline

    def get_critical_anomalies(self, anomalies: Dict[str, List[Anomaly]] = None
                               ) -> List[Anomaly]:
        """
        获取所有严重程度为 CRITICAL 的异常

        Args:
            anomalies: 异常字典，如果为None则使用最近一次检测结果

        Returns:
            严重异常列表
        """
        if anomalies is None:
            anomalies = self._last_results

        critical: List[Anomaly] = []
        for anomaly_list in anomalies.values():
            for anomaly in anomaly_list:
                if anomaly.severity.value == 'critical':
                    critical.append(anomaly)
        return critical

    def get_warning_anomalies(self, anomalies: Dict[str, List[Anomaly]] = None
                              ) -> List[Anomaly]:
        """
        获取所有严重程度为 WARNING 的异常

        Args:
            anomalies: 异常字典，如果为None则使用最近一次检测结果

        Returns:
            警告异常列表
        """
        if anomalies is None:
            anomalies = self._last_results

        warnings: List[Anomaly] = []
        for anomaly_list in anomalies.values():
            for anomaly in anomaly_list:
                if anomaly.severity.value == 'warning':
                    warnings.append(anomaly)
        return warnings

    def get_all_anomalies(self, anomalies: Dict[str, List[Anomaly]] = None) -> List[Anomaly]:
        """
        获取所有异常的扁平列表

        Args:
            anomalies: 异常字典，如果为None则使用最近一次检测结果

        Returns:
            所有异常的列表
        """
        if anomalies is None:
            anomalies = self._last_results

        all_list: List[Anomaly] = []
        for anomaly_list in anomalies.values():
            all_list.extend(anomaly_list)
        return all_list
