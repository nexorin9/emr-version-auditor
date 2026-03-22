"""
EMR Version Control Auditor - LLM Reporter
病历版本控制审计器 - LLM报告生成器

使用LLM将版本分析结果生成为自然语言审计报告。
支持 OpenAI GPT 和 Anthropic Claude 模型。
当API密钥不可用时，使用模板生成模拟报告。
"""

import os
import json
from typing import Dict, List, Optional, Any
from datetime import datetime

from .models import (
    AnalysisResult, VersionRecord, Anomaly, AuthorStats,
    AnomalyType, AnomalySeverity
)


class LLMReporter:
    """
    LLM报告生成器

    支持配置 OpenAI/Anthropic API key 和模型选择。
    当API密钥不可用时，使用模板生成模拟报告。
    """

    DEFAULT_OPENAI_MODEL = "gpt-4"
    DEFAULT_ANTHROPIC_MODEL = "claude-3-sonnet-20240229"

    def __init__(
        self,
        api_provider: str = "openai",
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048
    ):
        """
        初始化LLM报告生成器

        Args:
            api_provider: API提供商 ("openai" 或 "anthropic")
            api_key: API密钥，如果为None则从环境变量读取
            model: 模型名称，默认使用提供商的最佳模型
            temperature: 生成温度 (0-1)
            max_tokens: 最大生成token数
        """
        self.api_provider = api_provider.lower()
        self.api_key = api_key or self._get_api_key_from_env()
        self.model = model or self._get_default_model()
        self.temperature = temperature
        self.max_tokens = max_tokens
        self._is_available = self.api_key is not None

    def _get_api_key_from_env(self) -> Optional[str]:
        """从环境变量获取API密钥"""
        if self.api_provider == "openai":
            return os.environ.get("OPENAI_API_KEY")
        elif self.api_provider == "anthropic":
            return os.environ.get("ANTHROPIC_API_KEY")
        return None

    def _get_default_model(self) -> str:
        """获取默认模型"""
        if self.api_provider == "openai":
            return self.DEFAULT_OPENAI_MODEL
        elif self.api_provider == "anthropic":
            return self.DEFAULT_ANTHROPIC_MODEL
        return self.DEFAULT_OPENAI_MODEL

    @property
    def is_available(self) -> bool:
        """检查LLM是否可用（API密钥是否配置）"""
        return self._is_available

    def generate_summary(self, analysis_result: AnalysisResult) -> str:
        """
        生成分析摘要

        Args:
            analysis_result: 分析结果

        Returns:
            分析摘要文本
        """
        if not self.is_available:
            return self._generate_mock_summary(analysis_result)

        try:
            return self._call_llm(self._build_summary_prompt(analysis_result))
        except Exception as e:
            return self._generate_mock_summary(analysis_result, error=str(e))

    def explain_anomaly(self, anomaly: Anomaly) -> str:
        """
        用自然语言解释异常

        Args:
            anomaly: 异常对象

        Returns:
            异常的自然语言解释
        """
        if not self.is_available:
            return self._generate_mock_anomaly_explanation(anomaly)

        try:
            return self._call_llm(self._build_anomaly_explanation_prompt(anomaly))
        except Exception as e:
            return self._generate_mock_anomaly_explanation(anomaly, error=str(e))

    def generate_audit_narrative(
        self,
        analysis_result: AnalysisResult,
        include_graph: bool = True,
        include_blame: bool = True
    ) -> str:
        """
        生成完整的审计叙事报告

        Args:
            analysis_result: 分析结果
            include_graph: 是否包含版本图信息
            include_blame: 是否包含blame归因信息

        Returns:
            完整的审计叙事报告
        """
        if not self.is_available:
            return self._generate_mock_audit_narrative(
                analysis_result,
                include_graph=include_graph,
                include_blame=include_blame
            )

        try:
            prompt = self._build_audit_narrative_prompt(
                analysis_result,
                include_graph=include_graph,
                include_blame=include_blame
            )
            return self._call_llm(prompt)
        except Exception as e:
            return self._generate_mock_audit_narrative(
                analysis_result,
                include_graph=include_graph,
                include_blame=include_blame,
                error=str(e)
            )

    def generate_blame_narrative(self, author_stats: Dict[str, AuthorStats]) -> str:
        """
        生成作者活动分析报告

        Args:
            author_stats: 作者统计数据字典

        Returns:
            作者活动分析报告
        """
        if not self.is_available:
            return self._generate_mock_blame_narrative(author_stats)

        try:
            prompt = self._build_blame_narrative_prompt(author_stats)
            return self._call_llm(prompt)
        except Exception as e:
            return self._generate_mock_blame_narrative(author_stats, error=str(e))

    def _call_llm(self, prompt: str) -> str:
        """
        调用LLM API

        Args:
            prompt: 提示词

        Returns:
            LLM生成的文本
        """
        if self.api_provider == "openai":
            return self._call_openai(prompt)
        elif self.api_provider == "anthropic":
            return self._call_anthropic(prompt)
        else:
            raise ValueError(f"Unsupported API provider: {self.api_provider}")

    def _call_openai(self, prompt: str) -> str:
        """调用OpenAI API"""
        try:
            from openai import OpenAI
        except ImportError:
            raise ImportError("openai package not installed. Run: pip install openai")

        client = OpenAI(api_key=self.api_key)
        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "你是一个专业的医疗病历审计助手，擅长生成清晰、准确的审计报告。"},
                {"role": "user", "content": prompt}
            ],
            temperature=self.temperature,
            max_tokens=self.max_tokens
        )
        return response.choices[0].message.content

    def _call_anthropic(self, prompt: str) -> str:
        """调用Anthropic API"""
        try:
            import anthropic
        except ImportError:
            raise ImportError("anthropic package not installed. Run: pip install anthropic")

        client = anthropic.Anthropic(api_key=self.api_key)
        response = client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            messages=[
                {"role": "user", "content": prompt}
            ],
            system="你是一个专业的医疗病历审计助手，擅长生成清晰、准确的审计报告。"
        )
        return response.content[0].text

    def _build_summary_prompt(self, analysis_result: AnalysisResult) -> str:
        """构建分析摘要提示词"""
        total_versions = len(analysis_result.versions)
        total_anomalies = len(analysis_result.anomalies)
        critical_count = sum(1 for a in analysis_result.anomalies if a.severity == AnomalySeverity.CRITICAL)
        warning_count = sum(1 for a in analysis_result.anomalies if a.severity == AnomalySeverity.WARNING)
        anomaly_by_type = analysis_result.get_anomaly_count_by_type()

        unique_patients = len(set(v.patient_id for v in analysis_result.versions))
        unique_records = len(set(v.record_id for v in analysis_result.versions))
        unique_authors = len(set(v.author_id for v in analysis_result.versions))

        prompt = f"""请为以下病历版本审计结果生成简洁的分析摘要：

## 审计概览
- 审计版本总数：{total_versions}
- 涉及患者数：{unique_patients}
- 涉及病历数：{unique_records}
- 涉及作者数：{unique_authors}

## 异常统计
- 异常总数：{total_anomalies}
- 严重异常(CRITICAL)：{critical_count}
- 警告异常(WARNING)：{warning_count}

## 异常类型分布
{json.dumps(anomaly_by_type, ensure_ascii=False, indent=2)}

请生成一段专业、简洁的分析摘要，包含：
1. 整体审计结论
2. 主要发现的问题类型
3. 建议的后续处理措施
"""
        return prompt

    def _build_anomaly_explanation_prompt(self, anomaly: Anomaly) -> str:
        """构建异常解释提示词"""
        anomaly_type_names = {
            AnomalyType.TIME_REVERSAL: "时间倒流",
            AnomalyType.RUSH_MODIFICATION: "突击补写",
            AnomalyType.COPY_PASTE: "大量复制",
            AnomalyType.OFF_HOURS: "非工作时间修改",
            AnomalyType.CONTENT_REPLACEMENT: "内容替换",
        }
        type_name = anomaly_type_names.get(anomaly.anomaly_type, anomaly.anomaly_type.value)
        severity_name = "严重" if anomaly.severity == AnomalySeverity.CRITICAL else "警告"

        prompt = f"""请解释以下病历版本审计中检测到的异常：

## 异常类型：{type_name}
## 严重程度：{severity_name}
## 涉及版本：{', '.join(anomaly.version_ids)}
## 异常描述：{anomaly.description}

## 详细信息
{json.dumps(anomaly.details, ensure_ascii=False, indent=2)}

请用自然语言详细解释：
1. 这个异常的含义和可能的产生原因
2. 为什么这是一个值得关注的问题
3. 在病历质量控制中的意义
"""
        return prompt

    def _build_audit_narrative_prompt(
        self,
        analysis_result: AnalysisResult,
        include_graph: bool = True,
        include_blame: bool = True
    ) -> str:
        """构建审计叙事报告提示词"""
        total_versions = len(analysis_result.versions)
        total_anomalies = len(analysis_result.anomalies)
        critical_anomalies = [a for a in analysis_result.anomalies if a.severity == AnomalySeverity.CRITICAL]

        prompt = f"""请为以下病历版本审计生成一份完整的自然语言审计叙事报告：

## 基本统计
- 审计版本总数：{total_versions}
- 检测到的异常总数：{total_anomalies}
- 严重异常数量：{len(critical_anomalies)}

"""
        if critical_anomalies:
            prompt += "## 严重异常列表\n"
            for i, a in enumerate(critical_anomalies[:5], 1):
                prompt += f"{i}. {a.description}\n"
            prompt += "\n"

        if include_blame and analysis_result.author_stats:
            prompt += "## 作者活动统计\n"
            for author_id, stats in list(analysis_result.author_stats.items())[:5]:
                prompt += f"- {stats.author_name}: {stats.total_modifications}次修改, 净增{stats.net_lines}行\n"
            prompt += "\n"

        prompt += """请生成一份完整的审计叙事报告，包含：
1. 审计背景和目的
2. 审计范围的总体描述
3. 主要发现的详细分析（按异常类型分组）
4. 对每位涉及异常的作者的点评
5. 审计结论和建议

报告应该专业、客观、逻辑清晰，适合提交给质控科或医务管理部门。"""
        return prompt

    def _build_blame_narrative_prompt(self, author_stats: Dict[str, AuthorStats]) -> str:
        """构建作者归因报告提示词"""
        total_authors = len(author_stats)
        total_modifications = sum(s.total_modifications for s in author_stats.values())

        prompt = f"""请为以下作者活动统计数据生成一份分析报告：

## 基本统计
- 涉及作者总数：{total_authors}
- 总修改次数：{total_modifications}

## 作者详细统计
"""
        for author_id, stats in author_stats.items():
            prompt += f"""
### {stats.author_name} (ID: {stats.author_id})
- 总修改次数：{stats.total_modifications}
- 新增行数：{stats.total_lines_added}
- 删除行数：{stats.total_lines_removed}
- 净增行数：{stats.net_lines}
- 最后活动时间：{stats.last_activity.strftime('%Y-%m-%d %H:%M') if stats.last_activity else '未知'}
"""
        prompt += """
请生成一份作者活动分析报告，包含：
1. 总体活动概况
2. 高频修改作者的特别说明
3. 异常修改模式作者的点评
4. 作者间的协作情况分析
"""
        return prompt

    def _generate_mock_summary(self, analysis_result: AnalysisResult, error: Optional[str] = None) -> str:
        """生成模拟的分析摘要（当LLM不可用时）"""
        total_versions = len(analysis_result.versions)
        total_anomalies = len(analysis_result.anomalies)
        critical_count = sum(1 for a in analysis_result.anomalies if a.severity == AnomalySeverity.CRITICAL)
        warning_count = sum(1 for a in analysis_result.anomalies if a.severity == AnomalySeverity.WARNING)
        anomaly_by_type = analysis_result.get_anomaly_count_by_type()

        unique_patients = len(set(v.patient_id for v in analysis_result.versions))
        unique_records = len(set(v.record_id for v in analysis_result.versions))
        unique_authors = len(set(v.author_id for v in analysis_result.versions))

        summary_lines = [
            "## 病历版本审计分析摘要",
            "",
            "**注意**: 此摘要由模板生成。要获取更准确的分析，请配置 OpenAI 或 Anthropic API 密钥。",
            ""
        ]

        if error:
            summary_lines.append(f"*（LLM调用失败: {error}）*\n")

        summary_lines.extend([
            "### 审计概览",
            f"- 审计版本总数：**{total_versions}**",
            f"- 涉及患者数：{unique_patients}",
            f"- 涉及病历数：{unique_records}",
            f"- 涉及作者数：{unique_authors}",
            "",
            "### 异常统计",
            f"- 异常总数：**{total_anomalies}**",
            f"- 严重异常(CRITICAL)：{critical_count}",
            f"- 警告异常(WARNING)：{warning_count}",
            "",
            "### 异常类型分布",
        ])

        if anomaly_by_type:
            type_names = {
                "time_reversal": "时间倒流",
                "rush_modification": "突击补写",
                "copy_paste": "大量复制",
                "off_hours": "非工作时间修改",
                "content_replacement": "内容替换",
            }
            for atype, count in anomaly_by_type.items():
                type_name = type_names.get(atype, atype)
                summary_lines.append(f"- {type_name}：{count}例")
        else:
            summary_lines.append("*未检测到异常*")

        summary_lines.extend([
            "",
            "### 整体结论",
        ])

        if critical_count > 0:
            summary_lines.append(f"本次审计发现 **{critical_count}** 例严重异常，需要立即关注和处理。")
        elif warning_count > 0:
            summary_lines.append(f"本次审计发现 **{warning_count}** 例警告级别异常，建议进一步核查。")
        else:
            summary_lines.append("本次审计未发现明显异常，病历版本修改记录基本正常。")

        if total_anomalies > 0:
            summary_lines.extend([
                "",
                "### 主要问题",
                self._summarize_main_issues(analysis_result.anomalies)
            ])

        return "\n".join(summary_lines)

    def _summarize_main_issues(self, anomalies: List[Anomaly]) -> str:
        """总结主要问题"""
        issues = []
        for anomaly in anomalies[:3]:
            issues.append(f"- {anomaly.description}")
        return "\n".join(issues) if issues else "无明显异常"

    def _generate_mock_anomaly_explanation(
        self,
        anomaly: Anomaly,
        error: Optional[str] = None
    ) -> str:
        """生成模拟的异常解释（当LLM不可用时）"""
        anomaly_type_names = {
            AnomalyType.TIME_REVERSAL: "时间倒流异常",
            AnomalyType.RUSH_MODIFICATION: "突击补写异常",
            AnomalyType.COPY_PASTE: "大量复制异常",
            AnomalyType.OFF_HOURS: "非工作时间修改异常",
            AnomalyType.CONTENT_REPLACEMENT: "内容替换异常",
        }
        type_name = anomaly_type_names.get(anomaly.anomaly_type, anomaly.anomaly_type.value)
        severity_name = "严重" if anomaly.severity == AnomalySeverity.CRITICAL else "警告"

        lines = [
            f"## {type_name} - 异常解释",
            "",
            f"**严重程度**: {severity_name}",
            f"**涉及版本**: {', '.join(anomaly.version_ids)}",
            "",
            "**注意**: 此解释由模板生成。要获取更准确的分析，请配置 OpenAI 或 Anthropic API 密钥。",
        ]

        if error:
            lines.append(f"*（LLM调用失败: {error}）*")
            lines.append("")

        lines.extend([
            "",
            "### 异常含义",
            self._explain_anomaly_meaning(anomaly),
            "",
            "### 可能原因",
            self._explain_possible_causes(anomaly),
            "",
            "### 质控意义",
            self._explain_quality_significance(anomaly),
        ])

        return "\n".join(lines)

    def _explain_anomaly_meaning(self, anomaly: Anomaly) -> str:
        """解释异常含义"""
        explanations = {
            AnomalyType.TIME_REVERSAL: "该异常表示病历版本的创建时间早于其前一个版本的时间，这违反了病历书写的时间逻辑。在正常的医疗流程中，病历的每个后续版本都应该比前一个版本更新。",
            AnomalyType.RUSH_MODIFICATION: "该异常表示在短时间内发生了大量的病历修改。在正常情况下，医疗人员应该有足够的时间来完成病历的书写和修改，短时间内的大量修改可能表明存在补写或代写的情况。",
            AnomalyType.COPY_PASTE: "该异常表示检测到多个连续版本的内容高度相似。高度相似的内容可能表明存在复制粘贴行为，这在病历书写中是不规范的。",
            AnomalyType.OFF_HOURS: "该异常表示在非工作时间（如深夜或凌晨）进行了病历修改。非工作时间的修改需要特别关注，因为正常的医疗活动通常在工作时间进行。",
            AnomalyType.CONTENT_REPLACEMENT: "该异常表示检测到大规模的内容替换操作。这种情况可能表明原始病历内容被替换，需要进一步核实原因。",
        }
        return explanations.get(anomaly.anomaly_type, "这是一种需要关注的异常模式。")

    def _explain_possible_causes(self, anomaly: Anomaly) -> str:
        """解释可能原因"""
        causes = {
            AnomalyType.TIME_REVERSAL: "1. 系统时间设置错误\n2. 手工修改了病历的时间戳\n3. 数据导入时的时间转换错误",
            AnomalyType.RUSH_MODIFICATION: "1. 突击补写病历\n2. 代写病历\n3. 批量复制历史病历",
            AnomalyType.COPY_PASTE: "1. 直接复制历史病历内容\n2. 使用模板快速生成病历\n3. 批量修改相似内容",
            AnomalyType.OFF_HOURS: "1. 值班人员补写病历\n2. 系统自动备份导致的修改时间\n3. 特殊情况下的人工干预",
            AnomalyType.CONTENT_REPLACEMENT: "1. 病历内容被大面积修改\n2. 系统迁移导致的数据转换问题\n3. 人工替换病历内容",
        }
        return causes.get(anomaly.anomaly_type, "可能存在多种原因，需要进一步调查。")

    def _explain_quality_significance(self, anomaly: Anomaly) -> str:
        """解释质控意义"""
        significance = {
            AnomalyType.TIME_REVERSAL: "时间倒流可能表明病历的真实书写时间与系统记录不符，这在等级评审和飞行检查中是严重扣分项。",
            AnomalyType.RUSH_MODIFICATION: "突击补写违反了病历书写的及时性原则，可能导致病历内容与实际诊疗过程不符。",
            AnomalyType.COPY_PASTE: "复制粘贴可能导致病历内容不真实，不能准确反映患者的实际情况，影响医疗质量。",
            AnomalyType.OFF_HOURS: "非工作时间的修改需要特别关注是否属于正常加班补写，还是存在其他问题。",
            AnomalyType.CONTENT_REPLACEMENT: "大规模内容替换需要核实是否符合规范，原始病历内容是否被不当修改。",
        }
        return significance.get(anomaly.anomaly_type, "该异常模式需要引起质控人员的注意。")

    def _generate_mock_audit_narrative(
        self,
        analysis_result: AnalysisResult,
        include_graph: bool = True,
        include_blame: bool = True,
        error: Optional[str] = None
    ) -> str:
        """生成模拟的审计叙事报告（当LLM不可用时）"""
        total_versions = len(analysis_result.versions)
        total_anomalies = len(analysis_result.anomalies)
        critical_anomalies = [a for a in analysis_result.anomalies if a.severity == AnomalySeverity.CRITICAL]

        unique_patients = len(set(v.patient_id for v in analysis_result.versions))
        unique_records = len(set(v.record_id for v in analysis_result.versions))
        unique_authors = len(set(v.author_id for v in analysis_result.versions))

        lines = [
            "# 病历版本审计叙事报告",
            "",
            f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "**注意**: 此报告由模板生成。要获取更准确的分析，请配置 OpenAI 或 Anthropic API 密钥。",
        ]

        if error:
            lines.append(f"*（LLM调用失败: {error}）*")
            lines.append("")

        lines.extend([
            "",
            "## 一、审计背景与目的",
            "",
            f"本报告针对{unique_patients}位患者的{unique_records}份病历进行了版本控制审计，",
            f"共分析了{total_versions}个病历版本，旨在发现病历修改过程中的异常模式，",
            "为质控科提供时间维度合规性审计依据。",
            "",
            "## 二、审计范围概述",
            "",
            f"- 审计患者数：{unique_patients}",
            f"- 审计病历数：{unique_records}",
            f"- 审计版本数：{total_versions}",
            f"- 涉及作者数：{unique_authors}",
            "",
            "## 三、主要发现",
            "",
            f"本次审计共发现 **{total_anomalies}** 处异常，其中：",
            f"- 严重异常(CRITICAL)：{len(critical_anomalies)} 例",
            f"- 警告异常(WARNING)：{total_anomalies - len(critical_anomalies)} 例",
            "",
        ])

        if critical_anomalies:
            lines.append("### 3.1 严重异常详情")
            lines.append("")
            for i, anomaly in enumerate(critical_anomalies[:5], 1):
                lines.append(f"**异常 {i}**: {anomaly.description}")
                if anomaly.timestamp:
                    lines.append(f"- 发现时间：{anomaly.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
                lines.append(f"- 涉及版本：{', '.join(anomaly.version_ids)}")
                lines.append("")

        time_anomalies = [a for a in analysis_result.anomalies
                         if a.anomaly_type == AnomalyType.TIME_REVERSAL]
        rush_anomalies = [a for a in analysis_result.anomalies
                         if a.anomaly_type == AnomalyType.RUSH_MODIFICATION]
        off_hours_anomalies = [a for a in analysis_result.anomalies
                              if a.anomaly_type == AnomalyType.OFF_HOURS]
        copy_anomalies = [a for a in analysis_result.anomalies
                         if a.anomaly_type == AnomalyType.COPY_PASTE]

        if time_anomalies:
            lines.extend([
                "### 3.2 时间倒流异常",
                "",
                f"检测到 **{len(time_anomalies)}** 例时间倒流异常，这违反了病历书写的时间逻辑。",
                "时间倒流可能表明：",
                "1. 病历的真实书写时间与系统记录不符",
                "2. 存在事后修改时间戳的行为",
                "3. 在等级评审和飞行检查中是严重扣分项",
                "",
            ])

        if rush_anomalies:
            lines.extend([
                "### 3.3 突击补写异常",
                "",
                f"检测到 **{len(rush_anomalies)}** 例突击补写异常，短时间内发生了大量修改。",
                "这种情况可能表明：",
                "1. 存在突击补写病历的情况",
                "2. 存在代写病历的嫌疑",
                "3. 违反了病历书写的及时性原则",
                "",
            ])

        if off_hours_anomalies:
            lines.extend([
                "### 3.4 非工作时间修改异常",
                "",
                f"检测到 **{len(off_hours_anomalies)}** 例非工作时间修改异常。",
                "建议核实这些修改是否属于正常加班补写，还是存在其他问题。",
                "",
            ])

        if copy_anomalies:
            lines.extend([
                "### 3.5 大量复制异常",
                "",
                f"检测到 **{len(copy_anomalies)}** 例大量复制异常。",
                "复制粘贴可能导致病历内容不真实，不能准确反映患者的实际情况。",
                "",
            ])

        if include_blame and analysis_result.author_stats:
            lines.extend([
                "## 四、作者活动分析",
                "",
                f"本次审计涉及 **{len(analysis_result.author_stats)}** 位作者：",
                "",
            ])
            sorted_authors = sorted(
                analysis_result.author_stats.values(),
                key=lambda x: x.total_modifications,
                reverse=True
            )
            for stats in sorted_authors[:5]:
                lines.append(f"### 4.1 {stats.author_name}")
                lines.append(f"- 修改次数：{stats.total_modifications}")
                lines.append(f"- 新增行数：{stats.total_lines_added}")
                lines.append(f"- 删除行数：{stats.total_lines_removed}")
                lines.append(f"- 净增行数：{stats.net_lines}")
                if stats.last_activity:
                    lines.append(f"- 最后活动：{stats.last_activity.strftime('%Y-%m-%d %H:%M')}")
                lines.append("")

        lines.extend([
            "## 五、审计结论与建议",
            "",
        ])

        if len(critical_anomalies) > 0:
            lines.extend([
                f"本次审计发现 **{len(critical_anomalies)}** 例严重异常，需要立即关注和处理。",
                "",
                "建议措施：",
                "1. 对严重异常涉及的病历进行人工复核",
                "2. 核实相关作者的解释和说明",
                "3. 建立病历书写的时间管理机制",
                "4. 加强病历质控的日常巡查",
            ])
        elif total_anomalies > 0:
            lines.extend([
                f"本次审计发现 **{total_anomalies}** 例警告级别异常，建议进一步核查。",
                "",
                "建议措施：",
                "1. 对异常病历进行抽查复核",
                "2. 加强对高风险作者的监督",
                "3. 完善病历书写规范培训",
            ])
        else:
            lines.append("本次审计未发现明显异常，病历版本修改记录基本正常。")

        return "\n".join(lines)

    def _generate_mock_blame_narrative(
        self,
        author_stats: Dict[str, AuthorStats],
        error: Optional[str] = None
    ) -> str:
        """生成模拟的作者归因报告（当LLM不可用时）"""
        total_authors = len(author_stats)
        total_modifications = sum(s.total_modifications for s in author_stats.values())

        lines = [
            "# 作者活动分析报告",
            "",
            f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "**注意**: 此报告由模板生成。要获取更准确的分析，请配置 OpenAI 或 Anthropic API 密钥。",
        ]

        if error:
            lines.append(f"*（LLM调用失败: {error}）*")
            lines.append("")

        lines.extend([
            "",
            "## 一、总体概况",
            "",
            f"- 涉及作者总数：{total_authors}",
            f"- 总修改次数：{total_modifications}",
            "",
            "## 二作者活动详情",
            "",
        ])

        sorted_authors = sorted(
            author_stats.values(),
            key=lambda x: x.total_modifications,
            reverse=True
        )

        for i, stats in enumerate(sorted_authors, 1):
            lines.extend([
                f"### {i}. {stats.author_name}",
                f"- 作者ID：{stats.author_id}",
                f"- 总修改次数：{stats.total_modifications}",
                f"- 新增行数：{stats.total_lines_added}",
                f"- 删除行数：{stats.total_lines_removed}",
                f"- 净增行数：{stats.net_lines}",
                f"- 最后活动时间：{stats.last_activity.strftime('%Y-%m-%d %H:%M') if stats.last_activity else '未知'}",
                "",
            ])

        lines.extend([
            "## 三、活跃度分析",
            "",
        ])

        if sorted_authors:
            most_active = sorted_authors[0]
            least_active = sorted_authors[-1]
            lines.extend([
                f"- 最活跃作者：{most_active.author_name}（{most_active.total_modifications}次修改）",
                f"- 最少活跃作者：{least_active.author_name}（{least_active.total_modifications}次修改）",
                f"- 平均修改次数：{total_modifications / total_authors:.1f}次",
            ])

        return "\n".join(lines)


def create_llm_reporter(
    provider: str = "openai",
    api_key: Optional[str] = None,
    model: Optional[str] = None
) -> LLMReporter:
    """
    创建LLM报告生成器的便捷函数

    Args:
        provider: API提供商 ("openai" 或 "anthropic")
        api_key: API密钥，如果为None则从环境变量读取
        model: 模型名称

    Returns:
        LLMReporter实例
    """
    return LLMReporter(
        api_provider=provider,
        api_key=api_key,
        model=model
    )
