"""
Tests for LLM Reporter
病历版本控制审计器 - LLM报告生成器测试
"""

import pytest
from datetime import datetime
from unittest.mock import patch, MagicMock

from src.llm_reporter import LLMReporter, create_llm_reporter
from src.models import (
    AnalysisResult, VersionRecord, Anomaly, AuthorStats,
    AnomalyType, AnomalySeverity, Modification
)


def create_test_version(
    version_id: str,
    patient_id: str = "P001",
    record_id: str = "R001",
    author_id: str = "A001",
    author_name: str = "张三",
    content: str = "病历内容",
    parent_version_id: str = None,
    timestamp: datetime = None
) -> VersionRecord:
    """创建测试用VersionRecord"""
    if timestamp is None:
        timestamp = datetime(2024, 1, 15, 10, 0, 0)
    return VersionRecord(
        patient_id=patient_id,
        record_id=record_id,
        version_id=version_id,
        timestamp=timestamp,
        author_id=author_id,
        author_name=author_name,
        content_snapshot=content,
        parent_version_id=parent_version_id
    )


def create_test_anomaly(
    anomaly_type: AnomalyType = AnomalyType.TIME_REVERSAL,
    severity: AnomalySeverity = AnomalySeverity.CRITICAL,
    version_ids: list = None,
    timestamp: datetime = None
) -> Anomaly:
    """创建测试用Anomaly"""
    if version_ids is None:
        version_ids = ["V001"]
    if timestamp is None:
        timestamp = datetime(2024, 1, 15, 14, 30, 0)
    return Anomaly(
        anomaly_type=anomaly_type,
        severity=severity,
        version_ids=version_ids,
        description=f"测试异常: {anomaly_type.value}",
        details={"test": "data"},
        timestamp=timestamp
    )


def create_test_author_stats(
    author_id: str = "A001",
    author_name: str = "张三",
    modifications: int = 10,
    lines_added: int = 100,
    lines_removed: int = 20,
    last_activity: datetime = None
) -> AuthorStats:
    """创建测试用AuthorStats"""
    if last_activity is None:
        last_activity = datetime(2024, 1, 15, 18, 0, 0)
    return AuthorStats(
        author_id=author_id,
        author_name=author_name,
        total_modifications=modifications,
        total_lines_added=lines_added,
        total_lines_removed=lines_removed,
        last_activity=last_activity
    )


def create_test_analysis_result() -> AnalysisResult:
    """创建测试用AnalysisResult"""
    versions = [
        create_test_version("V001", timestamp=datetime(2024, 1, 15, 8, 0, 0)),
        create_test_version("V002", "P001", "R001", "A001", "张三", "病历内容V2",
                           parent_version_id="V001", timestamp=datetime(2024, 1, 15, 10, 0, 0)),
        create_test_version("V003", "P001", "R001", "A002", "李四", "病历内容V3",
                           parent_version_id="V002", timestamp=datetime(2024, 1, 15, 14, 0, 0)),
    ]

    modifications = [
        Modification(version_from="V001", version_to="V002", diff_type="modified",
                   lines_added=10, lines_removed=5),
        Modification(version_from="V002", version_to="V003", diff_type="modified",
                   lines_added=20, lines_removed=10),
    ]

    anomalies = [
        create_test_anomaly(AnomalyType.TIME_REVERSAL, AnomalySeverity.CRITICAL,
                           ["V003"], datetime(2024, 1, 15, 14, 30, 0)),
        create_test_anomaly(AnomalyType.RUSH_MODIFICATION, AnomalySeverity.WARNING,
                           ["V001", "V002"], datetime(2024, 1, 15, 9, 0, 0)),
        create_test_anomaly(AnomalyType.OFF_HOURS, AnomalySeverity.WARNING,
                           ["V002"], datetime(2024, 1, 15, 22, 0, 0)),
    ]

    author_stats = {
        "A001": create_test_author_stats("A001", "张三", 5, 50, 10),
        "A002": create_test_author_stats("A002", "李四", 3, 30, 5),
    }

    return AnalysisResult(
        versions=versions,
        modifications=modifications,
        anomalies=anomalies,
        author_stats=author_stats,
        version_graph=None
    )


