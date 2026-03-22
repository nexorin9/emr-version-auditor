"""
EMR Version Control Auditor - Performance Tests
病历版本控制审计器 - 性能优化测试
"""

import pytest
import tempfile
import shutil
from pathlib import Path
from datetime import datetime

from src.performance import (
    DiffCache,
    IncrementalAnalyzer,
    ParallelProcessor,
    PerformanceAnalyzer,
)
from src.models import VersionRecord, Modification
from src.diff_engine import DiffEngine
from src.anomaly_detector import AnomalyDetector


class TestDiffCache:
    """Diff缓存测试"""

    def test_cache_init(self, tmp_path):
        """测试缓存初始化"""
        cache = DiffCache(cache_dir=str(tmp_path / "cache"))
        assert cache.cache_dir.exists()
        assert cache._hits == 0
        assert cache._misses == 0

    def test_cache_put_and_get(self, tmp_path):
        """测试缓存存取"""
        cache = DiffCache(cache_dir=str(tmp_path / "cache"))

        v1 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v1",
            timestamp=datetime.now(),
            author_id="A001",
            author_name="Doctor A",
            content_snapshot="Line 1\nLine 2\nLine 3",
        )
        v2 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v2",
            timestamp=datetime.now(),
            author_id="A001",
            author_name="Doctor A",
            content_snapshot="Line 1\nLine 2 modified\nLine 3",
        )

        # 第一次计算
        engine = DiffEngine()
        mod = engine.compute_diff(v1, v2)

        # 缓存
        cache.put(v1, v2, mod)

        # 从缓存获取
        cached_mod = cache.get(v1, v2)
        assert cached_mod is not None
        assert cached_mod.version_from == mod.version_from
        assert cached_mod.version_to == mod.version_to
        assert cached_mod.lines_added == mod.lines_added
        assert cached_mod.lines_removed == mod.lines_removed

        # 验证缓存命中
        stats = cache.get_stats()
        assert stats['hits'] == 1
        assert stats['misses'] == 0

    def test_cache_miss(self, tmp_path):
        """测试缓存未命中"""
        cache = DiffCache(cache_dir=str(tmp_path / "cache"))

        v1 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v1",
            timestamp=datetime.now(),
            author_id="A001",
            author_name="Doctor A",
            content_snapshot="Line 1",
        )
        v2 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v2",
            timestamp=datetime.now(),
            author_id="A001",
            author_name="Doctor A",
            content_snapshot="Line 2",
        )

        result = cache.get(v1, v2)
        assert result is None

        stats = cache.get_stats()
        assert stats['misses'] == 1

    def test_cache_clear(self, tmp_path):
        """测试清空缓存"""
        cache = DiffCache(cache_dir=str(tmp_path / "cache"))

        v1 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v1",
            timestamp=datetime.now(),
            author_id="A001",
            author_name="Doctor A",
            content_snapshot="Line 1\nLine 2",
        )
        v2 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v2",
            timestamp=datetime.now(),
            author_id="A001",
            author_name="Doctor A",
            content_snapshot="Line 1\nLine 2 modified",
        )

        engine = DiffEngine()
        mod = engine.compute_diff(v1, v2)
        cache.put(v1, v2, mod)
        cache.get(v1, v2)  # 触发缓存命中

        cache.clear()

        stats = cache.get_stats()
        assert stats['hits'] == 0
        assert stats['misses'] == 0
        assert stats['cache_size'] == 0


class TestIncrementalAnalyzer:
    """增量分析测试"""

    def test_incremental_init(self, tmp_path):
        """测试增量分析器初始化"""
        analyzer = IncrementalAnalyzer(state_file=str(tmp_path / "state.pkl"))
        assert len(analyzer._known_versions) == 0
        assert len(analyzer._known_modifications) == 0

    def test_get_new_versions_empty(self, tmp_path):
        """测试全新版本的增量分析"""
        analyzer = IncrementalAnalyzer(state_file=str(tmp_path / "state.pkl"))

        versions = [
            VersionRecord(
                patient_id="P001",
                record_id="R001",
                version_id="v1",
                timestamp=datetime(2024, 1, 1, 10, 0, 0),
                author_id="A001",
                author_name="Doctor A",
                content_snapshot="Version 1",
            ),
        ]

        new_versions = analyzer.get_new_versions(versions)
        assert len(new_versions) == 1

    def test_get_new_versions_with_existing(self, tmp_path):
        """测试已有版本后的增量分析"""
        state_file = tmp_path / "state.pkl"

        # 第一次分析
        analyzer1 = IncrementalAnalyzer(state_file=str(state_file))
        versions1 = [
            VersionRecord(
                patient_id="P001",
                record_id="R001",
                version_id="v1",
                timestamp=datetime(2024, 1, 1, 10, 0, 0),
                author_id="A001",
                author_name="Doctor A",
                content_snapshot="Version 1",
            ),
        ]
        analyzer1.mark_analyzed(versions1, [])

        # 第二次分析（只有新版本）
        analyzer2 = IncrementalAnalyzer(state_file=str(state_file))
        versions2 = [
            VersionRecord(
                patient_id="P001",
                record_id="R001",
                version_id="v1",
                timestamp=datetime(2024, 1, 1, 10, 0, 0),
                author_id="A001",
                author_name="Doctor A",
                content_snapshot="Version 1",
            ),
            VersionRecord(
                patient_id="P001",
                record_id="R001",
                version_id="v2",
                timestamp=datetime(2024, 1, 1, 11, 0, 0),
                author_id="A001",
                author_name="Doctor A",
                content_snapshot="Version 2",
            ),
        ]

        new_versions = analyzer2.get_new_versions(versions2)
        assert len(new_versions) == 1
        assert new_versions[0].version_id == "v2"

    def test_reset(self, tmp_path):
        """测试重置增量状态"""
        analyzer = IncrementalAnalyzer(state_file=str(tmp_path / "state.pkl"))

        versions = [
            VersionRecord(
                patient_id="P001",
                record_id="R001",
                version_id="v1",
                timestamp=datetime(2024, 1, 1, 10, 0, 0),
                author_id="A001",
                author_name="Doctor A",
                content_snapshot="Version 1",
            ),
        ]
        analyzer.mark_analyzed(versions, [])

        analyzer.reset()

        assert len(analyzer._known_versions) == 0
        assert len(analyzer._known_modifications) == 0
        assert analyzer._last_analysis_time is None


