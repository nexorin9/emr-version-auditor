"""
EMR Version Control Auditor - Data Models
病历版本控制审计器 - 数据模型定义
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any


class AnomalySeverity(Enum):
    """异常严重程度"""
    WARNING = "warning"
    CRITICAL = "critical"


class AnomalyType(Enum):
    """异常类型"""
    TIME_REVERSAL = "time_reversal"       # 时间倒流
    RUSH_MODIFICATION = "rush_modification"  # 突击补写
    COPY_PASTE = "copy_paste"             # 大量复制
    OFF_HOURS = "off_hours"               # 非工作时间修改
    CONTENT_REPLACEMENT = "content_replacement"  # 内容替换


@dataclass
class VersionRecord:
    """
    病历版本记录

    Attributes:
        patient_id: 患者ID
        record_id: 病历记录ID
        version_id: 版本ID
        timestamp: 版本时间戳
        author_id: 作者ID
        author_name: 作者姓名
        content_snapshot: 内容快照
        parent_version_id: 父版本ID（用于构建版本树）
    """
    patient_id: str
    record_id: str
    version_id: str
    timestamp: datetime
    author_id: str
    author_name: str
    content_snapshot: str
    parent_version_id: Optional[str] = None

    def __post_init__(self):
        """类型验证和转换"""
        if isinstance(self.timestamp, str):
            self.timestamp = datetime.fromisoformat(self.timestamp.replace('Z', '+00:00'))

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'patient_id': self.patient_id,
            'record_id': self.record_id,
            'version_id': self.version_id,
            'timestamp': self.timestamp.isoformat(),
            'author_id': self.author_id,
            'author_name': self.author_name,
            'content_snapshot': self.content_snapshot,
            'parent_version_id': self.parent_version_id,
        }


@dataclass
class Modification:
    """
    版本间的修改记录

    Attributes:
        version_from: 源版本ID
        version_to: 目标版本ID
        diff_type: 差异类型（added, removed, modified）
        lines_added: 新增行数
        lines_removed: 删除行数
        content_delta: 内容变化量（正数表示增加，负数表示减少，自动计算）
    """
    version_from: str
    version_to: str
    diff_type: str  # 'added', 'removed', 'modified'
    lines_added: int = 0
    lines_removed: int = 0
    content_delta: int = field(init=False)

    def __post_init__(self):
        """自动计算 content_delta"""
        self.content_delta = self.lines_added - self.lines_removed

    @property
    def total_changes(self) -> int:
        """总变化量"""
        return self.lines_added + abs(self.lines_removed)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'version_from': self.version_from,
            'version_to': self.version_to,
            'diff_type': self.diff_type,
            'lines_added': self.lines_added,
            'lines_removed': self.lines_removed,
            'content_delta': self.content_delta,
        }


@dataclass
class AuthorStats:
    """
    作者统计数据

    Attributes:
        author_id: 作者ID
        author_name: 作者姓名
        total_modifications: 总修改次数
        total_lines_added: 总新增行数
        total_lines_removed: 总删除行数
        last_activity: 最后活动时间
    """
    author_id: str
    author_name: str
    total_modifications: int = 0
    total_lines_added: int = 0
    total_lines_removed: int = 0
    last_activity: Optional[datetime] = None

    @property
    def net_lines(self) -> int:
        """净增行数"""
        return self.total_lines_added - self.total_lines_removed

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'author_id': self.author_id,
            'author_name': self.author_name,
            'total_modifications': self.total_modifications,
            'total_lines_added': self.total_lines_added,
            'total_lines_removed': self.total_lines_removed,
            'net_lines': self.net_lines,
            'last_activity': self.last_activity.isoformat() if self.last_activity else None,
        }


@dataclass
class Anomaly:
    """
    异常记录基类

    Attributes:
        anomaly_type: 异常类型
        severity: 严重程度
        version_ids: 涉及的版本ID列表
        description: 异常描述
        details: 详细信息
    """
    anomaly_type: AnomalyType
    severity: AnomalySeverity
    version_ids: List[str]
    description: str
    details: Dict[str, Any] = field(default_factory=dict)
    timestamp: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'anomaly_type': self.anomaly_type.value,
            'severity': self.severity.value,
            'version_ids': self.version_ids,
            'description': self.description,
            'details': self.details,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
        }


@dataclass
class TimeAnomaly(Anomaly):
    """
    时间异常：时间倒流

    Attributes:
        expected_timestamp: 期望的时间戳
        actual_timestamp: 实际的时间戳
        time_delta_seconds: 时间差（秒，负数表示倒流）
    """
    expected_timestamp: Optional[datetime] = None
    actual_timestamp: Optional[datetime] = None
    time_delta_seconds: int = 0

    def __init__(self, version_ids: List[str], expected: datetime, actual: datetime, **kwargs):
        self.expected_timestamp = expected
        self.actual_timestamp = actual
        self.time_delta_seconds = int((actual - expected).total_seconds())
        description = f"时间倒流: 版本 {version_ids[0] if version_ids else 'unknown'} 的时间戳早于前一个版本，差值为 {abs(self.time_delta_seconds)} 秒"
        severity = AnomalySeverity.CRITICAL if self.time_delta_seconds < -3600 else AnomalySeverity.WARNING
        super().__init__(
            anomaly_type=AnomalyType.TIME_REVERSAL,
            severity=severity,
            version_ids=version_ids,
            description=description,
            timestamp=actual,
            details={
                'expected_timestamp': expected.isoformat(),
                'actual_timestamp': actual.isoformat(),
                'time_delta_seconds': self.time_delta_seconds,
            }
        )


@dataclass
class RushAnomaly(Anomaly):
    """
    突击补写异常：短时间内大量修改

    Attributes:
        time_window_minutes: 时间窗口（分钟）
        modifications_count: 时间窗口内的修改次数
        lines_changed: 变化的行数
    """
    time_window_minutes: int = 0
    modifications_count: int = 0
    lines_changed: int = 0

    def __init__(self, version_ids: List[str], time_window: int, mod_count: int, lines: int, **kwargs):
        self.time_window_minutes = time_window
        self.modifications_count = mod_count
        self.lines_changed = lines
        description = f"突击补写: 在 {time_window} 分钟内发生 {mod_count} 次修改，变化 {lines} 行"
        severity = AnomalySeverity.CRITICAL if mod_count > 10 or lines > 500 else AnomalySeverity.WARNING
        super().__init__(
            anomaly_type=AnomalyType.RUSH_MODIFICATION,
            severity=severity,
            version_ids=version_ids,
            description=description,
            timestamp=kwargs.get('timestamp'),
            details={
                'time_window_minutes': time_window,
                'modifications_count': mod_count,
                'lines_changed': lines,
            }
        )


@dataclass
class CopyAnomaly(Anomaly):
    """
    大量复制异常：检测高度相似的连续版本

    Attributes:
        similarity: 相似度（0-1）
        versions_count: 涉及的版本数量
    """
    similarity: float = 0.0
    versions_count: int = 0

    def __init__(self, version_ids: List[str], similarity: float, versions_count: int, **kwargs):
        self.similarity = similarity
        self.versions_count = versions_count
        description = f"大量复制: 检测到 {versions_count} 个连续版本的相似度高达 {similarity:.2%}"
        severity = AnomalySeverity.WARNING
        super().__init__(
            anomaly_type=AnomalyType.COPY_PASTE,
            severity=severity,
            version_ids=version_ids,
            description=description,
            details={
                'similarity': similarity,
                'versions_count': versions_count,
            }
        )


@dataclass
class OffHoursAnomaly(Anomaly):
    """
    非工作时间修改异常

    Attributes:
        work_start: 工作开始时间（小时，0-23）
        work_end: 工作结束时间（小时，0-23）
        modification_hour: 修改时间（小时）
    """
    work_start: int = 8
    work_end: int = 18
    modification_hour: int = 0

    def __init__(self, version_ids: List[str], modification_time: datetime,
                 work_start: int = 8, work_end: int = 18, **kwargs):
        self.work_start = work_start
        self.work_end = work_end
        self.modification_hour = modification_time.hour
        description = f"非工作时间修改: 版本 {version_ids[0] if version_ids else 'unknown'} 于 {modification_time.strftime('%H:%M')} 修改（工作时间为 {work_start}:00-{work_end}:00）"
        severity = AnomalySeverity.WARNING
        super().__init__(
            anomaly_type=AnomalyType.OFF_HOURS,
            severity=severity,
            version_ids=version_ids,
            description=description,
            timestamp=modification_time,
            details={
                'work_start': work_start,
                'work_end': work_end,
                'modification_hour': self.modification_hour,
            }
        )


@dataclass
class ContentReplacementAnomaly(Anomaly):
    """
    内容替换异常：检测大规模内容替换

    Attributes:
        old_content_length: 原内容长度
        new_content_length: 新内容长度
        similarity_before: 替换前的相似度
    """
    old_content_length: int = 0
    new_content_length: int = 0
    similarity_before: float = 0.0

    def __init__(self, version_ids: List[str], old_len: int, new_len: int, similarity: float, **kwargs):
        self.old_content_length = old_len
        self.new_content_length = new_len
        self.similarity_before = similarity
        description = f"内容替换: 检测到大规模内容替换，替换率 {1-similarity:.2%}，原 {old_len} 字符 -> 新 {new_len} 字符"
        severity = AnomalySeverity.CRITICAL if similarity < 0.5 else AnomalySeverity.WARNING
        super().__init__(
            anomaly_type=AnomalyType.CONTENT_REPLACEMENT,
            severity=severity,
            version_ids=version_ids,
            description=description,
            details={
                'old_content_length': old_len,
                'new_content_length': new_len,
                'similarity_before': similarity,
            }
        )


@dataclass
class AnalysisResult:
    """
    完整分析结果

    Attributes:
        versions: 版本记录列表
        modifications: 修改记录列表
        anomalies: 异常记录列表
        author_stats: 作者统计数据
        version_graph: 版本图结构（networkx DiGraph）
    """
    versions: List[VersionRecord] = field(default_factory=list)
    modifications: List[Modification] = field(default_factory=list)
    anomalies: List[Anomaly] = field(default_factory=list)
    author_stats: Dict[str, AuthorStats] = field(default_factory=dict)
    version_graph: Any = None  # networkx.DiGraph

    def get_anomaly_count_by_type(self) -> Dict[str, int]:
        """按类型统计异常数量"""
        counts = {}
        for anomaly in self.anomalies:
            key = anomaly.anomaly_type.value
            counts[key] = counts.get(key, 0) + 1
        return counts

    def get_anomaly_count_by_severity(self) -> Dict[str, int]:
        """按严重程度统计异常数量"""
        counts = {}
        for anomaly in self.anomalies:
            key = anomaly.severity.value
            counts[key] = counts.get(key, 0) + 1
        return counts

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'versions': [v.to_dict() for v in self.versions],
            'modifications': [m.to_dict() for m in self.modifications],
            'anomalies': [a.to_dict() for a in self.anomalies],
            'author_stats': {k: v.to_dict() for k, v in self.author_stats.items()},
        }
