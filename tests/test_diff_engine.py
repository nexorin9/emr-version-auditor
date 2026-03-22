"""
EMR Version Control Auditor - Diff Engine Tests
病历版本控制审计器 - Diff引擎单元测试
"""

import pytest
from datetime import datetime
from src.diff_engine import DiffEngine
from src.models import VersionRecord, Modification


@pytest.fixture
def sample_version1():
    """创建第一个示例版本"""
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
def sample_version2():
    """创建第二个示例版本"""
    return VersionRecord(
        patient_id="P001",
        record_id="R001",
        version_id="v2",
        timestamp=datetime(2024, 1, 15, 11, 0, 0),
        author_id="A001",
        author_name="张三",
        content_snapshot="第一行内容\n第二行修改后\n第三行内容\n第四行新增",
        parent_version_id="v1"
    )


@pytest.fixture
def empty_version():
    """创建空内容版本"""
    return VersionRecord(
        patient_id="P001",
        record_id="R001",
        version_id="v0",
        timestamp=datetime(2024, 1, 15, 9, 0, 0),
        author_id="A001",
        author_name="张三",
        content_snapshot="",
        parent_version_id=None
    )


@pytest.fixture
def diff_engine():
    """创建DiffEngine实例"""
    return DiffEngine()


class TestDiffEngineComputeDiff:
    """测试compute_diff方法"""

    def test_compute_diff_modified(self, diff_engine, sample_version1, sample_version2):
        """测试修改内容的diff计算"""
        mod = diff_engine.compute_diff(sample_version1, sample_version2)

        assert isinstance(mod, Modification)
        assert mod.version_from == "v1"
        assert mod.version_to == "v2"
        assert mod.diff_type == "modified"
        # unified_diff: "第二行内容"->"第二行修改后" 算 1删除+1新增, "第四行新增" 算 1新增
        # 所以 lines_added = 2, lines_removed = 1
        assert mod.lines_added == 2
        assert mod.lines_removed == 1
        assert mod.content_delta == 1  # 2-1=1

    def test_compute_diff_added(self, diff_engine, empty_version, sample_version1):
        """测试新增内容的diff计算"""
        mod = diff_engine.compute_diff(empty_version, sample_version1)

        assert mod.diff_type == "added"
        assert mod.lines_added > 0
        assert mod.lines_removed == 0

    def test_compute_diff_removed(self, diff_engine, sample_version1, empty_version):
        """测试删除内容的diff计算"""
        mod = diff_engine.compute_diff(sample_version1, empty_version)

        assert mod.diff_type == "removed"
        assert mod.lines_removed > 0
        assert mod.lines_added == 0

    def test_compute_diff_identical(self, diff_engine, sample_version1):
        """测试相同内容的diff计算"""
        mod = diff_engine.compute_diff(sample_version1, sample_version1)

        assert mod.diff_type == "identical"
        assert mod.lines_added == 0
        assert mod.lines_removed == 0

    def test_compute_diff_empty_both(self, diff_engine, empty_version):
        """测试两个空内容的diff计算"""
        mod = diff_engine.compute_diff(empty_version, empty_version)

        assert mod.diff_type == "identical"
        assert mod.lines_added == 0
        assert mod.lines_removed == 0


class TestDiffEngineGetUnifiedDiff:
    """测试get_unified_diff方法"""

    def test_get_unified_diff_format(self, diff_engine, sample_version1, sample_version2):
        """测试unified diff格式"""
        diff_str = diff_engine.get_unified_diff(sample_version1, sample_version2)

        assert isinstance(diff_str, str)
        assert "---" in diff_str
        assert "+++" in diff_str
        assert "@@" in diff_str

    def test_get_unified_diff_for_modification(self, diff_engine, sample_version1, sample_version2):
        """测试获取上次计算的diff"""
        diff_engine.compute_diff(sample_version1, sample_version2)
        diff_str = diff_engine.get_unified_diff_for_modification()

        assert isinstance(diff_str, str)
        assert "---" in diff_str
        assert "+++" in diff_str

    def test_get_unified_diff_no_previous(self, diff_engine):
        """测试未进行diff计算时返回空字符串"""
        diff_str = diff_engine.get_unified_diff_for_modification()
        assert diff_str == ""


