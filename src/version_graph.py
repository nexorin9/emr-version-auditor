"""
EMR Version Control Auditor - Version Graph Builder
病历版本控制审计器 - 版本图构建器

将病历版本历史构建为有向无环图（DAG），类似Git的版本树
"""

import networkx as nx
from typing import List, Tuple, Optional, Dict, Any
from datetime import datetime

from .models import VersionRecord


class VersionGraphError(Exception):
    """版本图异常"""
    pass


class VersionGraph:
    """
    病历版本图构建器

    将病历版本历史构建为有向无环图（DAG），支持：
    - 构建版本图
    - 检测分支和合并
    - 查找版本间的路径
    - 拓扑排序
    """

    def __init__(self):
        """初始化版本图"""
        self._graph: Optional[nx.DiGraph] = None
        self._versions: List[VersionRecord] = []
        self._version_map: Dict[str, VersionRecord] = {}

    @property
    def graph(self) -> Optional[nx.DiGraph]:
        """获取构建的图"""
        return self._graph

    @property
    def versions(self) -> List[VersionRecord]:
        """获取版本列表"""
        return self._versions

    def build_graph(self, versions: List[VersionRecord]) -> nx.DiGraph:
        """
        从版本列表构建有向无环图

        Args:
            versions: VersionRecord列表

        Returns:
            networkx.DiGraph对象

        Raises:
            VersionGraphError: 图构建失败
        """
        if not versions:
            self._graph = nx.DiGraph()
            self._versions = []
            self._version_map = {}
            return self._graph

        self._versions = sorted(versions, key=lambda v: v.timestamp)
        self._version_map = {v.version_id: v for v in self._versions}

        self._graph = nx.DiGraph()

        # 添加所有版本作为节点
        for version in self._versions:
            self._graph.add_node(
                version.version_id,
                patient_id=version.patient_id,
                record_id=version.record_id,
                timestamp=version.timestamp,
                author_id=version.author_id,
                author_name=version.author_name,
                parent_version_id=version.parent_version_id
            )

        # 添加边（基于parent_version_id关系）
        for version in self._versions:
            if version.parent_version_id and \
               version.parent_version_id in self._version_map and \
               version.parent_version_id != version.version_id:  # 防止自循环
                self._graph.add_edge(
                    version.parent_version_id,
                    version.version_id,
                    timestamp=version.timestamp
                )

        # 如果存在没有parent的版本，添加虚拟根节点
        roots = self._find_roots()
        if len(roots) > 1:
            # 多个根节点，添加虚拟根节点连接它们
            virtual_root = "__virtual_root__"
            self._graph.add_node(virtual_root, is_virtual=True)
            for root_id in roots:
                self._graph.add_edge(virtual_root, root_id)

        return self._graph

    def _find_roots(self) -> List[str]:
        """查找所有根节点（没有父节点的版本）"""
        roots = []
        for version_id in self._graph.nodes():
            if self._graph.in_degree(version_id) == 0:
                roots.append(version_id)
        return roots

    def find_branches(self) -> List[List[VersionRecord]]:
        """
        检测版本图中的分支

        分支定义为：从根节点出发，存在多个子路径的节点

        Returns:
            分支列表，每个分支是VersionRecord列表
        """
        if not self._graph or self._graph.number_of_nodes() == 0:
            return []

        branches: List[List[VersionRecord]] = []

        # 查找所有出度大于1的节点（分支点）
        for node_id in self._graph.nodes():
            if self._graph.out_degree(node_id) > 1:
                # 这是一个分支点，获取其所有后续路径
                for successor in self._graph.successors(node_id):
                    path = self._get_path_from_node(successor)
                    if path:
                        branches.append(path)

        # 如果没有找到明显分支，但有多个叶节点，说明可能存在并行分支
        if not branches:
            leaves = self._get_leaves()
            if len(leaves) > 1:
                roots = self._find_roots()
                for root_id in roots:
                    for leaf_id in leaves:
                        if root_id != leaf_id:
                            try:
                                path = self.get_version_path(
                                    self._version_map.get(root_id),
                                    self._version_map.get(leaf_id)
                                )
                                if path and len(path) > 1:
                                    branches.append(path)
                            except (VersionGraphError, nx.NetworkXNoPath):
                                continue

        return branches

    def _get_leaves(self) -> List[str]:
        """获取所有叶节点（没有子节点的版本）"""
        leaves = []
        for node_id in self._graph.nodes():
            if self._graph.out_degree(node_id) == 0:
                leaves.append(node_id)
        return leaves

    def _get_path_from_node(self, start_id: str) -> List[VersionRecord]:
        """获取从指定节点到叶节点的路径"""
        path = []
        current_id = start_id

        while current_id:
            if current_id in self._version_map:
                path.append(self._version_map[current_id])
            if current_id not in self._graph or self._graph.out_degree(current_id) == 0:
                break
            successors = list(self._graph.successors(current_id))
            current_id = successors[0] if successors else None

        return path

    def find_merges(self) -> List[Tuple[VersionRecord, List[VersionRecord]]]:
        """
        检测版本图中的合并点

        合并定义为：多个父节点合并到一个子节点（一个版本有多个直接父版本）

        Returns:
            合并列表，每个元素是 (子版本, 父版本列表)
        """
        if not self._graph or self._graph.number_of_nodes() == 0:
            return []

        merges: List[Tuple[VersionRecord, List[VersionRecord]]] = []

        # 查找入度大于1的节点（合并点）
        for node_id in self._graph.nodes():
            if self._graph.in_degree(node_id) > 1:
                if node_id in self._version_map:
                    child_version = self._version_map[node_id]
                    parent_versions = []
                    for parent_id in self._graph.predecessors(node_id):
                        if parent_id in self._version_map and parent_id != "__virtual_root__":
                            parent_versions.append(self._version_map[parent_id])
                    if parent_versions:
                        merges.append((child_version, parent_versions))

        return merges

    def get_version_path(
        self,
        v1: Optional[VersionRecord],
        v2: Optional[VersionRecord]
    ) -> List[VersionRecord]:
        """
        获取两个版本之间的路径

        Args:
            v1: 起始版本
            v2: 目标版本

        Returns:
            从v1到v2的VersionRecord列表

        Raises:
            VersionGraphError: 版本不存在或路径不存在
        """
        if not self._graph:
            raise VersionGraphError("图未构建，请先调用build_graph()")

        if v1 is None or v2 is None:
            raise VersionGraphError("版本不能为None")

        if v1.version_id not in self._graph:
            raise VersionGraphError(f"版本 {v1.version_id} 不在图中")
        if v2.version_id not in self._graph:
            raise VersionGraphError(f"版本 {v2.version_id} 不在图中")

        try:
            path_ids = nx.shortest_path(self._graph, v1.version_id, v2.version_id)
        except nx.NetworkXNoPath:
            raise VersionGraphError(
                f"版本 {v1.version_id} 和 {v2.version_id} 之间不存在路径"
            )

        return [self._version_map[vid] for vid in path_ids if vid in self._version_map]

    def get_topo_order(self) -> List[VersionRecord]:
        """
        获取版本的拓扑排序（按时间顺序）

        Returns:
            按拓扑排序的VersionRecord列表
        """
        if not self._graph or self._graph.number_of_nodes() == 0:
            return []

        # 移除虚拟根节点进行排序
        graph_copy = self._graph.copy()
        if "__virtual_root__" in graph_copy:
            graph_copy.remove_node("__virtual_root__")

        try:
            topo_ids = list(nx.topological_sort(graph_copy))
        except nx.NetworkXError:
            # 如果图有环，返回按时间排序
            return sorted(self._versions, key=lambda v: v.timestamp)

        return [self._version_map[vid] for vid in topo_ids if vid in self._version_map]

    def get_branch_points(self) -> List[VersionRecord]:
        """
        获取所有分支点（出度大于1的节点）

        Returns:
            分支点VersionRecord列表
        """
        if not self._graph:
            return []

        branch_points = []
        for node_id in self._graph.nodes():
            if self._graph.out_degree(node_id) > 1 and node_id in self._version_map:
                branch_points.append(self._version_map[node_id])

        return branch_points

    def get_children(self, version: VersionRecord) -> List[VersionRecord]:
        """
        获取指定版本的所有子版本

        Args:
            version: 父版本

        Returns:
            子版本列表
        """
        if not self._graph or version.version_id not in self._graph:
            return []

        children = []
        for child_id in self._graph.successors(version.version_id):
            if child_id in self._version_map:
                children.append(self._version_map[child_id])

        return children

    def get_parents(self, version: VersionRecord) -> List[VersionRecord]:
        """
        获取指定版本的所有父版本

        Args:
            version: 子版本

        Returns:
            父版本列表
        """
        if not self._graph or version.version_id not in self._graph:
            return []

        parents = []
        for parent_id in self._graph.predecessors(version.version_id):
            if parent_id in self._version_map and parent_id != "__virtual_root__":
                parents.append(self._version_map[parent_id])

        return parents

    def get_graph_info(self) -> Dict[str, Any]:
        """
        获取图的统计信息

        Returns:
            包含图统计信息的字典
        """
        if not self._graph:
            return {
                'node_count': 0,
                'edge_count': 0,
                'branch_count': 0,
                'merge_count': 0,
                'is_dag': True,
            }

        return {
            'node_count': self._graph.number_of_nodes() - (1 if "__virtual_root__" in self._graph else 0),
            'edge_count': self._graph.number_of_edges() - (self._graph.out_degree("__virtual_root__") if "__virtual_root__" in self._graph else 0),
            'branch_count': len(self.get_branch_points()),
            'merge_count': len(self.find_merges()),
            'is_dag': nx.is_directed_acyclic_graph(self._graph),
        }

    def to_dict(self) -> Dict[str, Any]:
        """
        将图转换为字典格式

        Returns:
            包含图结构的字典
        """
        if not self._graph:
            return {'nodes': [], 'edges': []}

        nodes = []
        for node_id in self._graph.nodes():
            if node_id == "__virtual_root__":
                continue
            if node_id in self._version_map:
                v = self._version_map[node_id]
                nodes.append({
                    'version_id': v.version_id,
                    'patient_id': v.patient_id,
                    'record_id': v.record_id,
                    'timestamp': v.timestamp.isoformat(),
                    'author_name': v.author_name,
                })

        edges = []
        for u, v in self._graph.edges():
            if u != "__virtual_root__":
                edges.append({'from': u, 'to': v})

        return {'nodes': nodes, 'edges': edges}