"""
EMR Version Control Auditor - Diff Visualizer
病历版本控制审计器 - Diff可视化模块

生成版本间差异的彩色和HTML可视化输出
"""

import difflib
from typing import List, Optional, Tuple, Dict, Any
from ..models import VersionRecord, Anomaly, Modification


# ANSI颜色码
class Colors:
    """ANSI颜色码"""
    RESET = '\033[0m'
    BOLD = '\033[1m'
    RED = '\033[91m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    MAGENTA = '\033[95m'
    CYAN = '\033[96m'
    WHITE = '\033[97m'
    BLACK = '\033[30m'
    BG_RED = '\033[101m'
    BG_GREEN = '\033[102m'
    BG_YELLOW = '\033[103m'
    BG_BLUE = '\033[104m'
    BG_MAGENTA = '\033[105m'
    BG_CYAN = '\033[106m'
    BG_WHITE = '\033[107m'
    BG_BLACK = '\033[40m'


class DiffVisualizer:
    """
    Diff可视化器

    支持生成：
    - ANSI彩色diff（终端显示）
    - HTML格式diff（可嵌入报告）
    - 并排对比视图
    - 异常区域高亮标记
    """

    def __init__(self, context_lines: int = 3, line_separator: str = '\n'):
        """
        初始化可视化器

        Args:
            context_lines: 上下文行数，默认为3
            line_separator: 行分割符，默认为换行符
        """
        self.context_lines = context_lines
        self.line_separator = line_separator
        self._last_diff_lines: List[str] = []

    def _compute_diff_lines(self, v1: VersionRecord, v2: VersionRecord) -> List[str]:
        """
        计算diff行列表

        Args:
            v1: 源版本
            v2: 目标版本

        Returns:
            diff行列表
        """
        content1 = v1.content_snapshot or ''
        content2 = v2.content_snapshot or ''

        lines1 = content1.split(self.line_separator) if content1 else []
        lines2 = content2.split(self.line_separator) if content2 else []

        diff_lines = list(difflib.unified_diff(
            lines1, lines2,
            fromfile=f"v1 ({v1.version_id})",
            tofile=f"v2 ({v2.version_id})",
            n=self.context_lines
        ))

        self._last_diff_lines = diff_lines
        return diff_lines

    def _parse_diff_line(self, line: str) -> Tuple[str, str, str]:
        """
        解析diff行，返回(前缀, 颜色, 内容)

        Args:
            line: diff行

        Returns:
            (前缀字符, 颜色码, 实际内容)
        """
        if line.startswith('+++') or line.startswith('---'):
            # 文件头行
            if line.startswith('+++'):
                return (' ', Colors.BLUE, line[4:] if len(line) > 4 else '')
            else:
                return (' ', Colors.BLUE, line[4:] if len(line) > 4 else '')
        elif line.startswith('+'):
            return ('+', Colors.GREEN, line[1:])
        elif line.startswith('-'):
            return ('-', Colors.RED, line[1:])
        elif line.startswith('@@'):
            return ('@', Colors.CYAN, line)
        else:
            return (' ', Colors.RESET, line[1:] if len(line) > 1 else '')

    def to_colored_diff(self, v1: VersionRecord, v2: VersionRecord) -> str:
        """
        生成ANSI彩色diff（终端显示）

        Args:
            v1: 源版本
            v2: 目标版本

        Returns:
            ANSI彩色diff字符串
        """
        diff_lines = self._compute_diff_lines(v1, v2)

        if not diff_lines:
            return f"{Colors.BOLD}版本 {v1.version_id} 和 {v2.version_id} 无差异{Colors.RESET}"

        output_lines: List[str] = []

        # 添加标题
        output_lines.append(f"{Colors.BOLD}{Colors.CYAN}{'=' * 60}")
        output_lines.append(f"Diff: {v1.version_id} -> {v2.version_id}")
        output_lines.append(f"作者: {v2.author_name} | 时间: {v2.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
        output_lines.append(f"{'=' * 60}{Colors.RESET}")

        for line in diff_lines:
            prefix, color, content = self._parse_diff_line(line)

            if prefix == '@':
                # @@ 行使用青色
                output_lines.append(f"{color}{line}{Colors.RESET}")
            elif prefix == '+':
                # 新增行使用绿色背景
                output_lines.append(f"{Colors.BG_GREEN}{Colors.BLACK}{prefix}{content}{Colors.RESET}")
            elif prefix == '-':
                # 删除行使用红色背景
                output_lines.append(f"{Colors.BG_RED}{Colors.WHITE}{prefix}{content}{Colors.RESET}")
            elif prefix == ' ' and (line.startswith('+++') or line.startswith('---')):
                # 文件头
                output_lines.append(f"{Colors.BLUE}{line}{Colors.RESET}")
            else:
                # 上下文行
                output_lines.append(f"{Colors.RESET}{line}{Colors.RESET}")

        # 添加图例
        output_lines.append(f"{Colors.BOLD}{'-' * 60}")
        output_lines.append(f"{Colors.BOLD}图例:{Colors.RESET}")
        output_lines.append(f"  {Colors.BG_GREEN}{Colors.BLACK}[+ 新增行]{Colors.RESET}  {Colors.BG_RED}{Colors.WHITE}[- 删除行]{Colors.RESET}  {Colors.CYAN}[@ 位置]{Colors.RESET}")

        return '\n'.join(output_lines)

    def to_html_diff(self, v1: VersionRecord, v2: VersionRecord) -> str:
        """
        生成HTML格式的diff（可嵌入报告）

        Args:
            v1: 源版本
            v2: 目标版本

        Returns:
            HTML格式的diff字符串
        """
        diff_lines = self._compute_diff_lines(v1, v2)

        diff_rows = []
        for line in diff_lines:
            if line.startswith('+++') or line.startswith('---'):
                continue  # 跳过文件头行
            elif line.startswith('+'):
                diff_rows.append(f'<tr class="diff-added"><td class="line-num"></td><td class="line-num"></td><td class="content"><span class="prefix">+</span><span class="text">{self._escape_html(line[1:])}</span></td></tr>')
            elif line.startswith('-'):
                diff_rows.append(f'<tr class="diff-removed"><td class="line-num"></td><td class="line-num"></td><td class="content"><span class="prefix">-</span><span class="text">{self._escape_html(line[1:])}</span></td></tr>')
            elif line.startswith('@@'):
                diff_rows.append(f'<tr class="diff-location"><td class="line-num" colspan="3"><span class="location">{self._escape_html(line)}</span></td></tr>')
            elif line.startswith(' '):
                diff_rows.append(f'<tr class="diff-context"><td class="line-num"></td><td class="line-num"></td><td class="content"><span class="prefix"> </span><span class="text">{self._escape_html(line[1:])}</span></td></tr>')

        diff_table = '\n'.join(diff_rows)

        return f"""<div class="diff-container">
<style>
.diff-container {{
    font-family: 'Consolas', 'Monaco', 'Courier New', monospace;
    font-size: 13px;
    border: 1px solid #ddd;
    border-radius: 4px;
    overflow: hidden;
}}
.diff-header {{
    background: #f5f5f5;
    padding: 10px 15px;
    border-bottom: 1px solid #ddd;
    font-weight: bold;
}}
.diff-table {{
    width: 100%;
    border-collapse: collapse;
}}
.diff-table tr {{
    line-height: 1.5;
}}
.diff-table td {{
    padding: 2px 8px;
    vertical-align: top;
}}
.line-num {{
    width: 40px;
    text-align: right;
    color: #999;
    background: #f9f9f9;
    user-select: none;
    border-right: 1px solid #ddd;
}}
.content {{
    white-space: pre-wrap;
    word-break: break-all;
}}
.prefix {{
    display: inline-block;
    width: 16px;
    font-weight: bold;
}}
.diff-added {{ background: #e6ffec; }}
.diff-added .prefix {{ color: #28a745; }}
.diff-removed {{ background: #ffebe9; }}
.diff-removed .prefix {{ color: #cb2431; }}
.diff-context {{ background: #fff; }}
.diff-context .prefix {{ color: #6a737d; }}
.diff-location {{ background: #f1f8ff; }}
.diff-location .location {{ color: #0366d6; font-weight: bold; }}
.diff-legend {{
    background: #f5f5f5;
    padding: 8px 15px;
    border-top: 1px solid #ddd;
    font-size: 12px;
    color: #666;
}}
.diff-legend span {{
    margin-right: 15px;
}}
.diff-legend .added {{ color: #28a745; font-weight: bold; }}
.diff-legend .removed {{ color: #cb2431; font-weight: bold; }}
</style>
<div class="diff-header">
    Diff: {self._escape_html(v1.version_id)} → {self._escape_html(v2.version_id)} |
    作者: {self._escape_html(v2.author_name)} |
    时间: {v2.timestamp.strftime('%Y-%m-%d %H:%M:%S')}
</div>
<table class="diff-table">
    <tbody>
        {diff_table}
    </tbody>
</table>
<div class="diff-legend">
    <span><span class="added">+</span> 新增行</span>
    <span><span class="removed">-</span> 删除行</span>
    <span><span class="location">@@</span> 位置标记</span>
</div>
</div>"""

    def to_side_by_side(self, v1: VersionRecord, v2: VersionRecord, width: int = 80) -> str:
        """
        生成并排对比视图

        Args:
            v1: 源版本
            v2: 目标版本
            width: 每列宽度（字符数）

        Returns:
            并排对比视图字符串
        """
        content1 = v1.content_snapshot or ''
        content2 = v2.content_snapshot or ''

        lines1 = content1.split(self.line_separator) if content1 else ['']
        lines2 = content2.split(self.line_separator) if content2 else ['']

        # 使用SequenceMatcher找最优匹配
        matcher = difflib.SequenceMatcher(None, lines1, lines2)
        opcodes = matcher.get_opcodes()

        output_lines: List[str] = []

        # 标题行
        separator = f"{Colors.BOLD}+{'-' * (width - 2)}+{'-' * (width - 2)}+{Colors.RESET}"
        header_v1 = f"{Colors.BOLD}源版本 ({v1.version_id}){Colors.RESET}".center(width)
        header_v2 = f"{Colors.BOLD}目标版本 ({v2.version_id}){Colors.RESET}".center(width)

        output_lines.append(f"{Colors.CYAN}{'=' * (width * 2 + 3)}{Colors.RESET}")
        output_lines.append(f"{Colors.BOLD}并排对比: {v1.version_id} → {v2.version_id}{Colors.RESET}")
        output_lines.append(f"{Colors.CYAN}{'=' * (width * 2 + 3)}{Colors.RESET}")
        output_lines.append(f"{Colors.BOLD}{header_v1} │ {header_v2}{Colors.RESET}")
        output_lines.append(f"{Colors.BOLD}{'-' * width} │ {'-' * width}{Colors.RESET}")

        for tag, i1, i2, j1, j2 in opcodes:
            if tag == 'equal':
                # 相同行
                for i in range(i1, i2):
                    line = lines1[i][:width]
                    output_lines.append(f"{Colors.RESET}{line:<{width}} │ {lines2[j1 + (i - i1)][:width]}")
            elif tag == 'delete':
                # 只在左边存在
                for i in range(i1, i2):
                    line = lines1[i][:width]
                    output_lines.append(f"{Colors.BG_RED}{Colors.WHITE}{line:<{width}}{Colors.RESET} │ ")
            elif tag == 'insert':
                # 只在右边存在
                for j in range(j1, j2):
                    line = lines2[j][:width]
                    output_lines.append(f" {' ' * width} │ {Colors.BG_GREEN}{Colors.BLACK}{line:<{width}}{Colors.RESET}")
            elif tag == 'replace':
                # 替换
                max_lines = max(i2 - i1, j2 - j1)
                for k in range(max_lines):
                    left_line = lines1[i1 + k][:width] if i1 + k < i2 else ''
                    right_line = lines2[j1 + k][:width] if j1 + k < j2 else ''
                    left_str = f"{Colors.BG_RED}{Colors.WHITE}{left_line:<{width}}{Colors.RESET}" if left_line else f"{Colors.BG_RED}{' ' * width}{Colors.RESET}"
                    right_str = f"{Colors.BG_GREEN}{Colors.BLACK}{right_line:<{width}}{Colors.RESET}" if right_line else f"{Colors.BG_GREEN}{' ' * width}{Colors.RESET}"
                    output_lines.append(f"{left_str} │ {right_str}")

        # 图例
        output_lines.append(f"{Colors.BOLD}{'-' * width} │ {'-' * width}{Colors.RESET}")
        output_lines.append(f"{Colors.BOLD}图例:{Colors.RESET}")
        output_lines.append(f"  {Colors.BG_RED}{Colors.WHITE}[删除行]{Colors.RESET}  {Colors.BG_GREEN}{Colors.BLACK}[新增行]{Colors.RESET}  相同行无高亮")

        return '\n'.join(output_lines)

    def highlight_anomaly_regions(self, diff_output: str, anomalies: List[Anomaly]) -> str:
        """
        在diff输出中标记可疑区域

        Args:
            diff_output: diff输出字符串（来自to_colored_diff或to_html_diff）
            anomalies: 异常列表

        Returns:
            标记了可疑区域的diff输出
        """
        if not anomalies:
            return diff_output

        # 判断输入格式
        is_html = '<div class="diff-container">' in diff_output or '<div' in diff_output

        if is_html:
            return self._highlight_anomaly_regions_html(diff_output, anomalies)
        else:
            return self._highlight_anomaly_regions_text(diff_output, anomalies)

    def _highlight_anomaly_regions_html(self, diff_output: str, anomalies: List[Anomaly]) -> str:
        """HTML格式的异常区域高亮"""
        # 为每个异常版本添加高亮标记
        highlighted = diff_output
        marker_inserted = False

        for anomaly in anomalies:
            for version_id in anomaly.version_ids:
                # 在HTML中找到对应的版本位置并添加警告标记
                marker = f'<span class="anomaly-marker" title="{self._escape_html(anomaly.description)}">⚠️</span>'
                # 替换版本ID为带标记的版本ID (支持带括号和不带括号)
                old1 = f'({version_id})'
                old2 = f'{version_id}'
                if old1 in highlighted:
                    highlighted = highlighted.replace(old1, f'{marker}{old1}')
                    marker_inserted = True
                elif old2 in highlighted:
                    # Don't replace inside other words
                    import re
                    highlighted = re.sub(r'\b' + re.escape(old2) + r'\b', f'{marker}{old2}', highlighted)
                    marker_inserted = True

        # 添加异常标记的CSS样式（只在有标记时添加，且只添加一次）
        if marker_inserted and 'anomaly-marker' not in highlighted.split('</div>')[0]:
            # Check if style already added
            if '<style>\n.anomaly-marker' not in highlighted:
                style_addition = """
<style>
.anomaly-marker {
    background: #fff3cd;
    color: #856404;
    padding: 2px 4px;
    border-radius: 3px;
    font-weight: bold;
    cursor: help;
}
</style>"""
                highlighted = highlighted.replace('</div>', f'{style_addition}</div>', 1)

        return highlighted

    def _highlight_anomaly_regions_text(self, diff_output: str, anomalies: List[Anomaly]) -> str:
        """文本格式的异常区域高亮"""
        highlighted_lines = diff_output.split('\n')
        result_lines: List[str] = []

        # 建立版本ID到异常的映射
        anomaly_versions: Dict[str, List[Anomaly]] = {}
        for anomaly in anomalies:
            for vid in anomaly.version_ids:
                if vid not in anomaly_versions:
                    anomaly_versions[vid] = []
                anomaly_versions[vid].append(anomaly)

        for line in highlighted_lines:
            # 检查是否包含版本ID
            for version_id, version_anomalies in anomaly_versions.items():
                if version_id in line and 'Diff:' in line:
                    # 找到diff标题行，添加异常警告
                    severity = version_anomalies[0].severity.value
                    if severity == 'critical':
                        line = f"{Colors.BG_MAGENTA}{Colors.WHITE}⚠️ 严重异常: {line}{Colors.RESET}"
                    else:
                        line = f"{Colors.BG_YELLOW}{Colors.BLACK}⚠️ 警告: {line}{Colors.RESET}"
                    break
            result_lines.append(line)

        return '\n'.join(result_lines)

    def _escape_html(self, text: str) -> str:
        """转义HTML特殊字符"""
        return (text
                .replace('&', '&amp;')
                .replace('<', '&lt;')
                .replace('>', '&gt;')
                .replace('"', '&quot;')
                .replace("'", '&#39;'))

    def get_diff_statistics(self, v1: VersionRecord, v2: VersionRecord) -> Dict[str, Any]:
        """
        获取diff统计信息

        Args:
            v1: 源版本
            v2: 目标版本

        Returns:
            包含统计信息的字典
        """
        content1 = v1.content_snapshot or ''
        content2 = v2.content_snapshot or ''

        lines1 = content1.split(self.line_separator) if content1 else []
        lines2 = content2.split(self.line_separator) if content2 else []

        matcher = difflib.SequenceMatcher(None, lines1, lines2)
        opcodes = matcher.get_opcodes()

        added_lines = 0
        removed_lines = 0
        modified_lines = 0

        for tag, i1, i2, j1, j2 in opcodes:
            if tag == 'insert':
                added_lines += j2 - j1
            elif tag == 'delete':
                removed_lines += i2 - i1
            elif tag == 'replace':
                modified_lines += max(i2 - i1, j2 - j1)

        return {
            'version_from': v1.version_id,
            'version_to': v2.version_id,
            'lines_added': added_lines,
            'lines_removed': removed_lines,
            'lines_modified': modified_lines,
            'total_changes': added_lines + removed_lines + modified_lines,
            'similarity': matcher.ratio(),
            'from_author': v1.author_name,
            'to_author': v2.author_name,
            'time_delta': (v2.timestamp - v1.timestamp).total_seconds() if v2.timestamp > v1.timestamp else 0,
        }
