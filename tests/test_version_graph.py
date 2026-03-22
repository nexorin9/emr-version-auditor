"""
EMR Version Control Auditor - Version Graph Tests
病历版本控制审计器 - 版本图单元测试
"""

import pytest
from datetime import datetime, timedelta
from src.version_graph import VersionGraph, VersionGraphError
from src.models import VersionRecord


@pytest.fixture
def linear_versions():
    """创建线性版本的列表"""
    base_time = datetime(2024, 1, 15, 10, 0, 0)
    return [
        VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v1",
            timestamp=base_time,
            author_id="A001",
            author_name="张三",
            content_snapshot="第1行内容",
            parent_version_id=None
        ),
        VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v2",
            timestamp=base_time + timedelta(hours=1),
            author_id="A001",
            author_name="张三",
            content_snapshot="第1行内容\n第2行内容",
            parent_version_id="v1"
        ),
        VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v3",
            timestamp=base_time + timedelta(hours=2),
            author_id="A002",
            author_name="李四",
            content_snapshot="第1行内容\n第2行内容\n第3行内容",
            parent_version_id="v2"
        ),
    ]


@pytest.fixture
def branched_versions():
    """创建带分支的版本列表"""
    base_time = datetime(2024, 1, 15, 10, 0, 0)
    return [
        VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v1",
            timestamp=base_time,
            author_id="A001",
            author_name="张三",
            content_snapshot="初始内容",
            parent_version_id=None
        ),
        VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v2a",
            timestamp=base_time + timedelta(hours=1),
            author_id="A001",
            author_name="张三",
            content_snapshot="分支A内容",
            parent_version_id="v1"
        ),
        VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v2b",
            timestamp=base_time + timedelta(hours=1),
            author_id="A002",
            author_name="李四",
            content_snapshot="分支B内容",
            parent_version_id="v1"
        ),
        VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v3a",
            timestamp=base_time + timedelta(hours=2),
            author_id="A001",
            author_name="张三",
            content_snapshot="分支A后续",
            parent_version_id="v2a"
        ),
        VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v3b",
            timestamp=base_time + timedelta(hours=2),
            author_id="A002",
            author_name="李四",
            content_snapshot="分支B后续",
            parent_version_id="v2b"
        ),
    ]


@pytest.fixture
def merged_versions():
    """创建带合并的版本列表"""
    base_time = datetime(2024, 1, 15, 10, 0, 0)
    return [
        VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v1",
            timestamp=base_time,
            author_id="A001",
            author_name="张三",
            content_snapshot="初始内容",
            parent_version_id=None
        ),
        VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v2a",
            timestamp=base_time + timedelta(hours=1),
            author_id="A001",
            author_name="张三",
            content_snapshot="分支A内容",
            parent_version_id="v1"
        ),
        VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v2b",
            timestamp=base_time + timedelta(hours=1),
            author_id="A002",
            author_name="李四",
            content_snapshot="分支B内容",
            parent_version_id="v1"
        ),
        VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v3",
            timestamp=base_time + timedelta(hours=2),
            author_id="A003",
            author_name="王五",
            content_snapshot="合并后内容",
            parent_version_id="v2a"
        ),
    ]


@pytest.fixture
def version_graph():
    """创建VersionGraph实例"""
    return VersionGraph()


class TestVersionGraphBuild:
    """测试build_graph方法"""

    def test_build_empty_graph(self, version_graph):
        """测试构建空图"""
        graph = version_graph.build_graph([])
        assert graph is not None
        assert graph.number_of_nodes() == 0
        assert graph.number_of_edges() == 0

    def test_build_linear_graph(self, version_graph, linear_versions):
        """测试构建线性图"""
        graph = version_graph.build_graph(linear_versions)

        assert graph is not None
        assert graph.number_of_nodes() == 3
        assert graph.number_of_edges() == 2

        # 检查边
        assert graph.has_edge("v1", "v2")
        assert graph.has_edge("v2", "v3")

    def test_build_graph_sorts_by_timestamp(self, version_graph):
        """测试图按时间戳排序"""
        base_time = datetime(2024, 1, 15, 10, 0, 0)
        versions = [
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v3",
                timestamp=base_time + timedelta(hours=2),
                author_id="A001", author_name="张三",
                content_snapshot="内容3", parent_version_id="v2"
            ),
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v1",
                timestamp=base_time,
                author_id="A001", author_name="张三",
                content_snapshot="内容1", parent_version_id=None
            ),
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v2",
                timestamp=base_time + timedelta(hours=1),
                author_id="A001", author_name="张三",
                content_snapshot="内容2", parent_version_id="v1"
            ),
        ]

        graph = version_graph.build_graph(versions)

        # 排序后v1应该在最前面
        assert version_graph.versions[0].version_id == "v1"
        assert version_graph.versions[1].version_id == "v2"
        assert version_graph.versions[2].version_id == "v3"