class TestPerformanceAnalyzer:
    """性能分析器测试"""

    def test_perf_analyzer_init(self, tmp_path):
        """测试性能分析器初始化"""
        perf = PerformanceAnalyzer(
            cache_dir=str(tmp_path / "cache"),
            state_file=str(tmp_path / "state.pkl"),
            use_cache=True,
            use_incremental=True,
            use_parallel=True,
        )

        assert perf.cache is not None
        assert perf.incremental is not None
        assert perf.parallel is not None

    def test_perf_analyzer_disabled_features(self, tmp_path):
        """测试禁用某些特性"""
        perf = PerformanceAnalyzer(
            cache_dir=str(tmp_path / "cache"),
            state_file=str(tmp_path / "state.pkl"),
            use_cache=False,
            use_incremental=False,
            use_parallel=False,
        )

        assert perf.cache is None
        assert perf.incremental is None
        assert perf.parallel is None

    def test_compute_diff_with_cache(self, tmp_path):
        """测试带缓存的Diff计算"""
        perf = PerformanceAnalyzer(
            cache_dir=str(tmp_path / "cache"),
            use_cache=True,
            use_incremental=False,
            use_parallel=False,
        )

        v1 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v1",
            timestamp=datetime.now(),
            author_id="A001",
            author_name="Doctor A",
            content_snapshot="Line 1\nLine 2\nLine 3",
        )
        v2 = VersionRecord(
            patient_id="P001",
            record_id="R001",
            version_id="v2",
            timestamp=datetime.now(),
            author_id="A001",
            author_name="Doctor A",
            content_snapshot="Line 1\nLine 2 modified\nLine 3",
        )

        engine = DiffEngine()

        # 第一次计算（应该miss，然后put）
        mod1 = perf.compute_diff_with_cache(v1, v2, engine)
        assert mod1 is not None

        # 第二次应该从缓存获取（hit）
        mod2 = perf.compute_diff_with_cache(v1, v2, engine)
        assert mod2 is not None
        assert mod2.version_from == mod1.version_from
        assert mod2.version_to == mod1.version_to

        # 验证缓存命中
        stats = perf.cache.get_stats()
        assert stats['hits'] == 1
        assert stats['misses'] == 1

    def test_get_optimization_stats(self, tmp_path):
        """测试获取优化统计信息"""
        perf = PerformanceAnalyzer(
            cache_dir=str(tmp_path / "cache"),
            state_file=str(tmp_path / "state.pkl"),
            use_cache=True,
            use_incremental=True,
            use_parallel=True,
        )

        stats = perf.get_optimization_stats()
        assert stats['cache_enabled'] is True
        assert stats['incremental_enabled'] is True
        assert stats['parallel_enabled'] is True
        assert 'cache' in stats
        assert 'incremental' in stats
        assert 'parallel' in stats


class TestParallelProcessor:
    """并行处理器测试"""

    def test_parallel_init(self):
        """测试并行处理器初始化"""
        proc = ParallelProcessor(max_workers=2, use_threads=True)
        assert proc.max_workers == 2
        assert proc.use_threads is True

    def test_parallel_default_workers(self):
        """测试默认worker数"""
        proc = ParallelProcessor()
        assert proc.max_workers > 0

    def test_process_patients_empty(self):
        """测试处理空数据"""
        proc = ParallelProcessor(max_workers=2)

        results = proc.process_patients([], DiffEngine, type(AnomalyDetector()))
        assert len(results) == 0
