"""
EMR Version Control Auditor - Graph Visualizer
病历版本控制审计器 - 版本图可视化模块

生成版本图的ASCII、Mermaid和HTML可视化输出
"""

from typing import List, Dict, Any, Optional, Set, Tuple
from datetime import datetime
import os

from ..version_graph import VersionGraph
from ..models import VersionRecord, Anomaly


class GraphVisualizerError(Exception):
    """图可视化异常"""
    pass


class GraphVisualizer:
    """
    版本图可视化器

    支持生成：
    - ASCII格式的版本树（终端显示）
    - Mermaid语法的版本图（嵌入Markdown）
    - 交互式HTML版本图（使用d3.js）
    """

    def __init__(self, version_graph: Optional[VersionGraph] = None):
        """
        初始化可视化器

        Args:
            version_graph: VersionGraph实例（可选，后续可通过set_graph设置）
        """
        self._graph = version_graph
        self._anomalies: List[Anomaly] = []
        self._anomaly_nodes: Set[str] = set()

    def set_graph(self, version_graph: VersionGraph) -> None:
        """
        设置版本图

        Args:
            version_graph: VersionGraph实例
        """
        self._graph = version_graph

    def set_anomalies(self, anomalies: List[Anomaly]) -> None:
        """
        设置异常列表，用于在图中标记

        Args:
            anomalies: 异常列表
        """
        self._anomalies = anomalies
        self._anomaly_nodes = set()
        for anomaly in anomalies:
            for vid in anomaly.version_ids:
                self._anomaly_nodes.add(vid)

    def _is_anomaly_node(self, version_id: str) -> bool:
        """检查节点是否包含异常"""
        return version_id in self._anomaly_nodes

    def _get_node_label(self, version: VersionRecord) -> str:
        """
        获取节点的显示标签

        Args:
            version: 版本记录

        Returns:
            节点标签字符串
        """
        time_str = version.timestamp.strftime("%m-%d %H:%M")
        author = version.author_name[:4]  # 截取前4个字符
        label = f"{version.version_id}\n{time_str}\n{author}"

        if self._is_anomaly_node(version.version_id):
            label = f"⚠️ {label}"

        return label

    def to_ascii(self) -> str:
        """
        生成ASCII格式的版本树

        Returns:
            ASCII版本的版本树字符串
        """
        if not self._graph or not self._graph.graph:
            return "版本图未构建"

        graph = self._graph.graph
        if graph.number_of_nodes() == 0:
            return "版本图为空"

        # 移除虚拟根节点
        if "__virtual_root__" in graph:
            graph = graph.copy()
            virtual_root = "__virtual_root__"
            children = list(graph.successors(virtual_root))
            graph.remove_node(virtual_root)
        else:
            children = []

        # 查找根节点（入度为0的节点）
        roots = [n for n in graph.nodes() if graph.in_degree(n) == 0]
        if not roots:
            roots = children if children else list(graph.nodes())[:1]

        lines: List[str] = []
        lines.append("=" * 60)
        lines.append("病历版本树 (EMR Version Tree)")
        lines.append("=" * 60)

        visited: Set[str] = set()

        def render_branch(node_id: str, prefix: str = "", is_last: bool = True, is_root: bool = True) -> None:
            """递归渲染分支"""
            if node_id in visited and not is_root:
                return

            visited.add(node_id)

            # 获取版本信息
            version = self._graph._version_map.get(node_id)
            if version:
                label = self._get_node_label(version)
                node_str = f"[{label}]"
            else:
                node_str = f"[{node_id}]"

            # 绘制连接线
            if is_root:
                lines.append(node_str)
            else:
                connector = "`-" if is_last else "|-"
                lines.append(f"{prefix}{connector}{node_str}")

            # 获取子节点
            children_list = list(graph.successors(node_id))
            for i, child_id in enumerate(children_list):
                is_child_last = (i == len(children_list) - 1)
                new_prefix = prefix + ("  " if is_last else "| ")
                render_branch(child_id, new_prefix, is_child_last, is_root=False)

        # 渲染每个根节点
        for i, root_id in enumerate(roots):
            is_last_root = (i == len(roots) - 1)
            if len(roots) > 1:
                lines.append(f"── 分支 {i + 1} ──")
            render_branch(root_id, is_last=is_last_root, is_root=True)
            if i < len(roots) - 1:
                lines.append("")

        # 图例
        lines.append("")
        lines.append("-" * 60)
        lines.append("图例 (Legend):")
        lines.append("  ⚠️ = 包含异常的版本")
        lines.append(f"  总版本数: {graph.number_of_nodes()}")
        lines.append(f"  总分支数: {len(self._graph.get_branch_points())}")

        return "\n".join(lines)

    def to_mermaid(self) -> str:
        """
        生成Mermaid语法的版本图

        Returns:
            Mermaid格式的版本图字符串
        """
        if not self._graph or not self._graph.graph:
            return "```mermaid\ngraph TD\n  版本图未构建\n```"

        graph = self._graph.graph

        lines: List[str] = ["```mermaid"]
        lines.append("flowchart TB")

        # 移除虚拟根节点进行渲染
        if "__virtual_root__" in graph:
            graph = graph.copy()
            graph.remove_node("__virtual_root__")

        # 收集所有边
        edges: List[Tuple[str, str]] = []
        for node_id in graph.nodes():
            version = self._graph._version_map.get(node_id)
            if version:
                # 为节点添加样式注释
                node_label = f"{node_id}<br/>{version.timestamp.strftime('%m-%d %H:%M')}<br/>{version.author_name}"
                if self._is_anomaly_node(node_id):
                    lines.append(f'  {node_id}["{node_label}"]:::anomaly')
                else:
                    lines.append(f'  {node_id}["{node_label}"]')

            for child_id in graph.successors(node_id):
                edges.append((node_id, child_id))

        # 绘制边
        for from_id, to_id in edges:
            lines.append(f"  {from_id} --> {to_id}")

        # 添加样式定义
        lines.append("")
        lines.append("  classDef anomaly fill:#ffcccc,stroke:#ff0000,stroke-width:2px")

        lines.append("```")

        return "\n".join(lines)

    def to_html(self, output_path: str) -> None:
        """
        生成交互式HTML版本图

        Args:
            output_path: HTML文件输出路径
        """
        if not self._graph or not self._graph.graph:
            raise GraphVisualizerError("版本图未构建，无法生成HTML")

        graph = self._graph.graph

        # 收集节点和边数据
        nodes_data: List[Dict[str, Any]] = []
        edges_data: List[Dict[str, Any]] = []

        # 节点索引映射
        node_index: Dict[str, int] = {}

        # 移除虚拟根节点
        if "__virtual_root__" in graph:
            graph = graph.copy()
            graph.remove_node("__virtual_root__")

        for i, node_id in enumerate(graph.nodes()):
            node_index[node_id] = i
            version = self._graph._version_map.get(node_id)
            if version:
                is_anomaly = self._is_anomaly_node(node_id)
                nodes_data.append({
                    'id': node_id,
                    'label': version.version_id,
                    'timestamp': version.timestamp.isoformat(),
                    'author': version.author_name,
                    'patient': version.patient_id,
                    'record': version.record_id,
                    'anomaly': is_anomaly,
                    'group': 'anomaly' if is_anomaly else 'normal'
                })

        for from_id, to_id in graph.edges():
            edges_data.append({
                'source': node_index.get(from_id, 0),
                'target': node_index.get(to_id, 0),
                'from': from_id,
                'to': to_id
            })

        # 生成HTML内容
        html_content = self._generate_html_template(nodes_data, edges_data)

        # 写入文件
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

    def _generate_html_template(self, nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> str:
        """生成HTML模板"""
        import json

        nodes_json = json.dumps(nodes, ensure_ascii=False)
        edges_json = json.dumps(edges, ensure_ascii=False)

        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>EMR Version Graph - 病历版本图</title>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/d3/7.8.5/d3.min.js"></script>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background: #1a1a2e;
            color: #eee;
            overflow: hidden;
        }}
        #container {{
            width: 100vw;
            height: 100vh;
            position: relative;
        }}
        #graph {{
            width: 100%;
            height: 100%;
        }}
        .node circle {{
            stroke: #fff;
            stroke-width: 2px;
            cursor: pointer;
            transition: all 0.3s;
        }}
        .node circle:hover {{
            stroke: #ffd700;
            stroke-width: 3px;
        }}
        .node.normal circle {{
            fill: #4a90d9;
        }}
        .node.anomaly circle {{
            fill: #ff6b6b;
        }}
        .node text {{
            font-size: 11px;
            fill: #fff;
            text-anchor: middle;
            pointer-events: none;
        }}
        .link {{
            stroke: #4a5568;
            stroke-width: 2px;
            fill: none;
        }}
        .link.anomaly-link {{
            stroke: #ff6b6b;
            stroke-dasharray: 5,5;
        }}
        #tooltip {{
            position: absolute;
            background: #2d3748;
            border: 1px solid #4a5568;
            border-radius: 8px;
            padding: 12px;
            font-size: 13px;
            pointer-events: none;
            opacity: 0;
            transition: opacity 0.2s;
            max-width: 300px;
            z-index: 1000;
            box-shadow: 0 4px 12px rgba(0,0,0,0.3);
        }}
        #tooltip.visible {{
            opacity: 1;
        }}
        #tooltip h4 {{
            color: #ffd700;
            margin-bottom: 8px;
            font-size: 14px;
        }}
        #tooltip p {{
            margin: 4px 0;
            color: #cbd5e0;
        }}
        #tooltip .label {{
            color: #718096;
            display: inline-block;
            width: 80px;
        }}
        #tooltip .anomaly-badge {{
            background: #ff6b6b;
            color: #fff;
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 11px;
            margin-left: 8px;
        }}
        #legend {{
            position: absolute;
            top: 20px;
            right: 20px;
            background: #2d3748;
            padding: 15px;
            border-radius: 8px;
            font-size: 12px;
            z-index: 100;
        }}
        #legend h3 {{
            color: #ffd700;
            margin-bottom: 10px;
        }}
        #legend .item {{
            display: flex;
            align-items: center;
            margin: 6px 0;
        }}
        #legend .dot {{
            width: 14px;
            height: 14px;
            border-radius: 50%;
            margin-right: 8px;
        }}
        #legend .dot.normal {{
            background: #4a90d9;
        }}
        #legend .dot.anomaly {{
            background: #ff6b6b;
        }}
        #title {{
            position: absolute;
            top: 20px;
            left: 20px;
            z-index: 100;
        }}
        #title h1 {{
            color: #ffd700;
            font-size: 20px;
        }}
        #title p {{
            color: #718096;
            font-size: 12px;
            margin-top: 4px;
        }}
    </style>