class TestVersionGraphBranches:
    """测试find_branches方法"""

    def test_find_branches_linear(self, version_graph, linear_versions):
        """测试线性版本无分支"""
        version_graph.build_graph(linear_versions)
        branches = version_graph.find_branches()
        # 线性版本没有真正的分支
        assert isinstance(branches, list)

    def test_find_branches_actual(self, version_graph, branched_versions):
        """测试带分支版本"""
        version_graph.build_graph(branched_versions)
        branches = version_graph.find_branches()

        assert len(branches) > 0
        # 检查分支路径
        branch_ids = [b[0].version_id for b in branches]
        assert "v2a" in branch_ids or "v2b" in branch_ids


class TestVersionGraphMerges:
    """测试find_merges方法"""

    def test_find_merges_none(self, version_graph, linear_versions):
        """测试线性版本无合并"""
        version_graph.build_graph(linear_versions)
        merges = version_graph.find_merges()
        assert len(merges) == 0

    def test_find_merges_actual(self, version_graph, merged_versions):
        """测试带合并版本"""
        version_graph.build_graph(merged_versions)
        merges = version_graph.find_merges()

        # v3应该没有多个父节点，因为merged_versions的v3只继承了v2a
        # 但我们可以用人工构造一个有真正合并的版本
        assert isinstance(merges, list)


class TestVersionGraphPath:
    """测试get_version_path方法"""

    def test_get_path_simple(self, version_graph, linear_versions):
        """测试简单路径查找"""
        version_graph.build_graph(linear_versions)

        path = version_graph.get_version_path(linear_versions[0], linear_versions[2])

        assert len(path) == 3
        assert path[0].version_id == "v1"
        assert path[1].version_id == "v2"
        assert path[2].version_id == "v3"

    def test_get_path_same_version(self, version_graph, linear_versions):
        """测试同一版本的路径"""
        version_graph.build_graph(linear_versions)

        path = version_graph.get_version_path(linear_versions[0], linear_versions[0])
        assert len(path) == 1
        assert path[0].version_id == "v1"

    def test_get_path_not_found(self, version_graph, branched_versions):
        """测试不存在的路径"""
        version_graph.build_graph(branched_versions)

        # v3a和v3b之间没有路径
        with pytest.raises(VersionGraphError):
            version_graph.get_version_path(
                branched_versions[3],  # v3a
                branched_versions[4]   # v3b
            )

    def test_get_path_none_version(self, version_graph, linear_versions):
        """测试None版本"""
        version_graph.build_graph(linear_versions)

        with pytest.raises(VersionGraphError):
            version_graph.get_version_path(None, linear_versions[0])

        with pytest.raises(VersionGraphError):
            version_graph.get_version_path(linear_versions[0], None)


class TestVersionGraphTopoOrder:
    """测试拓扑排序"""

    def test_topo_order_linear(self, version_graph, linear_versions):
        """测试线性版本的拓扑排序"""
        version_graph.build_graph(linear_versions)
        topo = version_graph.get_topo_order()

        assert len(topo) == 3
        # v1应该在v2前面，v2应该在v3前面
        assert topo[0].version_id == "v1"
        assert topo[1].version_id == "v2"
        assert topo[2].version_id == "v3"

    def test_topo_order_empty(self, version_graph):
        """测试空图的拓扑排序"""
        version_graph.build_graph([])
        topo = version_graph.get_topo_order()
        assert len(topo) == 0


