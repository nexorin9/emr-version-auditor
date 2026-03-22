"""
EMR Version Control Auditor - Diff Visualizer Tests
病历版本控制审计器 - Diff可视化单元测试
"""

import pytest
from datetime import datetime, timedelta

from src.models import VersionRecord, Anomaly, AnomalyType, AnomalySeverity, TimeAnomaly
from src.visualize.diff import DiffVisualizer, Colors


@pytest.fixture
def version_v1():
    """创建版本v1"""
    return VersionRecord(
        patient_id="P001",
        record_id="R001",
        version_id="v1",
        timestamp=datetime(2024, 1, 15, 10, 0, 0),
        author_id="A001",
        author_name="张三",
        content_snapshot="第一行内容\n第二行内容\n第三行内容",
        parent_version_id=None
    )


@pytest.fixture
def version_v2():
    """创建版本v2（增加了内容）"""
    return VersionRecord(
        patient_id="P001",
        record_id="R001",
        version_id="v2",
        timestamp=datetime(2024, 1, 15, 11, 0, 0),
        author_id="A001",
        author_name="张三",
        content_snapshot="第一行内容\n第二行内容\n新增的第四行内容",
        parent_version_id="v1"
    )


@pytest.fixture
def version_v3():
    """创建版本v3（修改了内容）"""
    return VersionRecord(
        patient_id="P001",
        record_id="R001",
        version_id="v3",
        timestamp=datetime(2024, 1, 15, 12, 0, 0),
        author_id="A002",
        author_name="李四",
        content_snapshot="第一行修改后\n第二行内容\n第三行内容",
        parent_version_id="v2"
    )


@pytest.fixture
def version_empty():
    """创建空内容版本"""
    return VersionRecord(
        patient_id="P001",
        record_id="R001",
        version_id="v_empty",
        timestamp=datetime(2024, 1, 15, 9, 0, 0),
        author_id="A001",
        author_name="张三",
        content_snapshot="",
        parent_version_id=None
    )


@pytest.fixture
def visualizer():
    """创建DiffVisualizer实例"""
    return DiffVisualizer(context_lines=3)


class TestDiffVisualizerInit:
    """测试DiffVisualizer初始化"""

    def test_init_default(self):
        """测试默认初始化"""
        viz = DiffVisualizer()
        assert viz.context_lines == 3
        assert viz.line_separator == '\n'

    def test_init_custom_context(self):
        """测试自定义上下文行数"""
        viz = DiffVisualizer(context_lines=5)
        assert viz.context_lines == 5

    def test_init_custom_separator(self):
        """测试自定义行分割符"""
        viz = DiffVisualizer(line_separator='\r\n')
        assert viz.line_separator == '\r\n'


class TestToColoredDiff:
    """测试ANSI彩色diff输出"""

    def test_to_colored_diff_basic(self, visualizer, version_v1, version_v2):
        """测试基本的彩色diff生成"""
        output = visualizer.to_colored_diff(version_v1, version_v2)

        # 验证包含关键元素
        assert 'Diff:' in output
        assert 'v1' in output
        assert 'v2' in output
        assert '张三' in output

    def test_to_colored_diff_contains_colors(self, visualizer, version_v1, version_v2):
        """测试输出包含ANSI颜色码"""
        output = visualizer.to_colored_diff(version_v1, version_v2)

        # 验证包含颜色码
        assert '\033[' in output or Colors.RESET in output  # ANSI escape sequence

    def test_to_colored_diff_identical_versions(self, visualizer, version_v1):
        """测试相同版本的无差异提示"""
        output = visualizer.to_colored_diff(version_v1, version_v1)

        assert '无差异' in output

    def test_to_colored_diff_empty_to_content(self, visualizer, version_empty, version_v1):
        """测试从空内容到有内容的diff"""
        output = visualizer.to_colored_diff(version_empty, version_v1)

        assert 'Diff:' in output
        assert 'v_empty' in output
        assert 'v1' in output