</head>
<body>
    <div id="container">
        <div id="title">
            <h1>病历版本控制图谱</h1>
            <p>EMR Version Control Graph</p>
        </div>
        <div id="legend">
            <h3>图例</h3>
            <div class="item">
                <div class="dot normal"></div>
                <span>正常版本</span>
            </div>
            <div class="item">
                <div class="dot anomaly"></div>
                <span>异常版本</span>
            </div>
        </div>
        <div id="graph"></div>
        <div id="tooltip"></div>
    </div>

    <script>
        const nodes = {nodes_json};
        const edges = {edges_json};

        const width = window.innerWidth;
        const height = window.innerHeight;

        const svg = d3.select("#graph")
            .append("svg")
            .attr("width", width)
            .attr("height", height);

        // 创建力导向图
        const simulation = d3.forceSimulation(nodes)
            .force("link", d3.forceLink(edges).id(d => d.index).distance(100))
            .force("charge", d3.forceManyBody().strength(-300))
            .force("center", d3.forceCenter(width / 2, height / 2))
            .force("collision", d3.forceCollide().radius(40));

        // 绘制边
        const link = svg.append("g")
            .selectAll("line")
            .data(edges)
            .join("line")
            .attr("class", d => d.anomaly_link ? "link anomaly-link" : "link");

        // 绘制节点组
        const node = svg.append("g")
            .selectAll("g")
            .data(nodes)
            .join("g")
            .attr("class", d => "node " + d.group)
            .call(d3.drag()
                .on("start", dragstarted)
                .on("drag", dragged)
                .on("end", dragended));

        // 节点圆形
        node.append("circle")
            .attr("r", 20);

        // 节点标签
        node.append("text")
            .attr("dy", 4)
            .text(d => d.label);

        // tooltip
        const tooltip = d3.select("#tooltip");

        node.on("mouseover", function(event, d) {{
            tooltip.classed("visible", true);
            const anomalyBadge = d.anomaly ? '<span class="anomaly-badge">异常</span>' : '';
            tooltip.html(`
                <h4>${{d.label}}${{anomalyBadge}}</h4>
                <p><span class="label">患者:</span> ${{d.patient}}</p>
                <p><span class="label">病历:</span> ${{d.record}}</p>
                <p><span class="label">时间:</span> ${{new Date(d.timestamp).toLocaleString('zh-CN')}}</p>
                <p><span class="label">作者:</span> ${{d.author}}</p>
            `);
        }})
        .on("mousemove", function(event) {{
            tooltip
                .style("left", (event.pageX + 15) + "px")
                .style("top", (event.pageY - 10) + "px");
        }})
        .on("mouseout", function() {{
            tooltip.classed("visible", false);
        }});

        simulation.on("tick", () => {{
            link
                .attr("x1", d => d.source.x)
                .attr("y1", d => d.source.y)
                .attr("x2", d => d.target.x)
                .attr("y2", d => d.target.y);

            node.attr("transform", d => `translate(${{d.x}},${{d.y}})`);
        }});

        function dragstarted(event) {{
            if (!event.active) simulation.alphaTarget(0.3).restart();
            event.subject.fx = event.subject.x;
            event.subject.fy = event.subject.y;
        }}

        function dragged(event) {{
            event.subject.fx = event.x;
            event.subject.fy = event.y;
        }}

        function dragended(event) {{
            if (!event.active) simulation.alphaTarget(0);
            event.subject.fx = null;
            event.subject.fy = null;
        }}

        // 窗口大小调整
        window.addEventListener('resize', () => {{
            svg.attr("width", window.innerWidth).attr("height", window.innerHeight);
            simulation.force("center", d3.forceCenter(window.innerWidth / 2, window.innerHeight / 2));
            simulation.alpha(0.3).restart();
        }});
    </script>
</body>
</html>"""

    def render_anomaly_markers(self, graph: 'nx.DiGraph') -> 'nx.DiGraph':
        """
        在图上标记异常位置

        Args:
            graph: networkx有向图

        Returns:
            添加了异常标记的图
        """
        if not graph:
            return graph

        for node_id in graph.nodes():
            if self._is_anomaly_node(node_id):
                # 添加异常标记到节点属性
                if 'anomaly' not in graph.nodes[node_id]:
                    graph.nodes[node_id]['anomaly'] = True

        return graph

    def get_statistics(self) -> Dict[str, Any]:
        """
        获取可视化统计信息

        Returns:
            包含统计信息的字典
        """
        if not self._graph:
            return {
                'total_nodes': 0,
                'total_edges': 0,
                'anomaly_nodes': 0,
                'normal_nodes': 0
            }

        graph = self._graph.graph
        total = graph.number_of_nodes() if graph else 0

        # 移除虚拟根节点计数
        if "__virtual_root__" in graph:
            total -= 1

        return {
            'total_nodes': total,
            'total_edges': graph.number_of_edges() if graph else 0,
            'anomaly_nodes': len(self._anomaly_nodes),
            'normal_nodes': total - len(self._anomaly_nodes)
        }
