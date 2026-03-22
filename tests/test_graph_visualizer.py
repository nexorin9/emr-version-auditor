"""
EMR Version Control Auditor - Graph Visualizer Tests
病历版本控制审计器 - 版本图可视化单元测试
"""

import pytest
import os
import tempfile
from datetime import datetime, timedelta

from src.version_graph import VersionGraph
from src.models import (
    VersionRecord, Anomaly, AnomalyType, AnomalySeverity, TimeAnomaly
)
from src.visualize.graph import GraphVisualizer, GraphVisualizerError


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
            content_snapshot="分支A后续内容",
            parent_version_id="v2a"
        ),
        VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v3b",
            timestamp=base_time + timedelta(hours=2),
            author_id="A002",
            author_name="李四",
            content_snapshot="分支B后续内容",
            parent_version_id="v2b"
        ),
    ]


@pytest.fixture
def version_graph(linear_versions):
    """创建版本图实例"""
    graph = VersionGraph()
    graph.build_graph(linear_versions)
    return graph


@pytest.fixture
def branched_graph(branched_versions):
    """创建带分支的版本图实例"""
    graph = VersionGraph()
    graph.build_graph(branched_versions)
    return graph


@pytest.fixture
def visualizer(version_graph):
    """创建可视化器实例"""
    return GraphVisualizer(version_graph)


class TestGraphVisualizerInit:
    """测试GraphVisualizer初始化"""

    def test_init_with_graph(self, version_graph):
        """测试使用版本图初始化"""
        viz = GraphVisualizer(version_graph)
        assert viz._graph is version_graph

    def test_init_without_graph(self):
        """测试不使用版本图初始化"""
        viz = GraphVisualizer()
        assert viz._graph is None

    def test_set_graph(self, version_graph):
        """测试设置版本图"""
        viz = GraphVisualizer()
        viz.set_graph(version_graph)
        assert viz._graph is version_graph

    def test_set_anomalies(self):
        """测试设置异常列表"""
        viz = GraphVisualizer()
        anomalies = [
            TimeAnomaly(
                version_ids=["v1", "v2"],
                expected=datetime(2024, 1, 15, 10, 0),
                actual=datetime(2024, 1, 15, 9, 0)
            )
        ]
        viz.set_anomalies(anomalies)
        assert len(viz._anomaly_nodes) == 2
        assert "v1" in viz._anomaly_nodes
        assert "v2" in viz._anomaly_nodes


class TestToAscii:
    """测试ASCII格式输出"""

    def test_to_ascii_linear(self, visualizer):
        """测试线性版本的ASCII输出"""
        ascii_output = visualizer.to_ascii()
        assert "病历版本树" in ascii_output
        assert "v1" in ascii_output
        assert "v2" in ascii_output
        assert "v3" in ascii_output
        assert "张三" in ascii_output
        assert "李四" in ascii_output

    def test_to_ascii_empty_graph(self):
        """测试空图的ASCII输出"""
        viz = GraphVisualizer()
        assert "版本图未构建" in viz.to_ascii()

    def test_to_ascii_no_graph_set(self):
        """测试未设置图时的输出"""
        viz = GraphVisualizer()
        assert "版本图未构建" in viz.to_ascii()

    def test_to_ascii_with_anomaly_markers(self, version_graph):
        """测试带异常标记的ASCII输出"""
        viz = GraphVisualizer(version_graph)
        anomaly = TimeAnomaly(
            version_ids=["v2"],
            expected=datetime(2024, 1, 15, 11, 0),
            actual=datetime(2024, 1, 15, 10, 0)
        )
        viz.set_anomalies([anomaly])

        ascii_output = viz.to_ascii()
        assert "⚠️" in ascii_output

    def test_to_ascii_statistics(self, visualizer):
        """测试ASCII输出包含统计信息"""
        ascii_output = visualizer.to_ascii()
        assert "总版本数" in ascii_output
        assert "3" in ascii_output


class TestToMermaid:
    """测试Mermaid格式输出"""

    def test_to_mermaid_basic(self, visualizer):
        """测试基本的Mermaid输出"""
        mermaid_output = visualizer.to_mermaid()
        assert "```mermaid" in mermaid_output
        assert "flowchart" in mermaid_output
        assert "v1" in mermaid_output
        assert "v2" in mermaid_output
        assert "v3" in mermaid_output

    def test_to_mermaid_edges(self, visualizer):
        """测试Mermaid输出包含边"""
        mermaid_output = visualizer.to_mermaid()
        assert "-->" in mermaid_output

    def test_to_mermaid_empty_graph(self):
        """测试空图的Mermaid输出"""
        viz = GraphVisualizer()
        assert "版本图未构建" in viz.to_mermaid()

    def test_to_mermaid_anomaly_styling(self, version_graph):
        """测试Mermaid异常样式"""
        viz = GraphVisualizer(version_graph)
        anomaly = TimeAnomaly(
            version_ids=["v2"],
            expected=datetime(2024, 1, 15, 11, 0),
            actual=datetime(2024, 1, 15, 10, 0)
        )
        viz.set_anomalies([anomaly])

        mermaid_output = viz.to_mermaid()
        assert "anomaly" in mermaid_output
        assert "fill:#ffcccc" in mermaid_output