class TestToHtmlDiff:
    """测试HTML格式diff输出"""

    def test_to_html_diff_basic(self, visualizer, version_v1, version_v2):
        """测试基本的HTML diff生成"""
        output = visualizer.to_html_diff(version_v1, version_v2)

        # 验证包含HTML结构
        assert '<div class="diff-container">' in output
        assert '<table class="diff-table">' in output
        assert '</table>' in output
        assert '</div>' in output

    def test_to_html_diff_contains_version_info(self, visualizer, version_v1, version_v2):
        """测试HTML包含版本信息"""
        output = visualizer.to_html_diff(version_v1, version_v2)

        assert 'v1' in output
        assert 'v2' in output
        assert '张三' in output

    def test_to_html_diff_has_css_classes(self, visualizer, version_v1, version_v2):
        """测试HTML包含正确的CSS类"""
        output = visualizer.to_html_diff(version_v1, version_v2)

        assert 'diff-added' in output or 'diff-removed' in output
        assert 'diff-context' in output

    def test_to_html_diff_has_legend(self, visualizer, version_v1, version_v2):
        """测试HTML包含图例"""
        output = visualizer.to_html_diff(version_v1, version_v2)

        assert '新增行' in output
        assert '删除行' in output


class TestToSideBySide:
    """测试并排对比视图"""

    def test_to_side_by_side_basic(self, visualizer, version_v1, version_v2):
        """测试基本的并排视图生成"""
        output = visualizer.to_side_by_side(version_v1, version_v2)

        # 验证包含标题
        assert '并排对比' in output
        assert 'v1' in output
        assert 'v2' in output

    def test_to_side_by_side_with_custom_width(self, visualizer, version_v1, version_v2):
        """测试自定义宽度的并排视图"""
        output = visualizer.to_side_by_side(version_v1, version_v2, width=60)

        assert '并排对比' in output

    def test_to_side_by_side_identical(self, visualizer, version_v1):
        """测试相同版本的并排视图"""
        output = visualizer.to_side_by_side(version_v1, version_v1)

        assert '并排对比' in output


class TestHighlightAnomalyRegions:
    """测试异常区域高亮"""

    def test_highlight_anomaly_regions_empty(self, visualizer, version_v1, version_v2):
        """测试无异常时不修改输出"""
        output = visualizer.to_colored_diff(version_v1, version_v2)
        result = visualizer.highlight_anomaly_regions(output, [])

        assert result == output

    def test_highlight_anomaly_regions_with_anomaly(self, visualizer, version_v1, version_v2):
        """测试带异常的文本高亮"""
        output = visualizer.to_colored_diff(version_v1, version_v2)
        anomaly = TimeAnomaly(
            version_ids=["v2"],
            expected=datetime(2024, 1, 15, 13, 0),
            actual=datetime(2024, 1, 15, 11, 0)
        )
        result = visualizer.highlight_anomaly_regions(output, [anomaly])

        # 应该包含警告标记
        assert '⚠️' in result

    def test_highlight_anomaly_regions_html(self, visualizer, version_v1, version_v2):
        """测试HTML格式的异常高亮"""
        output = visualizer.to_html_diff(version_v1, version_v2)
        anomaly = TimeAnomaly(
            version_ids=["v2"],
            expected=datetime(2024, 1, 15, 13, 0),
            actual=datetime(2024, 1, 15, 11, 0)
        )
        result = visualizer.highlight_anomaly_regions(output, [anomaly])

        # 应该包含警告标记
        assert '⚠️' in result

    def test_highlight_anomaly_regions_html_adds_style(self, visualizer, version_v1, version_v2):
        """测试HTML异常高亮添加样式"""
        output = visualizer.to_html_diff(version_v1, version_v2)
        anomaly = TimeAnomaly(
            version_ids=["v2"],
            expected=datetime(2024, 1, 15, 13, 0),
            actual=datetime(2024, 1, 15, 11, 0)
        )
        result = visualizer.highlight_anomaly_regions(output, [anomaly])

        # 应该包含异常标记样式
        assert 'anomaly-marker' in result


