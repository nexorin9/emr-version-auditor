"""
EMR Version Control Auditor - Blame Analysis
病历版本控制审计器 - Blame归因分析
"""

import difflib
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any

from .models import VersionRecord, Modification, AuthorStats


@dataclass
class AuthorBlame:
    """
    版本归属信息

    Attributes:
        version_id: 版本ID
        author_id: 作者ID
        author_name: 作者姓名
        timestamp: 版本时间戳
        lines_owned: 该版本拥有的行数
        lines_modified: 修改的行数
        ownership_ratio: 拥有比例（0-1）
    """
    version_id: str
    author_id: str
    author_name: str
    timestamp: datetime
    lines_owned: int = 0
    lines_modified: int = 0
    ownership_ratio: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'version_id': self.version_id,
            'author_id': self.author_id,
            'author_name': self.author_name,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'lines_owned': self.lines_owned,
            'lines_modified': self.lines_modified,
            'ownership_ratio': self.ownership_ratio,
        }


@dataclass
class LineBlame:
    """
    单行归属信息

    Attributes:
        line_number: 行号
        content: 行内容
        author_id: 作者ID
        author_name: 作者姓名
        version_id: 版本ID
        timestamp: 修改时间
    """
    line_number: int
    content: str
    author_id: str
    author_name: str
    version_id: str
    timestamp: datetime

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'line_number': self.line_number,
            'content': self.content,
            'author_id': self.author_id,
            'author_name': self.author_name,
            'version_id': self.version_id,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
        }


