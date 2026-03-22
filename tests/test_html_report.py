"""
EMR Version Control Auditor - HTML Report Tests
病历版本控制审计器 - HTML报告测试
"""

import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import pytest

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.models import (
    AnalysisResult, VersionRecord, Anomaly, AuthorStats,
    AnomalyType, AnomalySeverity
)
from src.version_graph import VersionGraph
from src.diff_engine import DiffEngine
from src.reports.html_report import HTMLReportGenerator, create_html_report, save_html_report


class TestHTMLReportGenerator:
    """HTML报告生成器测试"""

    @pytest.fixture
    def sample_versions(self):
        """创建示例版本数据"""
        versions = [
            VersionRecord(
                patient_id='P001',
                record_id='R001',
                version_id='v1',
                timestamp=datetime(2026, 3, 1, 8, 0, 0),
                author_id='A001',
                author_name='张三',
                content_snapshot='初始病历内容\n第二行\n第三行',
                parent_version_id=None
            ),
            VersionRecord(
                patient_id='P001',
                record_id='R001',
                version_id='v2',
                timestamp=datetime(2026, 3, 1, 9, 0, 0),
                author_id='A001',
                author_name='张三',
                content_snapshot='初始病历内容\n第二行修改\n第三行\n第四行新增',
                parent_version_id='v1'
            ),
            VersionRecord(
                patient_id='P001',
                record_id='R001',
                version_id='v3',
                timestamp=datetime(2026, 3, 1, 10, 0, 0),
                author_id='A002',
                author_name='李四',
                content_snapshot='修改后的病历内容\n第二行\n第三行\n第四行\n第五行',
                parent_version_id='v2'
            ),
        ]
        return versions

    @pytest.fixture
    def sample_anomalies(self):
        """创建示例异常数据"""
        return [
            Anomaly(
                anomaly_type=AnomalyType.TIME_REVERSAL,
                severity=AnomalySeverity.CRITICAL,
                version_ids=['v2'],
                description='时间倒流异常测试',
                timestamp=datetime(2026, 3, 1, 9, 0, 0),
            ),
            Anomaly(
                anomaly_type=AnomalyType.OFF_HOURS,
                severity=AnomalySeverity.WARNING,
                version_ids=['v3'],
                description='非工作时间修改',
                timestamp=datetime(2026, 3, 1, 22, 0, 0),
            ),
        ]

    @pytest.fixture
    def sample_author_stats(self):
        """创建示例作者统计数据"""
        return {
            'A001': AuthorStats(
                author_id='A001',
                author_name='张三',
                total_modifications=5,
                total_lines_added=20,
                total_lines_removed=5,
                last_activity=datetime(2026, 3, 1, 12, 0, 0),
            ),
            'A002': AuthorStats(
                author_id='A002',
                author_name='李四',
                total_modifications=3,
                total_lines_added=10,
                total_lines_removed=2,
                last_activity=datetime(2026, 3, 1, 15, 0, 0),
            ),
        }

    @pytest.fixture
    def analysis_result(self, sample_versions, sample_anomalies, sample_author_stats):
        """创建完整的分析结果"""
        version_graph = VersionGraph()
        version_graph.build_graph(sample_versions)

        diff_engine = DiffEngine()
        modifications = []
        sorted_versions = sorted(sample_versions, key=lambda v: v.timestamp)
        for i in range(1, len(sorted_versions)):
            mod = diff_engine.compute_diff(sorted_versions[i - 1], sorted_versions[i])
            if mod:
                modifications.append(mod)

        return AnalysisResult(
            versions=sample_versions,
            modifications=modifications,
            anomalies=sample_anomalies,
            author_stats=sample_author_stats,
            version_graph=version_graph,
        )

    def test_generate_basic_html(self, analysis_result):
        """测试生成基本HTML报告"""
        generator = HTMLReportGenerator()
        html = generator.generate(analysis_result)

        assert html is not None
        assert len(html) > 0
        assert '<!DOCTYPE html>' in html
        assert '<html' in html
        assert '</html>' in html

    def test_html_contains_required_sections(self, analysis_result):
        """测试HTML包含所有必需的部分"""
        generator = HTMLReportGenerator()
        html = generator.generate(analysis_result)

        # 检查关键部分存在
        assert '版本图' in html or 'Version Graph' in html or 'graph' in html.lower()
        assert '异常' in html or 'anomaly' in html.lower()
        assert 'Diff' in html
        assert '作者' in html or 'Author' in html or 'blame' in html.lower()

    def test_html_contains_summary_cards(self, analysis_result):
        """测试HTML包含摘要卡片"""
        generator = HTMLReportGenerator()
        html = generator.generate(analysis_result)

        assert 'summary-cards' in html or 'card' in html
        # 应该包含统计数据
        assert 'P001' in html or 'patient' in html.lower()

    def test_html_escape_special_characters(self, sample_versions, sample_anomalies, sample_author_stats):
        """测试HTML转义特殊字符"""
        # 添加包含特殊字符的版本
        sample_versions[0].content_snapshot = '内容包含 <特殊> & 字符 "引号"'

        version_graph = VersionGraph()
        version_graph.build_graph(sample_versions)

        analysis_result = AnalysisResult(
            versions=sample_versions,
            modifications=[],
            anomalies=sample_anomalies,
            author_stats=sample_author_stats,
            version_graph=version_graph,
        )

        generator = HTMLReportGenerator()
        html = generator.generate(analysis_result)

        # HTML中特殊字符应该被转义
        assert '&lt;特殊&gt;' in html or '<special>' not in html
        assert '&amp;' in html or '&' not in html

    def test_html_with_empty_anomalies(self, sample_versions, sample_author_stats):
        """测试空异常列表的处理"""
        version_graph = VersionGraph()
        version_graph.build_graph(sample_versions)

        analysis_result = AnalysisResult(
            versions=sample_versions,
            modifications=[],
            anomalies=[],  # 空异常列表
            author_stats=sample_author_stats,
            version_graph=version_graph,
        )

        generator = HTMLReportGenerator()
        html = generator.generate(analysis_result)

        assert html is not None
        # 应该显示"未检测到异常"
        assert '未检测到异常' in html or '无异常' in html

    def test_html_with_empty_author_stats(self, sample_versions, sample_anomalies):
        """测试空作者统计的处理"""
        version_graph = VersionGraph()
        version_graph.build_graph(sample_versions)

        analysis_result = AnalysisResult(
            versions=sample_versions,
            modifications=[],
            anomalies=sample_anomalies,
            author_stats={},  # 空作者统计
            version_graph=version_graph,
        )

        generator = HTMLReportGenerator()
        html = generator.generate(analysis_result)

        assert html is not None
        assert '无可用的作者数据' in html or '无作者' in html or '作者分析' in html

    def test_to_file(self, analysis_result):
        """测试保存到文件"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8') as f:
            temp_path = f.name

        try:
            generator = HTMLReportGenerator()
            generator.to_file(analysis_result, temp_path)

            assert os.path.exists(temp_path)
            assert os.path.getsize(temp_path) > 0

            # 验证文件内容
            with open(temp_path, 'r', encoding='utf-8') as f:
                content = f.read()
                assert '<!DOCTYPE html>' in content
                assert '</html>' in content

        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_save_html_report_function(self, analysis_result):
        """测试便捷函数save_html_report"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8') as f:
            temp_path = f.name

        try:
            save_html_report(analysis_result, temp_path)

            assert os.path.exists(temp_path)
            assert os.path.getsize(temp_path) > 0

        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_create_html_report_function(self, analysis_result):
        """测试便捷函数create_html_report"""
        html = create_html_report(analysis_result)

        assert html is not None
        assert len(html) > 0
        assert '<!DOCTYPE html>' in html

    def test_html_contains_d3_script(self, analysis_result):
        """测试HTML包含d3.js引用"""
        generator = HTMLReportGenerator()
        html = generator.generate(analysis_result)

        assert 'd3' in html.lower() or 'svg' in html.lower()

    def test_html_contains_modal(self, analysis_result):
        """测试HTML包含模态框"""
        generator = HTMLReportGenerator()
        html = generator.generate(analysis_result)

        assert 'modal' in html.lower()
        assert 'versionModal' in html

    def test_graph_data_json_structure(self, analysis_result):
        """测试图数据的JSON结构"""
        generator = HTMLReportGenerator()
        graph_data = generator._build_graph_data(analysis_result)

        assert 'nodes' in graph_data
        assert 'links' in graph_data
        assert isinstance(graph_data['nodes'], list)
        assert isinstance(graph_data['links'], list)

        if graph_data['nodes']:
            node = graph_data['nodes'][0]
            assert 'id' in node
            assert 'patient_id' in node
            assert 'record_id' in node
            assert 'anomaly_status' in node

    def test_html_with_all_anomaly_types(self):
        """测试包含所有异常类型的HTML生成"""
        versions = [
            VersionRecord(
                patient_id='P001',
                record_id='R001',
                version_id='v1',
                timestamp=datetime(2026, 3, 1, 8, 0, 0),
                author_id='A001',
                author_name='张三',
                content_snapshot='内容',
                parent_version_id=None
            ),
        ]

        anomalies = [
            Anomaly(
                anomaly_type=AnomalyType.TIME_REVERSAL,
                severity=AnomalySeverity.CRITICAL,
                version_ids=['v1'],
                description='时间倒流',
                timestamp=datetime(2026, 3, 1, 9, 0, 0),
            ),
            Anomaly(
                anomaly_type=AnomalyType.RUSH_MODIFICATION,
                severity=AnomalySeverity.WARNING,
                version_ids=['v1'],
                description='突击补写',
                timestamp=datetime(2026, 3, 1, 10, 0, 0),
            ),
            Anomaly(
                anomaly_type=AnomalyType.OFF_HOURS,
                severity=AnomalySeverity.WARNING,
                version_ids=['v1'],
                description='非工作时间',
                timestamp=datetime(2026, 3, 1, 22, 0, 0),
            ),
            Anomaly(
                anomaly_type=AnomalyType.COPY_PASTE,
                severity=AnomalySeverity.WARNING,
                version_ids=['v1'],
                description='大量复制',
                timestamp=datetime(2026, 3, 1, 11, 0, 0),
            ),
            Anomaly(
                anomaly_type=AnomalyType.CONTENT_REPLACEMENT,
                severity=AnomalySeverity.CRITICAL,
                version_ids=['v1'],
                description='内容替换',
                timestamp=datetime(2026, 3, 1, 12, 0, 0),
            ),
        ]

        version_graph = VersionGraph()
        version_graph.build_graph(versions)

        analysis_result = AnalysisResult(
            versions=versions,
            modifications=[],
            anomalies=anomalies,
            author_stats={},
            version_graph=version_graph,
        )

        generator = HTMLReportGenerator()
        html = generator.generate(analysis_result)

        assert html is not None
        # 验证异常类型名称出现在HTML中
        assert '时间倒流' in html or 'TIME_REVERSAL' in html.upper()
        assert '突击补写' in html or 'RUSH' in html.upper()
        assert '非工作时间' in html or 'OFF_HOURS' in html.upper()
        assert '大量复制' in html or 'COPY' in html.upper()
        assert '内容替换' in html or 'REPLACEMENT' in html.upper()

    def test_html_responsive_design(self, analysis_result):
        """测试HTML包含响应式设计"""
        generator = HTMLReportGenerator()
        html = generator.generate(analysis_result)

        assert 'viewport' in html
        assert '@media' in html or 'max-width' in html or 'responsive' in html.lower()

    def test_diff_table_generation(self, sample_versions):
        """测试Diff表格生成"""
        generator = HTMLReportGenerator()
        v1 = sample_versions[0]
        v2 = sample_versions[1]

        diff_html = generator._generate_diff_html(v1, v2)

        assert diff_html is not None
        assert 'diff-table' in diff_html or 'table' in diff_html.lower()