class TestDiffEngineChunked:
    """测试分块处理"""

    def test_compute_diff_chunked_small_content(self, diff_engine, sample_version1, sample_version2):
        """测试小内容的分块处理（不应分块）"""
        mod, diffs = diff_engine.compute_diff_chunked(sample_version1, sample_version2)

        assert isinstance(mod, Modification)
        assert isinstance(diffs, list)

    def test_compute_diff_chunked_large_content(self, diff_engine):
        """测试大内容的分块处理"""
        # 创建超大内容
        large_content1 = "\n".join([f"原内容第{i}行" for i in range(1000)])
        large_content2 = "\n".join([f"新内容第{i}行" for i in range(1000)])

        v1 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v1",
            timestamp=datetime(2024, 1, 15, 10, 0, 0),
            author_id="A001",
            author_name="张三",
            content_snapshot=large_content1,
            parent_version_id=None
        )

        v2 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v2",
            timestamp=datetime(2024, 1, 15, 11, 0, 0),
            author_id="A001",
            author_name="张三",
            content_snapshot=large_content2,
            parent_version_id="v1"
        )

        mod, diffs = diff_engine.compute_diff_chunked(v1, v2)

        assert isinstance(mod, Modification)
        assert isinstance(diffs, list)
        assert mod.diff_type == "modified"


class TestDiffEngineSimilarity:
    """测试相似度计算"""

    def test_similarity_identical(self, diff_engine, sample_version1):
        """测试完全相同的版本相似度为1"""
        similarity = DiffEngine.similarity(sample_version1, sample_version1)
        assert similarity == 1.0

    def test_similarity_different(self, diff_engine, sample_version1, sample_version2):
        """测试不同版本的相似度"""
        similarity = DiffEngine.similarity(sample_version1, sample_version2)
        assert 0 < similarity < 1

    def test_similarity_both_empty(self, diff_engine, empty_version):
        """测试两个空版本的相似度为1"""
        similarity = DiffEngine.similarity(empty_version, empty_version)
        assert similarity == 1.0

    def test_similarity_one_empty(self, diff_engine, empty_version, sample_version1):
        """测试一个空版本的相似度为0"""
        similarity = DiffEngine.similarity(empty_version, sample_version1)
        assert similarity == 0.0


class TestDiffEngineStatistics:
    """测试统计信息"""

    def test_get_statistics_with_data(self, diff_engine, sample_version1, sample_version2):
        """测试有数据时的统计信息"""
        diff_engine.compute_diff(sample_version1, sample_version2)
        stats = diff_engine.get_statistics()

        assert stats['version_from'] == "v1"
        assert stats['version_to'] == "v2"
        assert stats['diff_type'] == "modified"
        assert stats['lines_added'] == 2
        assert stats['lines_removed'] == 1
        assert 'total_changes' in stats

    def test_get_statistics_no_data(self, diff_engine):
        """测试无数据时的统计信息"""
        stats = diff_engine.get_statistics()

        assert stats['version_from'] is None
        assert stats['version_to'] is None
        assert stats['diff_type'] is None
        assert stats['lines_added'] == 0
        assert stats['lines_removed'] == 0


class TestDiffEngineEdgeCases:
    """测试边界情况"""

    def test_none_content(self, diff_engine):
        """测试None内容"""
        v1 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v1",
            timestamp=datetime(2024, 1, 15, 10, 0, 0),
            author_id="A001",
            author_name="张三",
            content_snapshot=None,
            parent_version_id=None
        )
        v2 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v2",
            timestamp=datetime(2024, 1, 15, 11, 0, 0),
            author_id="A001",
            author_name="张三",
            content_snapshot="有内容",
            parent_version_id="v1"
        )

        mod = diff_engine.compute_diff(v1, v2)
        assert mod.diff_type == "added"

    def test_custom_line_separator(self):
        """测试自定义行分隔符"""
        engine = DiffEngine(line_separator="\r\n")
        v1 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v1",
            timestamp=datetime(2024, 1, 15, 10, 0, 0),
            author_id="A001",
            author_name="张三",
            content_snapshot="line1\r\nline2",
            parent_version_id=None
        )
        v2 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v2",
            timestamp=datetime(2024, 1, 15, 11, 0, 0),
            author_id="A001",
            author_name="张三",
            content_snapshot="line1\r\nline2\r\nline3",
            parent_version_id="v1"
        )

        mod = engine.compute_diff(v1, v2)
        assert mod.lines_added == 1

    def test_context_lines(self):
        """测试上下文行数设置"""
        engine = DiffEngine(context_lines=5)
        v1 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v1",
            timestamp=datetime(2024, 1, 15, 10, 0, 0),
            author_id="A001",
            author_name="张三",
            content_snapshot="line1\nline2\nline3\nline4\nline5\nline6\nline7\nline8",
            parent_version_id=None
        )
        v2 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v2",
            timestamp=datetime(2024, 1, 15, 11, 0, 0),
            author_id="A001",
            author_name="张三",
            content_snapshot="line1\nline2\nline3\nline4_modified\nline5\nline6\nline7\nline8",
            parent_version_id="v1"
        )

        diff_str = engine.get_unified_diff(v1, v2)
        assert "@@" in diff_str
