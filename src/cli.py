"""
EMR Version Control Auditor - CLI Main Entry
病历版本控制审计器 - 命令行主入口

支持分析、报告生成、版本图展示和交互式浏览
"""

import argparse
import sys
import os
from pathlib import Path
from typing import List, Optional

from . import (
    VersionRecord,
    Modification,
    AuthorStats,
    AnalysisResult,
)
from .loaders import LoaderFactory, LoaderFactoryError
from .diff_engine import DiffEngine
from .version_graph import VersionGraph
from .anomaly_detector import AnomalyDetector
from .blame import BlameAnalyzer
from .visualize.graph import GraphVisualizer
from .visualize.diff import DiffVisualizer
from .performance import (
    PerformanceAnalyzer,
    DiffCache,
    IncrementalAnalyzer,
    ParallelProcessor,
)


class EMRVersionAuditorCLI:
    """EMR版本审计器命令行工具"""

    def __init__(self, use_cache: bool = True, use_incremental: bool = True,
                 use_parallel: bool = True, max_workers: int = None):
        self.versions: List[VersionRecord] = []
        self.modifications: List[Modification] = []
        self.analysis_result: Optional[AnalysisResult] = None
        self.diff_engine = DiffEngine()
        self.version_graph = VersionGraph()
        self.anomaly_detector = AnomalyDetector()
        self.blame_analyzer = BlameAnalyzer()
        self.graph_visualizer = GraphVisualizer()
        self.diff_visualizer = DiffVisualizer()
        # Performance optimizations
        self.perf_analyzer = PerformanceAnalyzer(
            use_cache=use_cache,
            use_incremental=use_incremental,
            use_parallel=use_parallel,
            max_workers=max_workers
        )
        self._use_cache = use_cache
        self._use_incremental = use_incremental
        self._use_parallel = use_parallel

    def load_data(self, input_path: str) -> List[VersionRecord]:
        """
        加载数据文件

        Args:
            input_path: 输入文件或目录路径

        Returns:
            VersionRecord列表
        """
        path = Path(input_path)

        if path.is_dir():
            versions = LoaderFactory.load_directory(str(path))
        else:
            versions = LoaderFactory.load(str(path))

        self.versions = sorted(versions, key=lambda v: v.timestamp)
        return self.versions

    def analyze(self, input_path: str, fast: bool = False) -> AnalysisResult:
        """
        分析病历版本

        Args:
            input_path: 输入文件或目录路径
            fast: 是否使用快速模式（跳过详细blame计算、使用缓存和并行）

        Returns:
            AnalysisResult分析结果
        """
        # 加载数据
        self.versions = self.load_data(input_path)

        if not self.versions:
            print("警告: 未加载到任何版本数据")
            return AnalysisResult()

        # 构建版本图
        self.version_graph.build_graph(self.versions)

        # 获取增量分析的新版本（如启用）
        if self._use_incremental and not fast:
            new_versions = self.perf_analyzer.get_new_versions_if_incremental(self.versions)
            if new_versions and len(new_versions) < len(self.versions):
                print(f"增量模式: 检测到 {len(new_versions)} 个新版本（总共 {len(self.versions)} 个）")
        else:
            new_versions = self.versions

        # 计算Diff（使用缓存优化）
        self.modifications = []
        sorted_versions = sorted(self.versions, key=lambda v: v.timestamp)

        if self._use_parallel and not fast and len(sorted_versions) > 10:
            # 并行模式：按患者分组处理
            print(f"并行模式: 使用 {self.perf_analyzer.parallel.max_workers} 个worker处理 {len(set(v.patient_id for v in sorted_versions))} 个患者")
            patient_results = self.perf_analyzer.parallel.process_patients(
                sorted_versions,
                diff_engine_class=type(self.diff_engine),
                anomaly_detector_class=type(self.anomaly_detector)
            )
            # 合并结果
            all_mods = []
            for result in patient_results.values():
                all_mods.extend(result.get('modifications', []))
            self.modifications = all_mods
        else:
            # 串行模式：使用缓存
            for i in range(1, len(sorted_versions)):
                v1, v2 = sorted_versions[i - 1], sorted_versions[i]
                if self._use_cache and not fast:
                    mod = self.perf_analyzer.compute_diff_with_cache(v1, v2, self.diff_engine)
                else:
                    mod = self.diff_engine.compute_diff(v1, v2)
                self.modifications.append(mod)

        # 检测异常
        anomalies_dict = self.anomaly_detector.detect_all(self.versions)
        all_anomalies = []
        for anomaly_list in anomalies_dict.values():
            all_anomalies.extend(anomaly_list)

        # Blame分析（快速模式下跳过详细计算）
        author_stats = {}
        if not fast:
            self.blame_analyzer.analyze(self.versions, self.modifications)
            author_stats_list = self.blame_analyzer.get_author_stats(self.versions)
            author_stats = {s.author_id: s for s in author_stats_list}

        # 标记已分析的版本（用于增量分析）
        if self._use_incremental and not fast:
            mod_pairs = [(m.version_from, m.version_to) for m in self.modifications]
            self.perf_analyzer.mark_analyzed_if_incremental(self.versions, mod_pairs)

        # 构建结果
        self.analysis_result = AnalysisResult(
            versions=self.versions,
            modifications=self.modifications,
            anomalies=all_anomalies,
            author_stats=author_stats,
            version_graph=self.version_graph.graph,
        )

        return self.analysis_result

    def cmd_analyze(self, args) -> int:
        """
        执行analyze命令

        Args:
            args: 命令行参数

        Returns:
            0表示成功
        """
        try:
            result = self.analyze(args.input, fast=args.fast)

            # 打印摘要
            print("=" * 60)
            print("EMR Version Control Auditor - 分析报告")
            print("=" * 60)
            print(f"\n加载版本数: {len(result.versions)}")
            print(f"检测到修改数: {len(result.modifications)}")
            print(f"检测到异常数: {len(result.anomalies)}")
            print(f"涉及作者数: {len(result.author_stats)}")

            # 异常摘要
            anomaly_summary = self.anomaly_detector.get_anomaly_summary()
            if anomaly_summary['total'] > 0:
                print("\n异常统计:")
                for key, value in anomaly_summary.items():
                    if key != 'total' and value > 0:
                        print(f"  - {key}: {value}")

            # 严重异常
            critical = self.anomaly_detector.get_critical_anomalies()
            if critical:
                print(f"\n严重异常 ({len(critical)}):")
                for a in critical[:5]:
                    print(f"  ⚠️ [{a.anomaly_type.value}] {a.description}")
                if len(critical) > 5:
                    print(f"  ... 还有 {len(critical) - 5} 个严重异常")

            # 作者统计
            if result.author_stats:
                print("\n作者活动 (Top 5):")
                sorted_authors = sorted(
                    result.author_stats.values(),
                    key=lambda x: x.total_modifications,
                    reverse=True
                )[:5]
                for author in sorted_authors:
                    print(f"  - {author.author_name}: {author.total_modifications} 次修改, "
                          f"+{author.total_lines_added}/-{author.total_lines_removed} 行")

            # 性能统计（verbose模式）
            if args.verbose:
                perf_stats = self.perf_analyzer.get_optimization_stats()
                print("\n性能优化统计:")
                if perf_stats.get('cache_enabled'):
                    cache_stats = perf_stats.get('cache', {})
                    print(f"  Diff缓存: {cache_stats.get('hits', 0)} 命中, "
                          f"{cache_stats.get('misses', 0)} 未命中, "
                          f"命中率 {cache_stats.get('hit_rate', 0):.1f}%")
                if perf_stats.get('incremental_enabled'):
                    inc_stats = perf_stats.get('incremental', {})
                    print(f"  增量分析: {inc_stats.get('known_versions', 0)} 个已知版本, "
                          f"{inc_stats.get('known_modifications', 0)} 个已知修改")
                if perf_stats.get('parallel_enabled'):
                    par_stats = perf_stats.get('parallel', {})
                    print(f"  并行处理: {par_stats.get('max_workers', 0)} workers, "
                          f"使用{'线程' if par_stats.get('use_threads') else '进程'}")

            # 输出到文件
            if args.output:
                output_path = Path(args.output)
                if args.format == 'json':
                    import json
                    with open(output_path, 'w', encoding='utf-8') as f:
                        json.dump(result.to_dict(), f, ensure_ascii=False, indent=2)
                    print(f"\n报告已保存到: {output_path}")
                elif args.format == 'markdown':
                    self._save_markdown_report(output_path, result)
                    print(f"\n报告已保存到: {output_path}")
                elif args.format == 'html':
                    self._save_html_report(output_path, result)
                    print(f"\n报告已保存到: {output_path}")

            print("=" * 60)
            return 0

        except LoaderFactoryError as e:
            print(f"错误: 数据加载失败 - {e}")
            return 1
        except Exception as e:
            print(f"错误: 分析失败 - {e}")
            if args.verbose:
                import traceback
                traceback.print_exc()
            return 1

    def cmd_diff(self, args) -> int:
        """
        执行diff命令

        Args:
            args: 命令行参数

        Returns:
            0表示成功
        """
        try:
            versions = self.load_data(args.input)

            # 查找指定版本
            v1 = self._find_version(versions, args.from_version)
            v2 = self._find_version(versions, args.to_version)

            if not v1 or not v2:
                print("错误: 未找到指定的版本")
                return 1

            # 计算diff
            modification = self.diff_engine.compute_diff(v1, v2)

            print("=" * 60)
            print(f"Diff: {v1.version_id} -> {v2.version_id}")
            print(f"作者: {v2.author_name}")
            print(f"时间: {v2.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
            print("=" * 60)

            if args.format == 'colored':
                colored_diff = self.diff_visualizer.to_colored_diff(v1, v2)
                print(colored_diff)
            elif args.format == 'side_by_side':
                side_by_side = self.diff_visualizer.to_side_by_side(v1, v2)
                print(side_by_side)
            elif args.format == 'html':
                html_diff = self.diff_visualizer.to_html_diff(v1, v2)
                if args.output:
                    with open(args.output, 'w', encoding='utf-8') as f:
                        f.write(html_diff)
                    print(f"HTML diff已保存到: {args.output}")
                else:
                    print(html_diff)
            else:
                unified_diff = self.diff_engine.get_unified_diff(v1, v2)
                print(unified_diff or "版本无差异")

            # 统计信息
            stats = self.diff_visualizer.get_diff_statistics(v1, v2)
            print("\n统计:")
            print(f"  新增行: +{stats['lines_added']}")
            print(f"  删除行: -{stats['lines_removed']}")
            print(f"  相似度: {stats['similarity']:.2%}")

            return 0

        except Exception as e:
            print(f"错误: Diff计算失败 - {e}")
            return 1

    def cmd_blame(self, args) -> int:
        """
        执行blame命令

        Args:
            args: 命令行参数

        Returns:
            0表示成功
        """
        try:
            versions = self.load_data(args.input)

            # 构建图并计算修改
            self.version_graph.build_graph(versions)
            sorted_versions = sorted(versions, key=lambda v: v.timestamp)
            modifications = []
            for i in range(1, len(sorted_versions)):
                mod = self.diff_engine.compute_diff(sorted_versions[i - 1], sorted_versions[i])
                modifications.append(mod)

            # 分析blame
            self.blame_analyzer.analyze(versions, modifications)

            print("=" * 60)
            print("EMR Version Blame Report")
            print("=" * 60)

            if args.format == 'summary':
                report = self.blame_analyzer.get_blame_report()
                print(report)
            else:
                # 详细blame
                summary = self.blame_analyzer.get_blame_summary()
                print(f"\n总计:")
                print(f"  版本数: {summary['total_versions']}")
                print(f"  作者数: {summary['total_authors']}")
                print(f"  最活跃作者: {summary['most_active_author']} "
                      f"({summary['max_modifications']} 次修改)")

                # 作者统计
                author_stats = self.blame_analyzer.get_author_stats(versions)
                print(f"\n作者详情:")
                for stats in sorted(author_stats, key=lambda x: x.total_modifications, reverse=True):
                    print(f"  - {stats.author_name}:")
                    print(f"      修改次数: {stats.total_modifications}")
                    print(f"      新增行: +{stats.total_lines_added}")
                    print(f"      删除行: -{stats.total_lines_removed}")
                    print(f"      净增行: {stats.net_lines}")

            # 输出到文件
            if args.output:
                with open(args.output, 'w', encoding='utf-8') as f:
                    f.write(self.blame_analyzer.get_blame_report())
                print(f"\n报告已保存到: {args.output}")

            return 0

        except Exception as e:
            print(f"错误: Blame分析失败 - {e}")
            return 1

    def cmd_graph(self, args) -> int:
        """
        执行graph命令

        Args:
            args: 命令行参数

        Returns:
            0表示成功
        """
        try:
            versions = self.load_data(args.input)

            # 构建图
            self.version_graph.build_graph(versions)

            # 设置异常
            anomalies_dict = self.anomaly_detector.detect_all(versions)
            all_anomalies = []
            for anomaly_list in anomalies_dict.values():
                all_anomalies.extend(anomaly_list)
            self.graph_visualizer.set_graph(self.version_graph)
            self.graph_visualizer.set_anomalies(all_anomalies)

            print("=" * 60)
            print("EMR Version Graph")
            print("=" * 60)

            if args.format == 'ascii':
                ascii_graph = self.graph_visualizer.to_ascii()
                print(ascii_graph)
            elif args.format == 'mermaid':
                mermaid_graph = self.graph_visualizer.to_mermaid()
                print(mermaid_graph)
            elif args.format == 'html':
                if not args.output:
                    args.output = 'version_graph.html'
                self.graph_visualizer.to_html(args.output)
                print(f"HTML版本图已保存到: {args.output}")
            else:
                # 默认显示ASCII
                ascii_graph = self.graph_visualizer.to_ascii()
                print(ascii_graph)

            # 图信息
            info = self.version_graph.get_graph_info()
            print(f"\n图统计:")
            print(f"  节点数: {info['node_count']}")
            print(f"  边数: {info['edge_count']}")
            print(f"  分支数: {info['branch_count']}")
            print(f"  合并数: {info['merge_count']}")

            return 0

        except Exception as e:
            print(f"错误: 版本图生成失败 - {e}")
            return 1

    def cmd_interactive(self, args) -> int:
        """
        执行interactive模式

        Args:
            args: 命令行参数

        Returns:
            0表示成功
        """
        try:
            versions = self.load_data(args.input)

            if not versions:
                print("错误: 未加载到版本数据")
                return 1

            # 构建图
            self.version_graph.build_graph(versions)

            # 异常检测
            anomalies_dict = self.anomaly_detector.detect_all(versions)
            all_anomalies = []
            for anomaly_list in anomalies_dict.values():
                all_anomalies.extend(anomaly_list)

            print("=" * 60)
            print("EMR Version Auditor - 交互式浏览模式")
            print("=" * 60)
            print(f"已加载 {len(versions)} 个版本")
            print("输入命令: list, show <version_id>, diff <v1> <v2>, blame, graph, anomalies, quit")
            print("=" * 60)

            while True:
                try:
                    cmd = input("\n> ").strip()

                    if not cmd:
                        continue

                    parts = cmd.split()
                    command = parts[0].lower()

                    if command == 'quit' or command == 'exit' or command == 'q':
                        print("退出交互模式")
                        break

                    elif command == 'list' or command == 'l':
                        self._interactive_list(versions)

                    elif command == 'show' or command == 's':
                        if len(parts) < 2:
                            print("用法: show <version_id>")
                        else:
                            self._interactive_show(versions, parts[1])

                    elif command == 'diff' or command == 'd':
                        if len(parts) < 3:
                            print("用法: diff <version_id1> <version_id2>")
                        else:
                            self._interactive_diff(versions, parts[1], parts[2])

                    elif command == 'blame' or command == 'b':
                        self._interactive_blame(versions)

                    elif command == 'graph' or command == 'g':
                        self._interactive_graph(versions, all_anomalies)

                    elif command == 'anomalies' or command == 'a':
                        self._interactive_anomalies(all_anomalies)

                    elif command == 'help' or command == 'h':
                        print("可用命令:")
                        print("  list, l           - 列出所有版本")
                        print("  show, s <vid>     - 显示版本详情")
                        print("  diff, d <v1> <v2> - 显示两个版本的差异")
                        print("  blame, b          - 显示blame统计")
                        print("  graph, g          - 显示版本图")
                        print("  anomalies, a      - 显示异常列表")
                        print("  help, h           - 显示帮助")
                        print("  quit, q           - 退出")

                    else:
                        print(f"未知命令: {command}，输入 'help' 查看可用命令")

                except KeyboardInterrupt:
                    print("\n退出交互模式")
                    break
                except EOFError:
                    break

            return 0

        except Exception as e:
            print(f"错误: 交互模式启动失败 - {e}")
            return 1

    def _interactive_list(self, versions: List[VersionRecord]):
        """列出所有版本"""
        sorted_versions = sorted(versions, key=lambda v: v.timestamp)
        print(f"\n版本列表 (共 {len(sorted_versions)} 个):")
        print("-" * 80)
        for v in sorted_versions:
            time_str = v.timestamp.strftime("%Y-%m-%d %H:%M:%S")
            print(f"  {v.version_id:20s} | {time_str} | {v.author_name:10s} | {v.patient_id}")

    def _interactive_show(self, versions: List[VersionRecord], version_id: str):
        """显示版本详情"""
        v = self._find_version(versions, version_id)
        if not v:
            print(f"未找到版本: {version_id}")
            return

        print(f"\n版本详情: {v.version_id}")
        print("-" * 40)
        print(f"  患者ID: {v.patient_id}")
        print(f"  病历ID: {v.record_id}")
        print(f"  时间: {v.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"  作者: {v.author_name} ({v.author_id})")
        if v.parent_version_id:
            print(f"  父版本: {v.parent_version_id}")

        content_lines = (v.content_snapshot or '').split('\n')
        print(f"\n内容预览 (共 {len(content_lines)} 行):")
        for i, line in enumerate(content_lines[:10], 1):
            print(f"  {i:3d}: {line[:80]}")
        if len(content_lines) > 10:
            print(f"  ... 还有 {len(content_lines) - 10} 行")

    def _interactive_diff(self, versions: List[VersionRecord], v1_id: str, v2_id: str):
        """显示两个版本的差异"""
        v1 = self._find_version(versions, v1_id)
        v2 = self._find_version(versions, v2_id)

        if not v1 or not v2:
            print(f"未找到指定版本")
            return

        diff = self.diff_visualizer.to_colored_diff(v1, v2)
        print(diff)

    def _interactive_blame(self, versions: List[VersionRecord]):
        """显示blame统计"""
        sorted_versions = sorted(versions, key=lambda v: v.timestamp)
        modifications = []
        for i in range(1, len(sorted_versions)):
            mod = self.diff_engine.compute_diff(sorted_versions[i - 1], sorted_versions[i])
            modifications.append(mod)

        self.blame_analyzer.analyze(versions, modifications)
        print(self.blame_analyzer.get_blame_report())

    def _interactive_graph(self, versions: List[VersionRecord], anomalies: List):
        """显示版本图"""
        self.graph_visualizer.set_graph(self.version_graph)
        self.graph_visualizer.set_anomalies(anomalies)
        print(self.graph_visualizer.to_ascii())

    def _interactive_anomalies(self, anomalies: List):
        """显示异常列表"""
        if not anomalies:
            print("\n未检测到异常")
            return

        print(f"\n异常列表 (共 {len(anomalies)} 个):")
        print("-" * 80)

        # 按严重程度分组
        critical = [a for a in anomalies if a.severity.value == 'critical']
        warnings = [a for a in anomalies if a.severity.value == 'warning']

        if critical:
            print(f"\n严重异常 ({len(critical)}):")
            for a in critical:
                print(f"  ⚠️ [{a.anomaly_type.value}] {a.description}")

        if warnings:
            print(f"\n警告 ({len(warnings)}):")
            for a in warnings:
                print(f"  ⚡ [{a.anomaly_type.value}] {a.description}")

    def _find_version(self, versions: List[VersionRecord], version_id: str) -> Optional[VersionRecord]:
        """查找指定版本"""
        for v in versions:
            if v.version_id == version_id:
                return v
        return None

    def _save_markdown_report(self, output_path: Path, result: AnalysisResult):
        """保存Markdown报告"""
        lines = [
            "# EMR Version Control Auditor - 分析报告",
            "",
            "## 摘要",
            f"- 加载版本数: {len(result.versions)}",
            f"- 检测到修改数: {len(result.modifications)}",
            f"- 检测到异常数: {len(result.anomalies)}",
            f"- 涉及作者数: {len(result.author_stats)}",
            "",
            "## 异常统计",
        ]

        anomaly_summary = self.anomaly_detector.get_anomaly_summary()
        for key, value in anomaly_summary.items():
            if key != 'total' and value > 0:
                lines.append(f"- **{key}**: {value}")

        # 严重异常
        critical = self.anomaly_detector.get_critical_anomalies()
        if critical:
            lines.append("")
            lines.append("## 严重异常")
            for a in critical:
                lines.append(f"- {a.description}")

        # 版本图 (Mermaid)
        if self.version_graph.graph:
            lines.append("")
            lines.append("## 版本图")
            lines.append(self.graph_visualizer.to_mermaid())

        # 作者统计
        if result.author_stats:
            lines.append("")
            lines.append("## 作者统计")
            for stats in sorted(result.author_stats.values(),
                               key=lambda x: x.total_modifications, reverse=True):
                lines.append(f"- **{stats.author_name}**: {stats.total_modifications} 次修改, "
                           f"+{stats.total_lines_added}/-{stats.total_lines_removed} 行")

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))

    def _save_html_report(self, output_path: Path, result: AnalysisResult):
        """保存HTML报告"""
        import json

        # 生成图表数据
        nodes_data = []
        edges_data = []
        node_index = {}

        if self.version_graph.graph:
            graph = self.version_graph.graph.copy()
            if "__virtual_root__" in graph:
                graph.remove_node("__virtual_root__")

            for i, node_id in enumerate(graph.nodes()):
                node_index[node_id] = i
                version = self.version_graph._version_map.get(node_id)
                if version:
                    nodes_data.append({
                        'id': node_id,
                        'label': version.version_id,
                        'timestamp': version.timestamp.isoformat(),
                        'author': version.author_name,
                        'patient': version.patient_id,
                        'record': version.record_id,
                    })

            for from_id, to_id in graph.edges():
                edges_data.append({
                    'source': node_index.get(from_id, 0),
                    'target': node_index.get(to_id, 0),
                })

        html_content = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>EMR Version Auditor - 分析报告</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
               max-width: 1200px; margin: 0 auto; padding: 20px; background: #f5f5f5; }}
        .card {{ background: white; border-radius: 8px; padding: 20px; margin: 20px 0;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        h1 {{ color: #333; }} h2 {{ color: #555; border-bottom: 2px solid #4a90d9; padding-bottom: 8px; }}
        .stat {{ display: flex; gap: 20px; }}
        .stat-item {{ background: #f0f7ff; padding: 15px 25px; border-radius: 8px; text-align: center; }}
        .stat-value {{ font-size: 2em; font-weight: bold; color: #4a90d9; }}
        .stat-label {{ color: #666; font-size: 0.9em; }}
        .anomaly-critical {{ background: #ffe6e6; border-left: 4px solid #dc3545; padding: 10px; margin: 10px 0; }}
        .anomaly-warning {{ background: #fff3cd; border-left: 4px solid #ffc107; padding: 10px; margin: 10px 0; }}
        table {{ width: 100%; border-collapse: collapse; }}
        th, td {{ padding: 10px; text-align: left; border-bottom: 1px solid #ddd; }}
        th {{ background: #f8f9fa; }}
        #graph {{ height: 400px; border: 1px solid #ddd; border-radius: 8px; background: white; }}
    </style>
</head>
<body>
    <h1>EMR Version Control Auditor - 分析报告</h1>

    <div class="card">
        <h2>摘要统计</h2>
        <div class="stat">
            <div class="stat-item">
                <div class="stat-value">{len(result.versions)}</div>
                <div class="stat-label">版本数</div>
            </div>
            <div class="stat-item">
                <div class="stat-value">{len(result.modifications)}</div>
                <div class="stat-label">修改数</div>
            </div>
            <div class="stat-item">
                <div class="stat-value">{len(result.anomalies)}</div>
                <div class="stat-label">异常数</div>
            </div>
            <div class="stat-item">
                <div class="stat-value">{len(result.author_stats)}</div>
                <div class="stat-label">作者数</div>
            </div>
        </div>
    </div>
"""
        # 异常列表
        critical = self.anomaly_detector.get_critical_anomalies()
        warnings = self.anomaly_detector.get_warning_anomalies()

        if critical or warnings:
            html_content += '<div class="card"><h2>异常检测</h2>'
            for a in critical:
                html_content += f'<div class="anomaly-critical">⚠️ [{a.anomaly_type.value}] {a.description}</div>'
            for a in warnings:
                html_content += f'<div class="anomaly-warning">⚡ [{a.anomaly_type.value}] {a.description}</div>'
            html_content += '</div>'

        # 作者统计
        if result.author_stats:
            html_content += '<div class="card"><h2>作者统计</h2><table>'
            html_content += '<tr><th>作者</th><th>修改次数</th><th>新增行</th><th>删除行</th></tr>'
            for stats in sorted(result.author_stats.values(),
                               key=lambda x: x.total_modifications, reverse=True):
                html_content += f'<tr><td>{stats.author_name}</td><td>{stats.total_modifications}</td>'
                html_content += f'<td>+{stats.total_lines_added}</td><td>-{stats.total_lines_removed}</td></tr>'
            html_content += '</table></div>'

        # 版本图
        if nodes_data:
            nodes_json = json.dumps(nodes_data, ensure_ascii=False)
            edges_json = json.dumps(edges_data, ensure_ascii=False)
            html_content += f"""
    <div class="card">
        <h2>版本图</h2>
        <div id="graph"></div>
    </div>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/d3/7.8.5/d3.min.js"></script>
    <script>
        const nodes = {nodes_json};
        const edges = {edges_json};
        const width = document.getElementById('graph').clientWidth;
        const height = 400;
        const svg = d3.select("#graph").append("svg").attr("width", width).attr("height", height);
        const simulation = d3.forceSimulation(nodes)
            .force("link", d3.forceLink(edges).id(d => d.index).distance(100))
            .force("charge", d3.forceManyBody().strength(-300))
            .force("center", d3.forceCenter(width / 2, height / 2));
        svg.append("g").selectAll("line").data(edges).join("line").attr("stroke", "#999").attr("stroke-width", 2);
        const node = svg.append("g").selectAll("g").data(nodes).join("g");
        node.append("circle").attr("r", 15).attr("fill", "#4a90d9");
        node.append("text").attr("dy", 4).attr("text-anchor", "middle").text(d => d.label).attr("font-size", "10px");
        simulation.on("tick", () => {{
            svg.selectAll("line").attr("x1", d => d.source.x).attr("y1", d => d.source.y)
               .attr("x2", d => d.target.x).attr("y2", d => d.target.y);
            node.attr("transform", d => `translate(${{d.x}},${{d.y}})`);
        }});
    </script>
"""

        html_content += """
</body>
</html>"""

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)


def main():
    """CLI主入口"""
    parser = argparse.ArgumentParser(
        description='EMR Version Control Auditor - 病历版本控制审计器',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s analyze --input data/sample.csv
  %(prog)s analyze --input data/sample.csv --fast
  %(prog)s diff --input data/sample.csv --from v1 --to v2
  %(prog)s blame --input data/sample.csv
  %(prog)s graph --input data/sample.csv --format ascii
  %(prog)s interactive --input data/sample.csv
        """
    )

    parser.add_argument('--version', action='version', version='%(prog)s 0.1.0')
    parser.add_argument('--verbose', '-v', action='store_true', help='显示详细错误信息')
    parser.add_argument('--no-cache', action='store_true', help='禁用Diff缓存')
    parser.add_argument('--no-incremental', action='store_true', help='禁用增量分析')
    parser.add_argument('--no-parallel', action='store_true', help='禁用并行处理')
    parser.add_argument('--workers', type=int, default=None, help='并行worker数量（默认: CPU核心数)')

    subparsers = parser.add_subparsers(dest='command', help='可用命令')

    # analyze命令
    analyze_parser = subparsers.add_parser('analyze', help='分析病历版本历史')
    analyze_parser.add_argument('--input', '-i', required=True, help='输入文件或目录路径')
    analyze_parser.add_argument('--output', '-o', help='输出报告文件路径')
    analyze_parser.add_argument('--format', '-f', choices=['json', 'markdown', 'html'], default='markdown',
                                help='输出格式 (默认: markdown)')
    analyze_parser.add_argument('--fast', action='store_true',
                                help='快速模式：使用缓存和并行处理，跳过详细blame计算')
    analyze_parser.set_defaults(func=lambda args: cli.cmd_analyze(args))

    # diff命令
    diff_parser = subparsers.add_parser('diff', help='显示两个版本间的差异')
    diff_parser.add_argument('--input', '-i', required=True, help='输入文件或目录路径')
    diff_parser.add_argument('--from', dest='from_version', required=True, help='源版本ID')
    diff_parser.add_argument('--to', dest='to_version', required=True, help='目标版本ID')
    diff_parser.add_argument('--format', '-f', choices=['colored', 'side_by_side', 'html', 'unified'],
                            default='colored', help='输出格式 (默认: colored)')
    diff_parser.add_argument('--output', '-o', help='输出文件路径')
    diff_parser.set_defaults(func=lambda args: cli.cmd_diff(args))

    # blame命令
    blame_parser = subparsers.add_parser('blame', help='显示blame归因报告')
    blame_parser.add_argument('--input', '-i', required=True, help='输入文件或目录路径')
    blame_parser.add_argument('--format', '-f', choices=['summary', 'detailed'], default='summary',
                             help='输出格式 (默认: summary)')
    blame_parser.add_argument('--output', '-o', help='输出文件路径')
    blame_parser.set_defaults(func=lambda args: cli.cmd_blame(args))

    # graph命令
    graph_parser = subparsers.add_parser('graph', help='显示版本图')
    graph_parser.add_argument('--input', '-i', required=True, help='输入文件或目录路径')
    graph_parser.add_argument('--format', '-f', choices=['ascii', 'mermaid', 'html'], default='ascii',
                             help='输出格式 (默认: ascii)')
    graph_parser.add_argument('--output', '-o', help='输出文件路径')
    graph_parser.set_defaults(func=lambda args: cli.cmd_graph(args))

    # interactive命令
    interactive_parser = subparsers.add_parser('interactive', help='交互式浏览版本历史')
    interactive_parser.add_argument('--input', '-i', required=True, help='输入文件或目录路径')
    interactive_parser.set_defaults(func=lambda args: cli.cmd_interactive(args))

    args = parser.parse_args()

    # 如果没有指定命令，显示帮助
    if not args.command:
        parser.print_help()
        return 0

    global cli
    use_cache = not args.no_cache
    use_incremental = not args.no_incremental
    use_parallel = not args.no_parallel
    max_workers = args.workers

    cli = EMRVersionAuditorCLI(
        use_cache=use_cache,
        use_incremental=use_incremental,
        use_parallel=use_parallel,
        max_workers=max_workers
    )

    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
