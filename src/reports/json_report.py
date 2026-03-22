"""
EMR Version Control Auditor - JSON Report Generator
病历版本控制审计器 - JSON报告生成器

生成结构化的JSON格式报告，便于其他系统集成。
支持pretty print和compact两种格式。
"""

import json
from typing import Dict, List, Optional, Any
from datetime import datetime

from ..models import (
    AnalysisResult, VersionRecord, Modification, Anomaly, AuthorStats,
    AnomalyType, AnomalySeverity
)
from ..version_graph import VersionGraph


class JSONReportGenerator:
    """
    JSON报告生成器

    生成符合标准JSON Schema的审计报告，包含：
    - versions: 版本记录列表
    - modifications: 修改记录列表
    - anomalies: 异常记录列表
    - author_stats: 作者统计数据
    - graph: 版本图结构

    支持pretty print和compact两种输出格式。
    """

    def __init__(self):
        """初始化JSON报告生成器"""
        self._analysis_result: Optional[AnalysisResult] = None

    def to_json(
        self,
        analysis_result: AnalysisResult,
        pretty: bool = True
    ) -> str:
        """
        将分析结果转换为JSON格式字符串

        Args:
            analysis_result: 分析结果
            pretty: 是否使用pretty print格式（True=缩进格式化，False=紧凑格式）

        Returns:
            JSON格式字符串
        """
        self._analysis_result = analysis_result
        data = self._build_report_data()

        if pretty:
            return json.dumps(data, indent=2, ensure_ascii=False)
        else:
            return json.dumps(data, ensure_ascii=False, separators=(',', ':'))

    def to_file(
        self,
        analysis_result: AnalysisResult,
        output_path: str,
        pretty: bool = True
    ) -> None:
        """
        将分析结果直接写入JSON文件

        Args:
            analysis_result: 分析结果
            output_path: 输出文件路径
            pretty: 是否使用pretty print格式
        """
        json_str = self.to_json(analysis_result, pretty=pretty)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(json_str)

    def _build_report_data(self) -> Dict[str, Any]:
        """
        构建报告数据结构

        Returns:
            包含完整报告数据的字典
        """
        if not self._analysis_result:
            return self._empty_report()

        result = self._analysis_result

        return {
            "schema_version": "1.0",
            "generated_at": datetime.now().isoformat(),
            "summary": self._build_summary(result),
            "versions": self._build_versions(result.versions),
            "modifications": self._build_modifications(result.modifications),
            "anomalies": self._build_anomalies(result.anomalies),
            "author_stats": self._build_author_stats(result.author_stats),
            "graph": self._build_graph(result),
        }

    def _empty_report(self) -> Dict[str, Any]:
        """返回空报告结构"""
        return {
            "schema_version": "1.0",
            "generated_at": datetime.now().isoformat(),
            "summary": {
                "total_versions": 0,
                "total_modifications": 0,
                "total_anomalies": 0,
                "total_authors": 0,
                "anomaly_count_by_type": {},
                "anomaly_count_by_severity": {},
            },
            "versions": [],
            "modifications": [],
            "anomalies": [],
            "author_stats": {},
            "graph": {"nodes": [], "edges": []},
        }

    def _build_summary(self, result: AnalysisResult) -> Dict[str, Any]:
        """
        构建摘要部分

        Args:
            result: 分析结果

        Returns:
            摘要数据字典
        """
        versions = result.versions
        anomalies = result.anomalies

        unique_patients = len(set(v.patient_id for v in versions))
        unique_records = len(set(v.record_id for v in versions))
        unique_authors = len(set(v.author_id for v in versions))

        return {
            "total_versions": len(versions),
            "total_patients": unique_patients,
            "total_records": unique_records,
            "total_modifications": len(result.modifications),
            "total_anomalies": len(anomalies),
            "total_authors": unique_authors,
            "anomaly_count_by_type": result.get_anomaly_count_by_type(),
            "anomaly_count_by_severity": result.get_anomaly_count_by_severity(),
        }

    def _build_versions(self, versions: List[VersionRecord]) -> List[Dict[str, Any]]:
        """
        构建版本列表

        Args:
            versions: 版本记录列表

        Returns:
            版本数据字典列表
        """
        return [v.to_dict() for v in versions]

    def _build_modifications(
        self,
        modifications: List[Modification]
    ) -> List[Dict[str, Any]]:
        """
        构建修改记录列表

        Args:
            modifications: 修改记录列表

        Returns:
            修改记录数据字典列表
        """
        return [m.to_dict() for m in modifications]

    def _build_anomalies(self, anomalies: List[Anomaly]) -> List[Dict[str, Any]]:
        """
        构建异常列表

        Args:
            anomalies: 异常记录列表

        Returns:
            异常数据字典列表
        """
        return [a.to_dict() for a in anomalies]

    def _build_author_stats(
        self,
        author_stats: Dict[str, AuthorStats]
    ) -> Dict[str, Dict[str, Any]]:
        """
        构建作者统计数据

        Args:
            author_stats: 作者统计数据字典

        Returns:
            作者统计数据字典（key为author_id）
        """
        return {k: v.to_dict() for k, v in author_stats.items()}

    def _build_graph(self, result: AnalysisResult) -> Dict[str, Any]:
        """
        构建版本图结构

        Args:
            result: 分析结果

        Returns:
            版本图数据字典
        """
        version_graph = result.version_graph

        if not version_graph:
            return {
                "info": {
                    "node_count": 0,
                    "edge_count": 0,
                    "branch_count": 0,
                    "merge_count": 0,
                    "is_dag": True,
                },
                "nodes": [],
                "edges": [],
            }

        # 获取图统计信息
        graph_info = version_graph.get_graph_info()

        # 构建节点列表
        nodes = []
        for version in result.versions:
            nodes.append({
                "version_id": version.version_id,
                "patient_id": version.patient_id,
                "record_id": version.record_id,
                "timestamp": version.timestamp.isoformat(),
                "author_id": version.author_id,
                "author_name": version.author_name,
                "parent_version_id": version.parent_version_id,
            })

        # 构建边列表
        edges = []
        if hasattr(version_graph, '_graph') and version_graph._graph:
            for u, v in version_graph._graph.edges():
                if u != "__virtual_root__":
                    edges.append({"from": u, "to": v})

        # 获取分支和合并信息
        branches = version_graph.find_branches()
        merges = version_graph.find_merges()

        return {
            "info": graph_info,
            "nodes": nodes,
            "edges": edges,
            "branches": [
                [{"version_id": v.version_id, "timestamp": v.timestamp.isoformat()}
                 for v in branch]
                for branch in branches
            ],
            "merges": [
                {
                    "child": {
                        "version_id": child.version_id,
                        "timestamp": child.timestamp.isoformat()
                    },
                    "parents": [
                        {"version_id": p.version_id, "timestamp": p.timestamp.isoformat()}
                        for p in parents
                    ]
                }
                for child, parents in merges
            ],
        }

    def get_schema(self) -> Dict[str, Any]:
        """
        返回JSON Schema文档

        Returns:
            描述报告结构的JSON Schema
        """
        return {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "title": "EMR Version Audit Report",
            "description": "病历版本控制审计报告的JSON Schema",
            "type": "object",
            "required": ["schema_version", "generated_at", "summary", "versions", "anomalies"],
            "properties": {
                "schema_version": {
                    "type": "string",
                    "description": "Schema版本号"
                },
                "generated_at": {
                    "type": "string",
                    "format": "date-time",
                    "description": "报告生成时间"
                },
                "summary": {
                    "type": "object",
                    "description": "审计摘要统计",
                    "properties": {
                        "total_versions": {"type": "integer"},
                        "total_patients": {"type": "integer"},
                        "total_records": {"type": "integer"},
                        "total_modifications": {"type": "integer"},
                        "total_anomalies": {"type": "integer"},
                        "total_authors": {"type": "integer"},
                        "anomaly_count_by_type": {"type": "object"},
                        "anomaly_count_by_severity": {"type": "object"},
                    }
                },
                "versions": {
                    "type": "array",
                    "description": "版本记录列表",
                    "items": {
                        "type": "object",
                        "properties": {
                            "patient_id": {"type": "string"},
                            "record_id": {"type": "string"},
                            "version_id": {"type": "string"},
                            "timestamp": {"type": "string"},
                            "author_id": {"type": "string"},
                            "author_name": {"type": "string"},
                            "content_snapshot": {"type": "string"},
                            "parent_version_id": {"type": ["string", "null"]},
                        }
                    }
                },
                "modifications": {
                    "type": "array",
                    "description": "修改记录列表",
                    "items": {
                        "type": "object",
                        "properties": {
                            "version_from": {"type": "string"},
                            "version_to": {"type": "string"},
                            "diff_type": {"type": "string"},
                            "lines_added": {"type": "integer"},
                            "lines_removed": {"type": "integer"},
                            "content_delta": {"type": "integer"},
                        }
                    }
                },
                "anomalies": {
                    "type": "array",
                    "description": "异常记录列表",
                    "items": {
                        "type": "object",
                        "properties": {
                            "anomaly_type": {"type": "string"},
                            "severity": {"type": "string"},
                            "version_ids": {"type": "array", "items": {"type": "string"}},
                            "description": {"type": "string"},
                            "details": {"type": "object"},
                            "timestamp": {"type": ["string", "null"]},
                        }
                    }
                },
                "author_stats": {
                    "type": "object",
                    "description": "作者统计数据"
                },
                "graph": {
                    "type": "object",
                    "description": "版本图结构",
                    "properties": {
                        "info": {"type": "object"},
                        "nodes": {"type": "array"},
                        "edges": {"type": "array"},
                        "branches": {"type": "array"},
                        "merges": {"type": "array"},
                    }
                }
            }
        }


def create_json_report(
    analysis_result: AnalysisResult,
    pretty: bool = True
) -> str:
    """
    创建JSON报告的便捷函数

    Args:
        analysis_result: 分析结果
        pretty: 是否使用pretty print格式

    Returns:
        JSON格式报告字符串
    """
    generator = JSONReportGenerator()
    return generator.to_json(analysis_result, pretty=pretty)


def save_json_report(
    analysis_result: AnalysisResult,
    output_path: str,
    pretty: bool = True
) -> None:
    """
    保存JSON报告到文件的便捷函数

    Args:
        analysis_result: 分析结果
        output_path: 输出文件路径
        pretty: 是否使用pretty print格式
    """
    generator = JSONReportGenerator()
    generator.to_file(analysis_result, output_path, pretty=pretty)