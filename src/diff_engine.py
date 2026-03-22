"""
EMR Version Control Auditor - Diff Engine
病历版本控制审计器 - 文本Diff引擎
"""

import difflib
from typing import Optional, List, Tuple
from .models import VersionRecord, Modification


# 分块处理阈值（超过此大小时分块处理）
CHUNK_SIZE = 10000
# 默认行分割符
LINE_SEPARATOR = '\n'


class DiffEngine:
    """
    病历内容Diff计算引擎

    支持unified diff输出，处理空内容和超大内容
    """

    def __init__(self, line_separator: str = LINE_SEPARATOR, context_lines: int = 3):
        """
        初始化Diff引擎

        Args:
            line_separator: 行分割符，默认为换行符
            context_lines: 上下文行数，默认为3
        """
        self.line_separator = line_separator
        self.context_lines = context_lines
        self._last_diff: Optional[str] = None
        self._last_modification: Optional[Modification] = None

    def compute_diff(self, v1: VersionRecord, v2: VersionRecord) -> Modification:
        """
        计算两个版本之间的差异

        Args:
            v1: 源版本
            v2: 目标版本

        Returns:
            Modification对象，包含差异统计信息
        """
        content1 = v1.content_snapshot or ''
        content2 = v2.content_snapshot or ''

        # 分割为行
        lines1 = content1.split(self.line_separator) if content1 else []
        lines2 = content2.split(self.line_separator) if content2 else []

        # 计算unified diff
        diff_generator = difflib.unified_diff(
            lines1, lines2,
            fromfile=f"v1 ({v1.version_id})",
            tofile=f"v2 ({v2.version_id})",
            n=self.context_lines
        )
        diff_lines = list(diff_generator)

        # 统计新增和删除的行数
        lines_added = 0
        lines_removed = 0
        for line in diff_lines:
            if line.startswith('+') and not line.startswith('+++'):
                lines_added += 1
            elif line.startswith('-') and not line.startswith('---'):
                lines_removed += 1

        # 确定差异类型
        if not lines1 and lines2:
            diff_type = 'added'
        elif lines1 and not lines2:
            diff_type = 'removed'
        elif lines_added > 0 or lines_removed > 0:
            diff_type = 'modified'
        else:
            diff_type = 'identical'

        modification = Modification(
            version_from=v1.version_id,
            version_to=v2.version_id,
            diff_type=diff_type,
            lines_added=lines_added,
            lines_removed=lines_removed
        )

        # 保存结果
        self._last_modification = modification
        self._last_diff = self.line_separator.join(diff_lines)

        return modification

    def get_unified_diff(self, v1: VersionRecord, v2: VersionRecord) -> str:
        """
        获取标准unified diff格式字符串

        Args:
            v1: 源版本
            v2: 目标版本

        Returns:
            unified diff格式的字符串
        """
        content1 = v1.content_snapshot or ''
        content2 = v2.content_snapshot or ''

        lines1 = content1.split(self.line_separator) if content1 else []
        lines2 = content2.split(self.line_separator) if content2 else []

        diff_lines = difflib.unified_diff(
            lines1, lines2,
            fromfile=f"v1 ({v1.version_id})",
            tofile=f"v2 ({v2.version_id})",
            n=self.context_lines
        )

        return self.line_separator.join(diff_lines)

    def get_unified_diff_for_modification(self) -> str:
        """
        获取上次compute_diff计算的unified diff

        Returns:
            unified diff格式的字符串，如果还没有调用compute_diff则返回空字符串
        """
        return self._last_diff or ''

    def _split_into_chunks(self, text: str, chunk_size: int = CHUNK_SIZE) -> List[str]:
        """
        将大文本分割为小块

        Args:
            text: 输入文本
            chunk_size: 每块的大小

        Returns:
            文本块列表
        """
        if len(text) <= chunk_size:
            return [text]

        chunks = []
        lines = text.split(self.line_separator)
        current_chunk = []
        current_size = 0

        for line in lines:
            line_size = len(line) + len(self.line_separator)
            if current_size + line_size > chunk_size and current_chunk:
                chunks.append(self.line_separator.join(current_chunk))
                current_chunk = []
                current_size = 0
            current_chunk.append(line)
            current_size += line_size

        if current_chunk:
            chunks.append(self.line_separator.join(current_chunk))

        return chunks

    def compute_diff_chunked(self, v1: VersionRecord, v2: VersionRecord) -> Tuple[Modification, List[str]]:
        """
        分块计算差异，适用于超大内容

        Args:
            v1: 源版本
            v2: 目标版本

        Returns:
            (Modification对象, unified diff列表)
        """
        content1 = v1.content_snapshot or ''
        content2 = v2.content_snapshot or ''

        total_lines_added = 0
        total_lines_removed = 0
        diffs: List[str] = []

        # 检查是否需要分块处理
        max_content_len = max(len(content1), len(content2))
        if max_content_len <= CHUNK_SIZE:
            # 不需要分块，直接计算
            mod = self.compute_diff(v1, v2)
            return mod, [self._last_diff] if self._last_diff else []

        # 分块处理
        chunks1 = self._split_into_chunks(content1)
        chunks2 = self._split_into_chunks(content2)

        # 简单对齐：按顺序比较
        for i, (chunk1, chunk2) in enumerate(zip(chunks1, chunks2)):
            lines1 = chunk1.split(self.line_separator) if chunk1 else []
            lines2 = chunk2.split(self.line_separator) if chunk2 else []

            diff_lines = difflib.unified_diff(
                lines1, lines2,
                fromfile=f"v1.{i} ({v1.version_id})",
                tofile=f"v2.{i} ({v2.version_id})",
                n=self.context_lines
            )
            diff_str = self.line_separator.join(diff_lines)
            if diff_str:
                diffs.append(diff_str)

            for line in diff_lines:
                if line.startswith('+') and not line.startswith('+++'):
                    total_lines_added += 1
                elif line.startswith('-') and not line.startswith('---'):
                    total_lines_removed += 1

        # 处理剩余块（一方比另一方多）
        if len(chunks1) > len(chunks2):
            for chunk in chunks1[len(chunks2):]:
                lines = chunk.split(self.line_separator) if chunk else []
                total_lines_removed += len(lines)
                diffs.append(f"--- 超出部分 ({v1.version_id})\n+++ 空 ({v2.version_id})\n")
        elif len(chunks2) > len(chunks1):
            for chunk in chunks2[len(chunks1):]:
                lines = chunk.split(self.line_separator) if chunk else []
                total_lines_added += len(lines)
                diffs.append(f"--- 空 ({v1.version_id})\n+++ 超出部分 ({v2.version_id})\n")

        # 确定差异类型
        if not content1 and content2:
            diff_type = 'added'
        elif content1 and not content2:
            diff_type = 'removed'
        elif total_lines_added > 0 or total_lines_removed > 0:
            diff_type = 'modified'
        else:
            diff_type = 'identical'

        modification = Modification(
            version_from=v1.version_id,
            version_to=v2.version_id,
            diff_type=diff_type,
            lines_added=total_lines_added,
            lines_removed=total_lines_removed
        )

        self._last_modification = modification
        self._last_diff = self.line_separator.join(diffs)

        return modification, diffs

    @staticmethod
    def similarity(v1: VersionRecord, v2: VersionRecord) -> float:
        """
        计算两个版本的相似度

        Args:
            v1: 源版本
            v2: 目标版本

        Returns:
            相似度（0-1），1表示完全相同
        """
        content1 = v1.content_snapshot or ''
        content2 = v2.content_snapshot or ''

        if not content1 and not content2:
            return 1.0

        if not content1 or not content2:
            return 0.0

        return difflib.SequenceMatcher(None, content1, content2).ratio()

    def get_statistics(self) -> dict:
        """
        获取上次diff的统计信息

        Returns:
            包含统计信息的字典
        """
        if not self._last_modification:
            return {
                'version_from': None,
                'version_to': None,
                'diff_type': None,
                'lines_added': 0,
                'lines_removed': 0,
                'content_delta': 0,
                'total_changes': 0,
            }

        m = self._last_modification
        return {
            'version_from': m.version_from,
            'version_to': m.version_to,
            'diff_type': m.diff_type,
            'lines_added': m.lines_added,
            'lines_removed': m.lines_removed,
            'content_delta': m.content_delta,
            'total_changes': m.total_changes,
        }
