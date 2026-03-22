"""
EMR Version Control Auditor - Performance Optimizer
病历版本控制审计器 - 性能优化模块

提供：
- Diff缓存机制：避免重复计算相同版本的Diff
- 增量分析模式：只分析新增版本，不重新计算全部
- 并行处理：使用 multiprocessing 并行处理多患者数据
"""

import hashlib
import pickle
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Callable
from datetime import datetime
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
import multiprocessing as mp

from .models import VersionRecord, Modification


class DiffCache:
    """
    Diff缓存管理器

    使用文件缓存避免重复计算相同版本对的Diff
    """

    def __init__(self, cache_dir: str = ".cache/diffs"):
        """
        初始化Diff缓存

        Args:
            cache_dir: 缓存目录路径
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._memory_cache: Dict[str, Modification] = {}
        self._hits = 0
        self._misses = 0

    def _get_cache_key(self, v1_id: str, v2_id: str) -> str:
        """生成缓存键"""
        return hashlib.md5(f"{v1_id}:{v2_id}".encode()).hexdigest()

    def _get_cache_path(self, cache_key: str) -> Path:
        """获取缓存文件路径"""
        return self.cache_dir / f"{cache_key}.pkl"

    def get(self, v1: VersionRecord, v2: VersionRecord) -> Optional[Modification]:
        """
        获取缓存的Diff结果

        Args:
            v1: 源版本
            v2: 目标版本

        Returns:
            缓存的Modification对象，如果不存在则返回None
        """
        cache_key = self._get_cache_key(v1.version_id, v2.version_id)

        # 先检查内存缓存
        if cache_key in self._memory_cache:
            self._hits += 1
            return self._memory_cache[cache_key]

        # 检查文件缓存
        cache_path = self._get_cache_path(cache_key)
        if cache_path.exists():
            try:
                with open(cache_path, 'rb') as f:
                    mod = pickle.load(f)
                self._memory_cache[cache_key] = mod
                self._hits += 1
                return mod
            except Exception:
                # 缓存损坏，删除它
                cache_path.unlink(missing_ok=True)

        self._misses += 1
        return None

    def put(self, v1: VersionRecord, v2: VersionRecord, modification: Modification):
        """
        缓存Diff结果

        Args:
            v1: 源版本
            v2: 目标版本
            modification: Modification对象
        """
        cache_key = self._get_cache_key(v1.version_id, v2.version_id)

        # 保存到内存缓存
        self._memory_cache[cache_key] = modification

        # 保存到文件缓存
        cache_path = self._get_cache_path(cache_key)
        try:
            with open(cache_path, 'wb') as f:
                pickle.dump(modification, f)
        except Exception:
            # 缓存写入失败，忽略
            pass

    def clear(self):
        """清空所有缓存"""
        self._memory_cache.clear()
        for cache_file in self.cache_dir.glob("*.pkl"):
            cache_file.unlink(missing_ok=True)
        self._hits = 0
        self._misses = 0

    def get_stats(self) -> Dict[str, int]:
        """获取缓存统计信息"""
        total = self._hits + self._misses
        hit_rate = (self._hits / total * 100) if total > 0 else 0
        return {
            'hits': self._hits,
            'misses': self._misses,
            'hit_rate': hit_rate,
            'cache_size': len(self._memory_cache),
        }


class IncrementalAnalyzer:
    """
    增量分析管理器

    跟踪已分析的版本，只处理新增版本
    """

    def __init__(self, state_file: str = ".cache/analysis_state.pkl"):
        """
        初始化增量分析器

        Args:
            state_file: 状态文件路径
        """
        self.state_file = Path(state_file)
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self._known_versions: Dict[str, datetime] = {}
        self._known_modifications: Dict[str, str] = {}  # (v1_id, v2_id) -> modification_key
        self._last_analysis_time: Optional[datetime] = None
        self._load_state()

    def _load_state(self):
        """加载状态"""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'rb') as f:
                    state = pickle.load(f)
                    self._known_versions = state.get('versions', {})
                    self._known_modifications = state.get('modifications', {})
                    self._last_analysis_time = state.get('last_analysis_time')
            except Exception:
                # 状态文件损坏，忽略
                pass

    def _save_state(self):
        """保存状态"""
        state = {
            'versions': self._known_versions,
            'modifications': self._known_modifications,
            'last_analysis_time': self._last_analysis_time,
        }
        try:
            with open(self.state_file, 'wb') as f:
                pickle.dump(state, f)
        except Exception:
            pass

    def get_new_versions(self, versions: List[VersionRecord]) -> List[VersionRecord]:
        """
        获取新增的版本

        Args:
            versions: 所有版本

        Returns:
            新增版本列表
        """
        new_versions = []
        for v in versions:
            if v.version_id not in self._known_versions:
                new_versions.append(v)
            elif self._known_versions[v.version_id] != v.timestamp:
                # 版本时间戳发生变化，视为新版本
                new_versions.append(v)
        return sorted(new_versions, key=lambda x: x.timestamp)

    def get_new_modifications(
        self,
        versions: List[VersionRecord]
    ) -> List[Tuple[VersionRecord, VersionRecord]]:
        """
        获取新增的版本对（需要计算Diff的）

        Args:
            versions: 所有版本

        Returns:
            新增版本对列表
        """
        sorted_versions = sorted(versions, key=lambda v: v.timestamp)
        new_pairs = []

        for i in range(1, len(sorted_versions)):
            v1 = sorted_versions[i - 1]
            v2 = sorted_versions[i]
            pair_key = f"{v1.version_id}:{v2.version_id}"

            if pair_key not in self._known_modifications:
                new_pairs.append((v1, v2))

        return new_pairs

    def mark_analyzed(
        self,
        versions: List[VersionRecord],
        modifications: List[Tuple[str, str]]
    ):
        """
        标记版本和修改为已分析

        Args:
            versions: 分析的版本
            modifications: 分析的版本对
        """
        for v in versions:
            self._known_versions[v.version_id] = v.timestamp

        for v1_id, v2_id in modifications:
            self._known_modifications[f"{v1_id}:{v2_id}"] = f"{v1_id}:{v2_id}"

        self._last_analysis_time = datetime.now()
        self._save_state()

    def reset(self):
        """重置状态"""
        self._known_versions.clear()
        self._known_modifications.clear()
        self._last_analysis_time = None
        if self.state_file.exists():
            self.state_file.unlink(missing_ok=True)


def _process_patientVersions(args: Tuple) -> Dict[str, Any]:
    """
    处理单个患者版本的worker函数（用于multiprocessing）

    Args:
        args: (patient_id, versions, diff_engine_class, anomaly_detector_class)

    Returns:
        处理结果字典
    """
    patient_id, versions, diff_engine_class, anomaly_detector_class = args

    # 创建引擎实例（避免pickle问题）
    diff_engine = diff_engine_class()
    anomaly_detector = anomaly_detector_class()

    # 按时间排序
    sorted_versions = sorted(versions, key=lambda v: v.timestamp)

    # 计算该患者的所有Diff
    modifications = []
    for i in range(1, len(sorted_versions)):
        mod = diff_engine.compute_diff(sorted_versions[i - 1], sorted_versions[i])
        modifications.append(mod)

    # 检测该患者的异常
    anomalies_dict = anomaly_detector.detect_all(sorted_versions)
    all_anomalies = []
    for anomaly_list in anomalies_dict.values():
        all_anomalies.extend(anomaly_list)

    return {
        'patient_id': patient_id,
        'versions': sorted_versions,
        'modifications': modifications,
        'anomalies': all_anomalies,
    }


class ParallelProcessor:
    """
    并行处理器

    使用multiprocessing并行处理多患者数据
    """

    def __init__(
        self,
        max_workers: Optional[int] = None,
        use_threads: bool = False
    ):
        """
        初始化并行处理器

        Args:
            max_workers: 最大worker数，默认为CPU核心数
            use_threads: 使用线程而非进程（避免pickle问题，但受GIL限制）
        """
        self.max_workers = max_workers or mp.cpu_count()
        self.use_threads = use_threads
        self._executor_class = ThreadPoolExecutor if use_threads else ProcessPoolExecutor

    def process_patients(
        self,
        versions: List[VersionRecord],
        diff_engine_class: type = None,
        anomaly_detector_class: type = None,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> Dict[str, Dict[str, Any]]:
        """
        并行处理所有患者数据

        Args:
            versions: 所有版本
            diff_engine_class: Diff引擎类
            anomaly_detector_class: 异常检测器类
            progress_callback: 进度回调函数 (current, total)

        Returns:
            按patient_id索引的处理结果
        """
        if diff_engine_class is None:
            from .diff_engine import DiffEngine
            diff_engine_class = DiffEngine
        if anomaly_detector_class is None:
            from .anomaly_detector import AnomalyDetector
            anomaly_detector_class = AnomalyDetector

        # 按患者分组
        patient_versions: Dict[str, List[VersionRecord]] = {}
        for v in versions:
            if v.patient_id not in patient_versions:
                patient_versions[v.patient_id] = []
            patient_versions[v.patient_id].append(v)

        results: Dict[str, Dict[str, Any]] = {}
        total_patients = len(patient_versions)
        completed = 0

        # 使用进程池并行处理
        with self._executor_class(max_workers=self.max_workers) as executor:
            futures = {}
            for patient_id, p_versions in patient_versions.items():
                args = (patient_id, p_versions, diff_engine_class, anomaly_detector_class)
                future = executor.submit(_process_patientVersions, args)
                futures[future] = patient_id

            for future in as_completed(futures):
                patient_id = futures[future]
                try:
                    result = future.result()
                    results[patient_id] = result
                except Exception as e:
                    results[patient_id] = {
                        'patient_id': patient_id,
                        'error': str(e),
                        'versions': [],
                        'modifications': [],
                        'anomalies': [],
                    }

                completed += 1
                if progress_callback:
                    progress_callback(completed, total_patients)

        return results


class PerformanceAnalyzer:
    """
    性能分析器

    整合缓存、增量分析和并行处理，提供统一的性能优化接口
    """

    def __init__(
        self,
        cache_dir: str = ".cache/diffs",
        state_file: str = ".cache/analysis_state.pkl",
        max_workers: Optional[int] = None,
        use_incremental: bool = True,
        use_cache: bool = True,
        use_parallel: bool = True
    ):
        """
        初始化性能分析器

        Args:
            cache_dir: Diff缓存目录
            state_file: 增量分析状态文件
            max_workers: 最大worker数
            use_incremental: 是否启用增量分析
            use_cache: 是否启用Diff缓存
            use_parallel: 是否启用并行处理
        """
        self.cache = DiffCache(cache_dir) if use_cache else None
        self.incremental = IncrementalAnalyzer(state_file) if use_incremental else None
        self.parallel = ParallelProcessor(max_workers=max_workers) if use_parallel else None

        self._use_incremental = use_incremental
        self._use_cache = use_cache
        self._use_parallel = use_parallel

    def compute_diff_with_cache(
        self,
        v1: VersionRecord,
        v2: VersionRecord,
        diff_engine
    ) -> Modification:
        """
        使用缓存计算Diff

        Args:
            v1: 源版本
            v2: 目标版本
            diff_engine: Diff引擎实例

        Returns:
            Modification对象
        """
        # 尝试从缓存获取
        if self.cache:
            cached = self.cache.get(v1, v2)
            if cached:
                return cached

        # 计算Diff
        mod = diff_engine.compute_diff(v1, v2)

        # 缓存结果
        if self.cache:
            self.cache.put(v1, v2, mod)

        return mod

    def get_optimization_stats(self) -> Dict[str, Any]:
        """
        获取优化统计信息

        Returns:
            统计信息字典
        """
        stats = {
            'cache_enabled': self._use_cache,
            'incremental_enabled': self._use_incremental,
            'parallel_enabled': self._use_parallel,
        }

        if self.cache:
            stats['cache'] = self.cache.get_stats()

        if self.incremental:
            stats['incremental'] = {
                'known_versions': len(self.incremental._known_versions),
                'known_modifications': len(self.incremental._known_modifications),
                'last_analysis_time': (
                    self.incremental._last_analysis_time.isoformat()
                    if self.incremental._last_analysis_time else None
                ),
            }

        if self.parallel:
            stats['parallel'] = {
                'max_workers': self.parallel.max_workers,
                'use_threads': self.parallel.use_threads,
            }

        return stats

    def clear_caches(self):
        """清空所有缓存"""
        if self.cache:
            self.cache.clear()
        if self.incremental:
            self.incremental.reset()

    def get_new_versions_if_incremental(
        self,
        versions: List[VersionRecord]
    ) -> List[VersionRecord]:
        """
        获取增量分析模式下的新版本

        Args:
            versions: 所有版本

        Returns:
            新版本列表
        """
        if self.incremental:
            return self.incremental.get_new_versions(versions)
        return versions

    def mark_analyzed_if_incremental(
        self,
        versions: List[VersionRecord],
        modifications: List[Tuple[str, str]]
    ):
        """
        标记已分析的版本

        Args:
            versions: 分析的版本
            modifications: 版本对列表
        """
        if self.incremental:
            self.incremental.mark_analyzed(versions, modifications)
