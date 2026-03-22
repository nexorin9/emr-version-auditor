"""
Tests for Blame Analyzer
病历版本控制审计器 - Blame归因分析器测试
"""

import pytest
from datetime import datetime, timedelta
from src.blame import BlameAnalyzer, AuthorBlame, LineBlame
from src.models import VersionRecord, Modification, AuthorStats


def create_version(version_id: str, author_id: str, author_name: str,
                   timestamp: datetime, content: str,
                   parent_version_id: str = None) -> VersionRecord:
    """创建测试用版本记录"""
    return VersionRecord(
        patient_id="P001",
        record_id="R001",
        version_id=version_id,
        timestamp=timestamp,
        author_id=author_id,
        author_name=author_name,
        content_snapshot=content,
        parent_version_id=parent_version_id,
    )


class TestBlameAnalyzer:
    """BlameAnalyzer测试类"""

    def test_analyze_basic(self):
        """测试基本的blame分析"""
        versions = [
            create_version("v1", "A001", "医生张三",
                           datetime(2024, 1, 1, 9, 0), "第一行\n第二行\n第三行"),
            create_version("v2", "A002", "护士李四",
                           datetime(2024, 1, 1, 10, 0), "第一行\n第二行\n第三行\n第四行",
                           parent_version_id="v1"),
            create_version("v3", "A001", "医生张三",
                           datetime(2024, 1, 1, 11, 0), "第一行\n第二行\n第三行\n第四行\n第五行",
                           parent_version_id="v2"),
        ]

        modifications = [
            Modification(version_from="v1", version_to="v2", diff_type="modified",
                        lines_added=1, lines_removed=0),
            Modification(version_from="v2", version_to="v3", diff_type="modified",
                        lines_added=1, lines_removed=0),
        ]

        analyzer = BlameAnalyzer()
        blames = analyzer.analyze(versions, modifications)

        assert len(blames) == 3
        assert blames["v1"].author_id == "A001"
        assert blames["v1"].author_name == "医生张三"
        assert blames["v2"].author_id == "A002"
        assert blames["v3"].author_id == "A001"

    def test_get_author_stats(self):
        """测试获取作者统计信息"""
        versions = [
            create_version("v1", "A001", "医生张三",
                           datetime(2024, 1, 1, 9, 0), "第一行\n第二行"),
            create_version("v2", "A002", "护士李四",
                           datetime(2024, 1, 1, 10, 0), "第一行\n第二行\n第三行",
                           parent_version_id="v1"),
        ]

        modifications = [
            Modification(version_from="v1", version_to="v2", diff_type="modified",
                        lines_added=1, lines_removed=0),
        ]

        analyzer = BlameAnalyzer()
        analyzer.analyze(versions, modifications)
        stats = analyzer.get_author_stats(versions)

        assert len(stats) >= 2
        author_ids = [s.author_id for s in stats]
        assert "A001" in author_ids
        assert "A002" in author_ids

    def test_get_blame_report(self):
        """测试生成blame报告"""
        versions = [
            create_version("v1", "A001", "医生张三",
                           datetime(2024, 1, 1, 9, 0), "第一行\n第二行"),
            create_version("v2", "A002", "护士李四",
                           datetime(2024, 1, 1, 10, 0), "第一行\n第二行\n第三行",
                           parent_version_id="v1"),
        ]

        modifications = [
            Modification(version_from="v1", version_to="v2", diff_type="modified",
                        lines_added=1, lines_removed=0),
        ]

        analyzer = BlameAnalyzer()
        analyzer.analyze(versions, modifications)
        report = analyzer.get_blame_report()

        assert "EMR Version Blame Report" in report
        assert "医生张三" in report
        assert "护士李四" in report

    def test_get_line_blame(self):
        """测试获取行的blame归属"""
        v1 = create_version("v1", "A001", "医生张三",
                           datetime(2024, 1, 1, 9, 0), "第一行\n第二行\n第三行")
        v2 = create_version("v2", "A002", "护士李四",
                           datetime(2024, 1, 1, 10, 0), "第一行\n第二行\n第三行\n第四行",
                           parent_version_id="v1")

        analyzer = BlameAnalyzer()
        line_blame = analyzer.get_line_blame(v1, v2)

        assert len(line_blame) >= 3
        # 新增的行应该归属v2的作者
        assert line_blame[4] == "A002"  # 第四行是新增的

    def test_get_line_blame_detailed(self):
        """测试获取详细的行blame信息"""
        v1 = create_version("v1", "A001", "医生张三",
                           datetime(2024, 1, 1, 9, 0), "第一行\n第二行")
        v2 = create_version("v2", "A002", "护士李四",
                           datetime(2024, 1, 1, 10, 0), "第一行\n修改的第二行\n第三行",
                           parent_version_id="v1")

        analyzer = BlameAnalyzer()
        line_blames = analyzer.get_line_blame_detailed(v1, v2)

        assert len(line_blames) >= 3
        # 检查每条记录都有正确的字段
        for lb in line_blames:
            assert isinstance(lb.line_number, int)
            assert isinstance(lb.content, str)
            assert isinstance(lb.author_id, str)
            assert isinstance(lb.author_name, str)

    def test_get_blame_summary(self):
        """测试获取blame摘要"""
        versions = [
            create_version("v1", "A001", "医生张三",
                           datetime(2024, 1, 1, 9, 0), "第一行\n第二行"),
            create_version("v2", "A002", "护士李四",
                           datetime(2024, 1, 1, 10, 0), "第一行\n第二行\n第三行",
                           parent_version_id="v1"),
            create_version("v3", "A001", "医生张三",
                           datetime(2024, 1, 1, 11, 0), "第一行\n第二行\n第三行\n第四行",
                           parent_version_id="v2"),
        ]

        modifications = [
            Modification(version_from="v1", version_to="v2", diff_type="modified",
                        lines_added=1, lines_removed=0),
            Modification(version_from="v2", version_to="v3", diff_type="modified",
                        lines_added=1, lines_removed=0),
        ]

        analyzer = BlameAnalyzer()
        analyzer.analyze(versions, modifications)
        summary = analyzer.get_blame_summary()

        assert summary['total_versions'] == 3
        assert summary['total_authors'] >= 2
        assert summary['most_active_author'] == "医生张三"
        assert summary['max_modifications'] >= 2

    def test_empty_versions(self):
        """测试空版本列表"""
        analyzer = BlameAnalyzer()
        blames = analyzer.analyze([], [])
        assert len(blames) == 0

        report = analyzer.get_blame_report()
        assert "No blame data available" in report

    def test_single_version(self):
        """测试单个版本"""
        versions = [
            create_version("v1", "A001", "医生张三",
                           datetime(2024, 1, 1, 9, 0), "第一行\n第二行"),
        ]

        analyzer = BlameAnalyzer()
        blames = analyzer.analyze(versions, [])

        assert len(blames) == 1
        assert blames["v1"].author_id == "A001"
        assert blames["v1"].lines_owned == 2

    def test_author_activity_timeline(self):
        """测试作者活动时间线"""
        versions = [
            create_version("v1", "A001", "医生张三",
                           datetime(2024, 1, 1, 9, 0), "第一行"),
            create_version("v2", "A002", "护士李四",
                           datetime(2024, 1, 1, 10, 0), "第一行\n第二行",
                           parent_version_id="v1"),
        ]

        modifications = [
            Modification(version_from="v1", version_to="v2", diff_type="modified",
                        lines_added=1, lines_removed=0),
        ]

        analyzer = BlameAnalyzer()
        analyzer.analyze(versions, modifications)
        timeline = analyzer.get_author_activity_timeline()

        assert len(timeline) >= 2
        # 检查时间线是按时间排序的
        for i in range(1, len(timeline)):
            assert timeline[i][0] >= timeline[i-1][0]

    def test_line_blame_with_identical_content(self):
        """测试内容完全相同的版本"""
        content = "第一行\n第二行\n第三行"
        v1 = create_version("v1", "A001", "医生张三",
                           datetime(2024, 1, 1, 9, 0), content)
        v2 = create_version("v2", "A002", "护士李四",
                           datetime(2024, 1, 1, 10, 0), content,
                           parent_version_id="v1")

        analyzer = BlameAnalyzer()
        line_blame = analyzer.get_line_blame(v1, v2)

        # 内容相同，所有行应该保持v1的作者归属
        assert len(line_blame) == 3

    def test_line_blame_with_deleted_lines(self):
        """测试删除行的情况"""
        v1 = create_version("v1", "A001", "医生张三",
                           datetime(2024, 1, 1, 9, 0), "第一行\n第二行\n第三行")
        v2 = create_version("v2", "A002", "护士李四",
                           datetime(2024, 1, 1, 10, 0), "第一行",
                           parent_version_id="v1")

        analyzer = BlameAnalyzer()
        line_blame = analyzer.get_line_blame(v1, v2)

        # 保留的行应该归属v2作者
        assert line_blame[1] == "A002"


class TestAuthorBlame:
    """AuthorBlame数据类测试"""

    def test_to_dict(self):
        """测试AuthorBlame转字典"""
        blame = AuthorBlame(
            version_id="v1",
            author_id="A001",
            author_name="医生张三",
            timestamp=datetime(2024, 1, 1, 9, 0),
            lines_owned=10,
            lines_modified=5,
            ownership_ratio=0.5,
        )

        d = blame.to_dict()
        assert d['version_id'] == "v1"
        assert d['author_id'] == "A001"
        assert d['author_name'] == "医生张三"
        assert d['lines_owned'] == 10
        assert d['lines_modified'] == 5
        assert d['ownership_ratio'] == 0.5


class TestLineBlame:
    """LineBlame数据类测试"""

    def test_to_dict(self):
        """测试LineBlame转字典"""
        blame = LineBlame(
            line_number=1,
            content="第一行内容",
            author_id="A001",
            author_name="医生张三",
            version_id="v1",
            timestamp=datetime(2024, 1, 1, 9, 0),
        )

        d = blame.to_dict()
        assert d['line_number'] == 1
        assert d['content'] == "第一行内容"
        assert d['author_id'] == "A001"
        assert d['author_name'] == "医生张三"
        assert d['version_id'] == "v1"