class TestLLMReporterInit:
    """测试LLMReporter初始化"""

    def test_init_with_defaults(self):
        """测试默认初始化"""
        reporter = LLMReporter()
        assert reporter.api_provider == "openai"
        assert reporter.model == LLMReporter.DEFAULT_OPENAI_MODEL
        assert reporter.temperature == 0.7
        assert reporter.max_tokens == 2048

    def test_init_with_custom_params(self):
        """测试自定义参数初始化"""
        reporter = LLMReporter(
            api_provider="anthropic",
            model="claude-3-opus",
            temperature=0.5,
            max_tokens=1024
        )
        assert reporter.api_provider == "anthropic"
        assert reporter.model == "claude-3-opus"
        assert reporter.temperature == 0.5
        assert reporter.max_tokens == 1024

    def test_is_available_without_key(self):
        """测试无API密钥时is_available返回False"""
        with patch.dict('os.environ', {}, clear=True):
            reporter = LLMReporter(api_key=None)
            assert reporter.is_available is False

    def test_is_available_with_key(self):
        """测试有API密钥时is_available返回True"""
        with patch.dict('os.environ', {"OPENAI_API_KEY": "test-key-123"}):
            reporter = LLMReporter()
            assert reporter.is_available is True

    def test_is_available_anthropic_with_key(self):
        """测试Anthropic API密钥"""
        with patch.dict('os.environ', {"ANTHROPIC_API_KEY": "test-key-456"}):
            reporter = LLMReporter(api_provider="anthropic")
            assert reporter.is_available is True


class TestLLMReporterGenerateSummary:
    """测试generate_summary方法"""

    def test_generate_summary_without_llm(self):
        """测试无LLM时生成模拟摘要"""
        reporter = LLMReporter()
        result = create_test_analysis_result()

        summary = reporter.generate_summary(result)

        assert "病历版本审计分析摘要" in summary
        assert "V001" in summary or "版本" in summary

    def test_generate_summary_with_mock_llm(self):
        """测试使用mock LLM生成摘要"""
        reporter = LLMReporter()
        reporter._is_available = True
        result = create_test_analysis_result()

        mock_response = "这是模拟的LLM响应摘要"
        with patch.object(reporter, '_call_llm', return_value=mock_response):
            summary = reporter.generate_summary(result)
            assert summary == mock_response

    def test_generate_summary_call_llm_with_prompt(self):
        """测试调用LLM时传递了正确的提示词"""
        reporter = LLMReporter()
        reporter._is_available = True
        result = create_test_analysis_result()

        with patch.object(reporter, '_call_llm', wraps=reporter._call_llm) as mock_call:
            with patch.object(reporter, '_build_summary_prompt', wraps=reporter._build_summary_prompt) as mock_prompt:
                mock_call.return_value = "test"
                reporter.generate_summary(result)
                mock_prompt.assert_called_once_with(result)
                mock_call.assert_called_once()


class TestLLMReporterExplainAnomaly:
    """测试explain_anomaly方法"""

    def test_explain_anomaly_without_llm(self):
        """测试无LLM时生成模拟异常解释"""
        reporter = LLMReporter()
        anomaly = create_test_anomaly()

        explanation = reporter.explain_anomaly(anomaly)

        assert "时间倒流" in explanation or "异常" in explanation
        assert "V001" in explanation

    def test_explain_anomaly_with_mock_llm(self):
        """测试使用mock LLM解释异常"""
        reporter = LLMReporter()
        reporter._is_available = True
        anomaly = create_test_anomaly()

        mock_response = "这是模拟的异常解释"
        with patch.object(reporter, '_call_llm', return_value=mock_response):
            explanation = reporter.explain_anomaly(anomaly)
            assert explanation == mock_response


class TestLLMReporterGenerateAuditNarrative:
    """测试generate_audit_narrative方法"""

    def test_generate_audit_narrative_without_llm(self):
        """测试无LLM时生成模拟审计叙事"""
        reporter = LLMReporter()
        result = create_test_analysis_result()

        narrative = reporter.generate_audit_narrative(result)

        assert "审计" in narrative or "报告" in narrative
        assert "张三" in narrative or "李四" in narrative or "作者" in narrative

    def test_generate_audit_narrative_with_graph_and_blame(self):
        """测试包含图和blame信息的审计叙事"""
        reporter = LLMReporter()
        result = create_test_analysis_result()

        narrative = reporter.generate_audit_narrative(result, include_graph=True, include_blame=True)

        assert "审计" in narrative
        assert "作者" in narrative or "张三" in narrative

    def test_generate_audit_narrative_without_blame(self):
        """测试不包含blame信息的审计叙事"""
        reporter = LLMReporter()
        result = create_test_analysis_result()

        narrative = reporter.generate_audit_narrative(result, include_blame=False)

        assert "审计" in narrative

    def test_generate_audit_narrative_with_mock_llm(self):
        """测试使用mock LLM生成审计叙事"""
        reporter = LLMReporter()
        reporter._is_available = True
        result = create_test_analysis_result()

        mock_response = "这是模拟的审计叙事报告"
        with patch.object(reporter, '_call_llm', return_value=mock_response):
            narrative = reporter.generate_audit_narrative(result)
            assert narrative == mock_response