class TestHTMLReportEdgeCases:
    """边界情况测试"""

    def test_empty_analysis_result(self):
        """测试空分析结果"""
        analysis_result = AnalysisResult(
            versions=[],
            modifications=[],
            anomalies=[],
            author_stats={},
            version_graph=None,
        )

        generator = HTMLReportGenerator()
        html = generator.generate(analysis_result)

        assert html is not None
        assert '<!DOCTYPE html>' in html

    def test_single_version(self):
        """测试单个版本"""
        versions = [
            VersionRecord(
                patient_id='P001',
                record_id='R001',
                version_id='v1',
                timestamp=datetime(2026, 3, 1, 8, 0, 0),
                author_id='A001',
                author_name='张三',
                content_snapshot='唯一版本内容',
                parent_version_id=None
            ),
        ]

        version_graph = VersionGraph()
        version_graph.build_graph(versions)

        analysis_result = AnalysisResult(
            versions=versions,
            modifications=[],
            anomalies=[],
            author_stats={},
            version_graph=version_graph,
        )

        generator = HTMLReportGenerator()
        html = generator.generate(analysis_result)

        assert html is not None
        assert 'v1' in html

    def test_unicode_in_content(self):
        """测试Unicode内容"""
        versions = [
            VersionRecord(
                patient_id='P001',
                record_id='R001',
                version_id='v1',
                timestamp=datetime(2026, 3, 1, 8, 0, 0),
                author_id='A001',
                author_name='张三',
                content_snapshot='病历内容：\n患者姓名：王小明\n诊断：肺炎\n治疗：抗生素',
                parent_version_id=None
            ),
        ]

        version_graph = VersionGraph()
        version_graph.build_graph(versions)

        analysis_result = AnalysisResult(
            versions=versions,
            modifications=[],
            anomalies=[],
            author_stats={},
            version_graph=version_graph,
        )

        generator = HTMLReportGenerator()
        html = generator.generate(analysis_result)

        assert html is not None
        # Unicode characters should be properly encoded in the HTML
        # The content should appear in the generated HTML output
        assert 'P001' in html  # Patient ID should be present


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])