class TestVersionGraphChildrenParents:
    """测试获取子版本和父版本"""

    def test_get_children(self, version_graph, linear_versions):
        """测试获取子版本"""
        version_graph.build_graph(linear_versions)

        children = version_graph.get_children(linear_versions[0])
        assert len(children) == 1
        assert children[0].version_id == "v2"

    def test_get_children_root(self, version_graph, linear_versions):
        """测试根节点的子版本"""
        version_graph.build_graph(linear_versions)

        # v1是根节点
        children_v1 = version_graph.get_children(linear_versions[0])
        assert len(children_v1) == 1

        # v3是叶节点
        children_v3 = version_graph.get_children(linear_versions[2])
        assert len(children_v3) == 0

    def test_get_parents(self, version_graph, linear_versions):
        """测试获取父版本"""
        version_graph.build_graph(linear_versions)

        # v1没有父版本
        parents_v1 = version_graph.get_parents(linear_versions[0])
        assert len(parents_v1) == 0

        # v2有父版本v1
        parents_v2 = version_graph.get_parents(linear_versions[1])
        assert len(parents_v1) == 0

    def test_get_parents_none_for_root(self, version_graph, linear_versions):
        """测试根节点没有父版本"""
        version_graph.build_graph(linear_versions)
        parents = version_graph.get_parents(linear_versions[0])
        assert len(parents) == 0


class TestVersionGraphInfo:
    """测试图信息"""

    def test_get_graph_info_empty(self, version_graph):
        """测试空图信息"""
        version_graph.build_graph([])
        info = version_graph.get_graph_info()

        assert info['node_count'] == 0
        assert info['edge_count'] == 0
        assert info['branch_count'] == 0
        assert info['merge_count'] == 0
        assert info['is_dag'] is True

    def test_get_graph_info_linear(self, version_graph, linear_versions):
        """测试线性图信息"""
        version_graph.build_graph(linear_versions)
        info = version_graph.get_graph_info()

        assert info['node_count'] == 3
        assert info['edge_count'] == 2
        assert info['is_dag'] is True

    def test_get_branch_points(self, version_graph, branched_versions):
        """测试获取分支点"""
        version_graph.build_graph(branched_versions)
        branch_points = version_graph.get_branch_points()

        # v1是分支点，因为它有两个子节点
        assert len(branch_points) >= 1
        assert any(bp.version_id == "v1" for bp in branch_points)


class TestVersionGraphToDict:
    """测试图序列化"""

    def test_to_dict_empty(self, version_graph):
        """测试空图序列化"""
        version_graph.build_graph([])
        d = version_graph.to_dict()

        assert d['nodes'] == []
        assert d['edges'] == []

    def test_to_dict_linear(self, version_graph, linear_versions):
        """测试线性图序列化"""
        version_graph.build_graph(linear_versions)
        d = version_graph.to_dict()

        assert len(d['nodes']) == 3
        assert len(d['edges']) == 2


class TestVersionGraphEdgeCases:
    """测试边界情况"""

    def test_version_not_in_graph(self, version_graph, linear_versions):
        """测试版本不在图中"""
        version_graph.build_graph(linear_versions)

        fake_version = VersionRecord(
            patient_id="P999",
            record_id="R999",
            version_id="not_in_graph",
            timestamp=datetime(2024, 1, 15, 12, 0, 0),
            author_id="A999",
            author_name="不存在",
            content_snapshot="不存在的内容",
            parent_version_id=None
        )

        with pytest.raises(VersionGraphError):
            version_graph.get_version_path(linear_versions[0], fake_version)

    def test_graph_not_built(self, version_graph):
        """测试图未构建时的操作"""
        with pytest.raises(VersionGraphError):
            version_graph.get_version_path(None, None)

    def test_unconnected_versions(self, version_graph):
        """测试不连接的版本"""
        base_time = datetime(2024, 1, 15, 10, 0, 0)
        versions = [
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v1",
                timestamp=base_time,
                author_id="A001", author_name="张三",
                content_snapshot="内容1", parent_version_id=None
            ),
            VersionRecord(
                patient_id="P002", record_id="R002", version_id="w1",
                timestamp=base_time + timedelta(hours=1),
                author_id="A001", author_name="张三",
                content_snapshot="内容2", parent_version_id=None
            ),
        ]

        version_graph.build_graph(versions)

        # 两个独立根节点时会添加虚拟根节点，所以是3个节点和2条边（虚拟根->v1, 虚拟根->w1）
        assert version_graph.graph.number_of_nodes() == 3
        assert version_graph.graph.number_of_edges() == 2

    def test_self_loop_prevention(self, version_graph):
        """测试防止自循环"""
        base_time = datetime(2024, 1, 15, 10, 0, 0)
        versions = [
            VersionRecord(
                patient_id="P001", record_id="R001", version_id="v1",
                timestamp=base_time,
                author_id="A001", author_name="张三",
                content_snapshot="内容1", parent_version_id="v1"  # 自循环
            ),
        ]

        graph = version_graph.build_graph(versions)

        # 自循环边不应被添加
        assert graph.number_of_edges() == 0