class TestGetDiffStatistics:
    """测试Diff统计信息"""

    def test_get_diff_statistics_added(self, visualizer, version_empty, version_v1):
        """测试新增内容的统计"""
        stats = visualizer.get_diff_statistics(version_empty, version_v1)

        assert stats['version_from'] == 'v_empty'
        assert stats['version_to'] == 'v1'
        assert stats['lines_added'] >= 0
        assert stats['similarity'] >= 0
        assert 'from_author' in stats
        assert 'to_author' in stats

    def test_get_diff_statistics_modified(self, visualizer, version_v1, version_v3):
        """测试修改内容的统计"""
        stats = visualizer.get_diff_statistics(version_v1, version_v3)

        assert stats['version_from'] == 'v1'
        assert stats['version_to'] == 'v3'
        assert 'lines_added' in stats
        assert 'lines_removed' in stats
        assert 'similarity' in stats

    def test_get_diff_statistics_identical(self, visualizer, version_v1):
        """测试相同版本的统计"""
        stats = visualizer.get_diff_statistics(version_v1, version_v1)

        assert stats['lines_added'] == 0
        assert stats['lines_removed'] == 0
        assert stats['similarity'] == 1.0


class TestDiffLineParser:
    """测试Diff行解析"""

    def test_parse_diff_line_added(self, visualizer):
        """测试解析新增行"""
        prefix, color, content = visualizer._parse_diff_line("+新增内容")
        assert prefix == '+'
        assert color == Colors.GREEN
        assert content == '新增内容'

    def test_parse_diff_line_removed(self, visualizer):
        """测试解析删除行"""
        prefix, color, content = visualizer._parse_diff_line("-删除内容")
        assert prefix == '-'
        assert color == Colors.RED
        assert content == '删除内容'

    def test_parse_diff_line_context(self, visualizer):
        """测试解析上下文行"""
        prefix, color, content = visualizer._parse_diff_line(" 上下文内容")
        assert prefix == ' '
        assert content == '上下文内容'

    def test_parse_diff_line_location(self, visualizer):
        """测试解析位置行"""
        prefix, color, content = visualizer._parse_diff_line("@@ -1,3 +1,4 @@")
        assert prefix == '@'
        assert color == Colors.CYAN


class TestEscapeHtml:
    """测试HTML转义"""

    def test_escape_html_ampersand(self, visualizer):
        """测试转义&符号"""
        assert visualizer._escape_html('a & b') == 'a &amp; b'

    def test_escape_html_tags(self, visualizer):
        """测试转义HTML标签"""
        assert visualizer._escape_html('<div>') == '&lt;div&gt;'

    def test_escape_html_quotes(self, visualizer):
        """测试转义引号"""
        assert visualizer._escape_html('"quotes"') == '&quot;quotes&quot;'


class TestEdgeCases:
    """测试边界情况"""

    def test_multiline_content(self, visualizer):
        """测试多行内容"""
        v1 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v1",
            timestamp=datetime(2024, 1, 15, 10, 0, 0),
            author_id="A001",
            author_name="张三",
            content_snapshot="line1\nline2\nline3\nline4\nline5",
            parent_version_id=None
        )
        v2 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v2",
            timestamp=datetime(2024, 1, 15, 11, 0, 0),
            author_id="A001",
            author_name="张三",
            content_snapshot="line1\nline2 modified\nline3\nline4 new\nline5",
            parent_version_id="v1"
        )

        colored = visualizer.to_colored_diff(v1, v2)
        html = visualizer.to_html_diff(v1, v2)
        side_by_side = visualizer.to_side_by_side(v1, v2)

        assert len(colored) > 0
        assert len(html) > 0
        assert len(side_by_side) > 0

    def test_chinese_content(self, visualizer):
        """测试中文内容"""
        v1 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v1",
            timestamp=datetime(2024, 1, 15, 10, 0, 0),
            author_id="A001",
            author_name="医生甲",
            content_snapshot="患者姓名：张三\n主诉：头痛\n",
            parent_version_id=None
        )
        v2 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v2",
            timestamp=datetime(2024, 1, 15, 11, 0, 0),
            author_id="A001",
            author_name="医生甲",
            content_snapshot="患者姓名：张三\n主诉：头痛\n诊断：偏头痛",
            parent_version_id="v1"
        )

        colored = visualizer.to_colored_diff(v1, v2)
        html = visualizer.to_html_diff(v1, v2)

        assert '医生甲' in colored
        assert '医生甲' in html
        assert '张三' in colored