class BlameAnalyzer:
    """
    Blame归因分析器

    将每次修改的责任归因到具体操作者，生成类似git blame格式的报告
    """

    def __init__(self):
        """初始化Blame分析器"""
        self._versions: List[VersionRecord] = []
        self._modifications: List[Modification] = []
        self._version_map: Dict[str, VersionRecord] = {}
        self._author_blames: Dict[str, AuthorBlame] = {}
        self._line_blames: Dict[Tuple[str, str], List[LineBlame]] = {}  # (v1_id, v2_id) -> line blames
        self._author_stats: Dict[str, AuthorStats] = {}

    def analyze(self, versions: List[VersionRecord],
                modifications: List[Modification]) -> Dict[str, AuthorBlame]:
        """
        分析版本历史，计算每个版本的作者归属

        Args:
            versions: 版本记录列表
            modifications: 修改记录列表

        Returns:
            Dict[version_id, AuthorBlame] - 每个版本的作者归属信息
        """
        self._versions = sorted(versions, key=lambda v: v.timestamp)
        self._modifications = modifications
        self._version_map = {v.version_id: v for v in versions}

        # 计算每个作者的统计信息
        self._compute_author_stats()

        # 计算每个版本的归属信息
        self._compute_version_blames()

        return self._author_blames

    def _compute_author_stats(self):
        """计算每个作者的统计数据"""
        # 按作者分组统计
        author_data: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
            'total_modifications': 0,
            'total_lines_added': 0,
            'total_lines_removed': 0,
            'last_activity': None,
            'author_name': '',
        })

        for mod in self._modifications:
            v_from = self._version_map.get(mod.version_from)
            v_to = self._version_map.get(mod.version_to)

            if v_from:
                author_data[v_from.author_id]['total_modifications'] += 1
                author_data[v_from.author_id]['total_lines_removed'] += mod.lines_removed
                author_data[v_from.author_id]['author_name'] = v_from.author_name
                if (not author_data[v_from.author_id]['last_activity'] or
                        v_from.timestamp > author_data[v_from.author_id]['last_activity']):
                    author_data[v_from.author_id]['last_activity'] = v_from.timestamp

            if v_to:
                author_data[v_to.author_id]['total_modifications'] += 1
                author_data[v_to.author_id]['total_lines_added'] += mod.lines_added
                author_data[v_to.author_id]['author_name'] = v_to.author_name
                if (not author_data[v_to.author_id]['last_activity'] or
                        v_to.timestamp > author_data[v_to.author_id]['last_activity']):
                    author_data[v_to.author_id]['last_activity'] = v_to.timestamp

        # 创建AuthorStats对象
        self._author_stats = {}
        for author_id, data in author_data.items():
            self._author_stats[author_id] = AuthorStats(
                author_id=author_id,
                author_name=data['author_name'],
                total_modifications=data['total_modifications'],
                total_lines_added=data['total_lines_added'],
                total_lines_removed=data['total_lines_removed'],
                last_activity=data['last_activity'],
            )

    def _compute_version_blames(self):
        """计算每个版本的归属信息"""
        for version in self._versions:
            content = version.content_snapshot or ''
            lines = content.split('\n') if content else []
            line_count = len(lines)

            blame = AuthorBlame(
                version_id=version.version_id,
                author_id=version.author_id,
                author_name=version.author_name,
                timestamp=version.timestamp,
                lines_owned=line_count,
                lines_modified=0,
                ownership_ratio=1.0,
            )
            self._author_blames[version.version_id] = blame

    def get_author_stats(self, versions: List[VersionRecord]) -> List[AuthorStats]:
        """
        获取每个作者的活动统计

        Args:
            versions: 版本记录列表

        Returns:
            List[AuthorStats] - 作者统计数据列表
        """
        if not self._author_stats:
            # 如果还没有分析，先进行分析
            if self._versions:
                self.analyze(self._versions, self._modifications)
            else:
                # 仅基于版本计算统计
                self._compute_author_stats_from_versions(versions)

        return list(self._author_stats.values())

    def _compute_author_stats_from_versions(self, versions: List[VersionRecord]):
        """仅从版本列表计算作者统计（不依赖modifications）"""
        author_data: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
            'total_modifications': 0,
            'total_lines_added': 0,
            'total_lines_removed': 0,
            'last_activity': None,
            'author_name': '',
        })

        sorted_versions = sorted(versions, key=lambda v: v.timestamp)

        for i in range(1, len(sorted_versions)):
            v_prev = sorted_versions[i - 1]
            v_curr = sorted_versions[i]

            # 统计当前版本的作者活动
            author_data[v_curr.author_id]['total_modifications'] += 1
            author_data[v_curr.author_id]['author_name'] = v_curr.author_name
            if (not author_data[v_curr.author_id]['last_activity'] or
                    v_curr.timestamp > author_data[v_curr.author_id]['last_activity']):
                author_data[v_curr.author_id]['last_activity'] = v_curr.timestamp

            # 计算行数变化
            prev_lines = len((v_prev.content_snapshot or '').split('\n'))
            curr_lines = len((v_curr.content_snapshot or '').split('\n'))
            delta = curr_lines - prev_lines

            if delta >= 0:
                author_data[v_curr.author_id]['total_lines_added'] += delta
            else:
                author_data[v_curr.author_id]['total_lines_removed'] += abs(delta)

        self._author_stats = {}
        for author_id, data in author_data.items():
            self._author_stats[author_id] = AuthorStats(
                author_id=author_id,
                author_name=data['author_name'],
                total_modifications=data['total_modifications'],
                total_lines_added=data['total_lines_added'],
                total_lines_removed=data['total_lines_removed'],
                last_activity=data['last_activity'],
            )

    def get_blame_report(self) -> str:
        """
        生成类似git blame格式的报告

        Returns:
            str - blame报告字符串
        """
        if not self._author_blames:
            return "No blame data available. Run analyze() first."

        lines = []
        lines.append("=" * 80)
        lines.append("EMR Version Blame Report")
        lines.append("=" * 80)
        lines.append("")

        # 按作者分组显示
        for author_id, stats in sorted(self._author_stats.items(),
                                        key=lambda x: x[1].total_modifications,
                                        reverse=True):
            lines.append(f"Author: {stats.author_name} ({author_id})")
            lines.append(f"  Total Modifications: {stats.total_modifications}")
            lines.append(f"  Lines Added: {stats.total_lines_added}")
            lines.append(f"  Lines Removed: {stats.total_lines_removed}")
            lines.append(f"  Net Lines: {stats.net_lines}")
            if stats.last_activity:
                lines.append(f"  Last Activity: {stats.last_activity.strftime('%Y-%m-%d %H:%M:%S')}")
            lines.append("")

        lines.append("-" * 80)
        lines.append("Version Breakdown")
        lines.append("-" * 80)
        lines.append("")

        for version_id, blame in sorted(self._author_blames.items()):
            v = self._version_map.get(version_id)
            if not v:
                continue

            timestamp_str = v.timestamp.strftime('%Y-%m-%d %H:%M:%S') if v.timestamp else 'Unknown'
            lines.append(f"{version_id}")
            lines.append(f"  Author: {blame.author_name} ({blame.author_id})")
            lines.append(f"  Timestamp: {timestamp_str}")
            lines.append(f"  Lines Owned: {blame.lines_owned}")
            lines.append("")

        return '\n'.join(lines)

    def get_line_blame(self, v1: VersionRecord, v2: VersionRecord) -> Dict[int, str]:
        """
        追踪每行内容的最终修改者

        使用difflib的SequenceMatcher来追踪每一行的来源

        Args:
            v1: 源版本
            v2: 目标版本

        Returns:
            Dict[int, str] - 行号到作者ID的映射
        """
        content1 = v1.content_snapshot or ''
        content2 = v2.content_snapshot or ''

        lines1 = content1.split('\n') if content1 else []
        lines2 = content2.split('\n') if content2 else []

        # 使用SequenceMatcher追踪每一行的来源
        matcher = difflib.SequenceMatcher(None, lines1, lines2)
        line_to_author: Dict[int, str] = {}

        # 获取v2的作者作为默认作者
        default_author = v2.author_id

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == 'equal':
                # 相同的行，如果v1->v2有删除操作，则归属v2作者（保留即认可）
                # 否则保持v1的作者归属
                has_deletion = any(
                    t == 'delete' for t, _, _, _, _ in matcher.get_opcodes()
                )
                for idx in range(j1, j2):
                    line_num = idx + 1  # 1-based line number
                    if has_deletion:
                        # 如果有删除操作，保留的行归属v2作者（保留即认可）
                        line_to_author[line_num] = default_author
                    else:
                        # 没有删除时，保持v1的作者归属
                        original_author = self._find_line_original_author(v1, idx)
                        line_to_author[line_num] = original_author or default_author
            elif tag == 'replace':
                # 被替换的行，归属于v2的作者
                for j in range(j1, j2):
                    line_to_author[j + 1] = default_author
            elif tag == 'insert':
                # 新增的行，归属于v2的作者
                for j in range(j1, j2):
                    line_to_author[j + 1] = default_author
            elif tag == 'delete':
                # 删除的行，不计入v2
                pass

        # 如果lines2比匹配结果多，剩下的行都归属v2作者
        for i in range(len(line_to_author), len(lines2) + 1):
            if i not in line_to_author:
                line_to_author[i] = default_author

        return line_to_author

    def _find_line_original_author(self, version: VersionRecord, line_index: int) -> Optional[str]:
        """
        查找特定行的原始作者

        Args:
            version: 版本记录
            line_index: 行索引（0开始）

        Returns:
            作者ID，如果找不到返回None
        """
        # 简化实现：直接返回版本的作者
        # 完整的实现需要追溯版本历史
        return version.author_id

    def get_line_blame_detailed(self, v1: VersionRecord, v2: VersionRecord) -> List[LineBlame]:
        """
        获取详细的行归属信息

        Args:
            v1: 源版本
            v2: 目标版本

        Returns:
            List[LineBlame] - 每行的详细归属信息
        """
        content1 = v1.content_snapshot or ''
        content2 = v2.content_snapshot or ''

        lines1 = content1.split('\n') if content1 else []
        lines2 = content2.split('\n') if content2 else []

        matcher = difflib.SequenceMatcher(None, lines1, lines2)
        line_blames: List[LineBlame] = []

        default_author_id = v2.author_id
        default_author_name = v2.author_name
        default_version_id = v2.version_id
        default_timestamp = v2.timestamp

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == 'equal':
                for i in range(i1, i2):
                    if i < len(lines1):
                        original_author = self._find_line_original_author(v1, i)
                        v1_author = self._version_map.get(v1.version_id)
                        line_blames.append(LineBlame(
                            line_number=i + 1,
                            content=lines1[i],
                            author_id=original_author or v1_author.author_id if v1_author else default_author_id,
                            author_name=v1_author.author_name if v1_author else default_author_name,
                            version_id=v1.version_id,
                            timestamp=v1.timestamp,
                        ))
            elif tag == 'replace':
                for j in range(j1, j2):
                    if j < len(lines2):
                        line_blames.append(LineBlame(
                            line_number=j + 1,
                            content=lines2[j],
                            author_id=default_author_id,
                            author_name=default_author_name,
                            version_id=default_version_id,
                            timestamp=default_timestamp,
                        ))
            elif tag == 'insert':
                for j in range(j1, j2):
                    if j < len(lines2):
                        line_blames.append(LineBlame(
                            line_number=j + 1,
                            content=lines2[j],
                            author_id=default_author_id,
                            author_name=default_author_name,
                            version_id=default_version_id,
                            timestamp=default_timestamp,
                        ))
            elif tag == 'delete':
                pass

        # 补充缺失的行
        while len(line_blames) < len(lines2):
            idx = len(line_blames)
            line_blames.append(LineBlame(
                line_number=idx + 1,
                content=lines2[idx] if idx < len(lines2) else '',
                author_id=default_author_id,
                author_name=default_author_name,
                version_id=default_version_id,
                timestamp=default_timestamp,
            ))

        return line_blames

    def get_author_activity_timeline(self) -> List[Tuple[datetime, str, str]]:
        """
        获取作者活动时间线

        Returns:
            List[Tuple[datetime, author_id, action]] - 按时间排序的活动列表
        """
        timeline: List[Tuple[datetime, str, str]] = []

        for version in self._versions:
            timeline.append((
                version.timestamp,
                version.author_id,
                f"Created version {version.version_id}"
            ))

        for mod in self._modifications:
            # Get the target version's timestamp, falling back appropriately
            version_to_record = self._version_map.get(mod.version_to)
            if version_to_record is None:
                version_from_record = self._version_map.get(mod.version_from)
                timestamp = version_from_record.timestamp if version_from_record else datetime.now()
            else:
                timestamp = version_to_record.timestamp

            # Get the author_id, falling back to 'unknown'
            author_record = self._version_map.get(mod.version_to) or self._version_map.get(mod.version_from)
            author_id = author_record.author_id if author_record else 'unknown'

            timeline.append((
                timestamp,
                author_id,
                f"Modified {mod.version_from} -> {mod.version_to}"
            ))

        return sorted(timeline, key=lambda x: x[0])

    def get_blame_summary(self) -> Dict[str, Any]:
        """
        获取blame分析的摘要信息

        Returns:
            Dict包含摘要信息
        """
        total_versions = len(self._author_blames)
        total_authors = len(self._author_stats)

        most_active_author = None
        max_modifications = 0
        for author_id, stats in self._author_stats.items():
            if stats.total_modifications > max_modifications:
                max_modifications = stats.total_modifications
                most_active_author = stats.author_name

        return {
            'total_versions': total_versions,
            'total_authors': total_authors,
            'most_active_author': most_active_author,
            'most_active_author_id': max(self._author_stats.items(),
                                         key=lambda x: x[1].total_modifications)[0] if self._author_stats else None,
            'max_modifications': max_modifications,
        }