class TestToHtml:
    """测试HTML格式输出"""

    def test_to_html_basic(self, visualizer):
        """测试基本的HTML生成"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8') as f:
            output_path = f.name

        try:
            visualizer.to_html(output_path)
            assert os.path.exists(output_path)

            with open(output_path, 'r', encoding='utf-8') as f:
                content = f.read()
                assert "<!DOCTYPE html>" in content
                assert "d3" in content
                assert "v1" in content
                assert "v2" in content
                assert "v3" in content
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_to_html_empty_graph_raises_error(self):
        """测试空图生成HTML时抛出异常"""
        viz = GraphVisualizer()
        with pytest.raises(GraphVisualizerError):
            viz.to_html("/tmp/test.html")

    def test_to_html_contains_nodes_data(self, visualizer):
        """测试HTML包含节点数据"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8') as f:
            output_path = f.name

        try:
            visualizer.to_html(output_path)

            with open(output_path, 'r', encoding='utf-8') as f:
                content = f.read()
                assert "nodes" in content
                assert '"id"' in content or "'id'" in content
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_to_html_contains_edges_data(self, visualizer):
        """测试HTML包含边数据"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8') as f:
            output_path = f.name

        try:
            visualizer.to_html(output_path)

            with open(output_path, 'r', encoding='utf-8') as f:
                content = f.read()
                assert "edges" in content
                assert '"source"' in content or "'source'" in content
                assert '"target"' in content or "'target'" in content
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_to_html_with_anomaly_nodes(self, version_graph):
        """测试带异常节点的HTML生成"""
        viz = GraphVisualizer(version_graph)
        anomaly = TimeAnomaly(
            version_ids=["v2"],
            expected=datetime(2024, 1, 15, 11, 0),
            actual=datetime(2024, 1, 15, 10, 0)
        )
        viz.set_anomalies([anomaly])

        with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8') as f:
            output_path = f.name

        try:
            viz.to_html(output_path)

            with open(output_path, 'r', encoding='utf-8') as f:
                content = f.read()
                assert "anomaly" in content.lower()
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)


class TestRenderAnomalyMarkers:
    """测试异常标记渲染"""

    def test_render_anomaly_markers_empty(self, visualizer):
        """测试空图的异常标记"""
        import networkx as nx
        graph = nx.DiGraph()
        result = visualizer.render_anomaly_markers(graph)
        assert result is graph

    def test_render_anomaly_markers_with_anomaly(self, version_graph):
        """测试带异常的异常标记"""
        viz = GraphVisualizer(version_graph)
        anomaly = TimeAnomaly(
            version_ids=["v2"],
            expected=datetime(2024, 1, 15, 11, 0),
            actual=datetime(2024, 1, 15, 10, 0)
        )
        viz.set_anomalies([anomaly])

        result = viz.render_anomaly_markers(version_graph.graph)
        assert result is version_graph.graph
        assert result.nodes["v2"].get("anomaly") is True


class TestGetStatistics:
    """测试统计信息"""

    def test_get_statistics_with_graph(self, visualizer):
        """测试获取统计信息"""
        stats = visualizer.get_statistics()
        assert stats['total_nodes'] == 3
        assert stats['total_edges'] == 2
        assert stats['normal_nodes'] == 3
        assert stats['anomaly_nodes'] == 0

    def test_get_statistics_with_anomalies(self, version_graph):
        """测试带异常的统计信息"""
        viz = GraphVisualizer(version_graph)
        anomaly = TimeAnomaly(
            version_ids=["v1", "v2"],
            expected=datetime(2024, 1, 15, 11, 0),
            actual=datetime(2024, 1, 15, 10, 0)
        )
        viz.set_anomalies([anomaly])

        stats = viz.get_statistics()
        assert stats['total_nodes'] == 3
        assert stats['anomaly_nodes'] == 2
        assert stats['normal_nodes'] == 1

    def test_get_statistics_no_graph(self):
        """测试无图时的统计信息"""
        viz = GraphVisualizer()
        stats = viz.get_statistics()
        assert stats['total_nodes'] == 0
        assert stats['total_edges'] == 0


class TestBranchedGraphVisualization:
    """测试分支图可视化"""

    def test_to_ascii_branched(self, branched_graph):
        """测试分支版本的ASCII输出"""
        viz = GraphVisualizer(branched_graph)
        ascii_output = viz.to_ascii()
        assert "v1" in ascii_output
        assert "v2a" in ascii_output
        assert "v2b" in ascii_output
        assert "分支" in ascii_output

    def test_to_mermaid_branched(self, branched_graph):
        """测试分支版本的Mermaid输出"""
        viz = GraphVisualizer(branched_graph)
        mermaid_output = viz.to_mermaid()
        assert "v2a" in mermaid_output
        assert "v2b" in mermaid_output

    def test_to_html_branched(self, branched_graph):
        """测试分支版本的HTML生成"""
        viz = GraphVisualizer(branched_graph)

        with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8') as f:
            output_path = f.name

        try:
            viz.to_html(output_path)
            assert os.path.exists(output_path)
        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)