class TestLLMReporterGenerateBlameNarrative:
    """测试generate_blame_narrative方法"""

    def test_generate_blame_narrative_without_llm(self):
        """测试无LLM时生成模拟blame叙事"""
        reporter = LLMReporter()
        author_stats = {
            "A001": create_test_author_stats("A001", "张三", 10, 100, 20),
            "A002": create_test_author_stats("A002", "李四", 5, 50, 10),
        }

        narrative = reporter.generate_blame_narrative(author_stats)

        assert "作者" in narrative or "分析" in narrative
        assert "张三" in narrative or "李四" in narrative

    def test_generate_blame_narrative_with_mock_llm(self):
        """测试使用mock LLM生成blame叙事"""
        reporter = LLMReporter()
        reporter._is_available = True
        author_stats = {
            "A001": create_test_author_stats("A001", "张三", 10, 100, 20),
        }

        mock_response = "这是模拟的作者活动分析报告"
        with patch.object(reporter, '_call_llm', return_value=mock_response):
            narrative = reporter.generate_blame_narrative(author_stats)
            assert narrative == mock_response

    def test_generate_blame_narrative_empty_stats(self):
        """测试空作者统计数据"""
        reporter = LLMReporter()
        narrative = reporter.generate_blame_narrative({})
        assert "作者" in narrative or "0" in narrative


class TestLLMReporterCallLLM:
    """测试_call_llm内部方法"""

    def test_call_llm_unsupported_provider(self):
        """测试不支持的API提供商"""
        reporter = LLMReporter(api_provider="unsupported")
        reporter._is_available = True

        with pytest.raises(ValueError, match="Unsupported API provider"):
            reporter._call_llm("test prompt")


class TestLLMReporterBuildPrompts:
    """测试提示词构建方法"""

    def test_build_summary_prompt(self):
        """测试摘要提示词构建"""
        reporter = LLMReporter()
        result = create_test_analysis_result()

        prompt = reporter._build_summary_prompt(result)

        assert "审计" in prompt or "摘要" in prompt
        assert "3" in prompt  # 版本数量

    def test_build_anomaly_explanation_prompt(self):
        """测试异常解释提示词构建"""
        reporter = LLMReporter()
        anomaly = create_test_anomaly(AnomalyType.TIME_REVERSAL, AnomalySeverity.CRITICAL)

        prompt = reporter._build_anomaly_explanation_prompt(anomaly)

        assert "时间倒流" in prompt
        assert "V001" in prompt

    def test_build_audit_narrative_prompt(self):
        """测试审计叙事提示词构建"""
        reporter = LLMReporter()
        result = create_test_analysis_result()

        prompt = reporter._build_audit_narrative_prompt(result)

        assert "审计" in prompt
        assert "叙事" in prompt or "报告" in prompt

    def test_build_blame_narrative_prompt(self):
        """测试blame叙事提示词构建"""
        reporter = LLMReporter()
        author_stats = {
            "A001": create_test_author_stats("A001", "张三", 10, 100, 20),
        }

        prompt = reporter._build_blame_narrative_prompt(author_stats)

        assert "作者" in prompt
        assert "张三" in prompt


class TestLLMReporterMockResponses:
    """测试模拟响应生成方法"""

    def test_generate_mock_summary(self):
        """测试模拟摘要生成"""
        reporter = LLMReporter()
        result = create_test_analysis_result()

        summary = reporter._generate_mock_summary(result)

        assert "摘要" in summary
        assert "3" in summary  # 版本数
        assert "3" in summary  # 异常数

    def test_generate_mock_anomaly_explanation(self):
        """测试模拟异常解释生成"""
        reporter = LLMReporter()
        anomaly = create_test_anomaly(AnomalyType.RUSH_MODIFICATION, AnomalySeverity.CRITICAL)

        explanation = reporter._generate_mock_anomaly_explanation(anomaly)

        assert "突击补写" in explanation
        assert "异常" in explanation

    def test_generate_mock_audit_narrative(self):
        """测试模拟审计叙事生成"""
        reporter = LLMReporter()
        result = create_test_analysis_result()

        narrative = reporter._generate_mock_audit_narrative(result)

        assert "审计" in narrative
        assert "背景" in narrative
        assert "结论" in narrative or "建议" in narrative

    def test_generate_mock_blame_narrative(self):
        """测试模拟blame叙事生成"""
        reporter = LLMReporter()
        author_stats = {
            "A001": create_test_author_stats("A001", "张三", 10, 100, 20),
            "A002": create_test_author_stats("A002", "李四", 5, 50, 10),
        }

        narrative = reporter._generate_mock_blame_narrative(author_stats)

        assert "作者" in narrative
        assert "张三" in narrative
        assert "李四" in narrative

    def test_generate_mock_summary_with_error(self):
        """测试带错误信息的模拟摘要"""
        reporter = LLMReporter()
        result = create_test_analysis_result()

        summary = reporter._generate_mock_summary(result, error="Connection timeout")

        assert "摘要" in summary
        assert "Connection timeout" in summary


class TestLLMReporterExplainMethods:
    """测试异常解释辅助方法"""

    def test_explain_anomaly_meaning(self):
        """测试异常含义解释"""
        reporter = LLMReporter()

        time_reversal_meaning = reporter._explain_anomaly_meaning(
            create_test_anomaly(AnomalyType.TIME_REVERSAL)
        )
        assert "时间" in time_reversal_meaning

        rush_meaning = reporter._explain_anomaly_meaning(
            create_test_anomaly(AnomalyType.RUSH_MODIFICATION)
        )
        assert "突击" in rush_meaning or "短时间" in rush_meaning

        copy_meaning = reporter._explain_anomaly_meaning(
            create_test_anomaly(AnomalyType.COPY_PASTE)
        )
        assert "复制" in copy_meaning or "相似" in copy_meaning

    def test_explain_possible_causes(self):
        """测试可能原因解释"""
        reporter = LLMReporter()

        causes = reporter._explain_possible_causes(
            create_test_anomaly(AnomalyType.TIME_REVERSAL)
        )
        assert "时间" in causes or "错误" in causes

    def test_explain_quality_significance(self):
        """测试质控意义解释"""
        reporter = LLMReporter()

        significance = reporter._explain_quality_significance(
            create_test_anomaly(AnomalyType.RUSH_MODIFICATION)
        )
        assert "质控" in significance or "及时性" in significance or "突击" in significance


class TestCreateLLMReporter:
    """测试create_llm_reporter便捷函数"""

    def test_create_with_defaults(self):
        """测试默认创建"""
        with patch.dict('os.environ', {"OPENAI_API_KEY": "test"}, clear=False):
            reporter = create_llm_reporter()
            assert reporter.api_provider == "openai"
            assert reporter.is_available is True

    def test_create_anthropic(self):
        """测试创建Anthropic reporter"""
        with patch.dict('os.environ', {"ANTHROPIC_API_KEY": "test"}, clear=False):
            reporter = create_llm_reporter(provider="anthropic")
            assert reporter.api_provider == "anthropic"

    def test_create_with_custom_model(self):
        """测试创建自定义模型reporter"""
        with patch.dict('os.environ', {"OPENAI_API_KEY": "test"}, clear=False):
            reporter = create_llm_reporter(model="gpt-3.5-turbo")
            assert reporter.model == "gpt-3.5-turbo"


class TestLLMReporterEdgeCases:
    """测试边界情况"""

    def test_generate_summary_empty_result(self):
        """测试空分析结果"""
        reporter = LLMReporter()
        empty_result = AnalysisResult()

        summary = reporter.generate_summary(empty_result)

        assert "摘要" in summary or "0" in summary

    def test_generate_audit_narrative_no_anomalies(self):
        """测试无异常的分析结果"""
        reporter = LLMReporter()
        result = AnalysisResult(
            versions=[create_test_version("V001")],
            modifications=[],
            anomalies=[],
            author_stats={},
            version_graph=None
        )

        narrative = reporter.generate_audit_narrative(result)

        assert "审计" in narrative
        assert "异常" not in narrative or "未发现" in narrative

    def test_generate_blame_narrative_single_author(self):
        """测试单作者统计"""
        reporter = LLMReporter()
        author_stats = {
            "A001": create_test_author_stats("A001", "张三", 1, 10, 2),
        }

        narrative = reporter.generate_blame_narrative(author_stats)

        assert "作者" in narrative
        assert "张三" in narrative

    def test_anomaly_explanation_all_types(self):
        """测试所有异常类型的解释"""
        reporter = LLMReporter()

        for anomaly_type in AnomalyType:
            anomaly = create_test_anomaly(anomaly_type)
            explanation = reporter._generate_mock_anomaly_explanation(anomaly)
            assert len(explanation) > 0
