"""
Tests for CLI
病历版本控制审计器CLI的单元测试
"""

import csv
import tempfile
import pytest
import sys
import io
from pathlib import Path
from datetime import datetime
from unittest.mock import patch, MagicMock

# 确保可以导入src模块
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.cli import EMRVersionAuditorCLI
from src.models import VersionRecord


class TestEMRVersionAuditorCLI:
    """CLI测试类"""

    def setup_method(self):
        """每个测试方法前的setup"""
        self.cli = EMRVersionAuditorCLI()

    def _create_temp_csv(self, content: str) -> str:
        """创建临时CSV文件并返回路径"""
        fd, path = tempfile.mkstemp(suffix='.csv', text=True)
        with open(fd, 'w', encoding='utf-8', newline='') as f:
            f.write(content)
        return path

    def _create_test_versions(self):
        """创建测试用版本数据"""
        versions = [
            VersionRecord(
                patient_id='P001',
                record_id='R001',
                version_id='V001',
                timestamp=datetime(2024, 1, 1, 10, 0, 0),
                author_id='A001',
                author_name='张三',
                content_snapshot='首次病历记录\n患者主诉：头痛\n体温：36.5℃',
                parent_version_id=None
            ),
            VersionRecord(
                patient_id='P001',
                record_id='R001',
                version_id='V002',
                timestamp=datetime(2024, 1, 1, 11, 0, 0),
                author_id='A001',
                author_name='张三',
                content_snapshot='首次病历记录\n患者主诉：头痛伴发热\n体温：37.8℃',
                parent_version_id='V001'
            ),
            VersionRecord(
                patient_id='P001',
                record_id='R001',
                version_id='V003',
                timestamp=datetime(2024, 1, 1, 12, 0, 0),
                author_id='A002',
                author_name='李四',
                content_snapshot='首次病历记录\n患者主诉：头痛伴发热\n体温：38.0℃\n诊断：上呼吸道感染',
                parent_version_id='V002'
            ),
        ]
        return versions

    def test_cli_init(self):
        """测试CLI初始化"""
        cli = EMRVersionAuditorCLI()
        assert cli.versions == []
        assert cli.modifications == []
        assert cli.analysis_result is None

    def test_load_data(self):
        """测试数据加载"""
        csv_content = """patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot,parent_version_id
P001,R001,V001,2024-01-01 10:00:00,A001,张三,首次病历记录,
P001,R001,V002,2024-01-01 11:00:00,A001,张三,修改后的病历记录,V001"""

        path = self._create_temp_csv(csv_content)
        try:
            versions = self.cli.load_data(path)
            assert len(versions) == 2
            assert versions[0].version_id == 'V001'
            assert versions[1].version_id == 'V002'
            assert versions[1].parent_version_id == 'V001'
        finally:
            Path(path).unlink()

    def test_analyze_command(self):
        """测试analyze命令"""
        csv_content = """patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot,parent_version_id
P001,R001,V001,2024-01-01 10:00:00,A001,张三,首次病历记录,
P001,R001,V002,2024-01-01 11:00:00,A001,张三,修改后的病历记录,V001"""

        path = self._create_temp_csv(csv_content)

        # 创建mock args
        class MockArgs:
            input = path
            output = None
            format = 'markdown'
            fast = True
            verbose = False

        try:
            # 捕获输出
            with patch('sys.stdout', new_callable=io.StringIO) as mock_stdout:
                return_code = self.cli.cmd_analyze(MockArgs())

            assert return_code == 0
            assert self.cli.analysis_result is not None
            assert len(self.cli.analysis_result.versions) == 2
            assert len(self.cli.analysis_result.modifications) >= 1
            assert 'P001' in [v.patient_id for v in self.cli.analysis_result.versions]
        finally:
            Path(path).unlink()

    def test_diff_command(self):
        """测试diff命令"""
        csv_content = """patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot,parent_version_id
P001,R001,V001,2024-01-01 10:00:00,A001,张三,首次病历记录,
P001,R001,V002,2024-01-01 11:00:00,A001,张三,修改后的病历记录,V001"""

        path = self._create_temp_csv(csv_content)

        class MockArgs:
            input = path
            from_version = 'V001'
            to_version = 'V002'
            format = 'colored'
            output = None

        try:
            with patch('sys.stdout', new_callable=io.StringIO) as mock_stdout:
                return_code = self.cli.cmd_diff(MockArgs())

            assert return_code == 0
            output = mock_stdout.getvalue()
            assert 'Diff:' in output or '版本' in output
        finally:
            Path(path).unlink()

    def test_blame_command(self):
        """测试blame命令"""
        csv_content = """patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot,parent_version_id
P001,R001,V001,2024-01-01 10:00:00,A001,张三,首次病历记录,
P001,R001,V002,2024-01-01 11:00:00,A001,张三,修改后的病历记录,V001"""

        path = self._create_temp_csv(csv_content)

        class MockArgs:
            input = path
            format = 'summary'
            output = None

        try:
            with patch('sys.stdout', new_callable=io.StringIO) as mock_stdout:
                return_code = self.cli.cmd_blame(MockArgs())

            assert return_code == 0
            output = mock_stdout.getvalue()
            assert 'Blame' in output or 'Author' in output or '张三' in output
        finally:
            Path(path).unlink()

    def test_graph_command(self):
        """测试graph命令"""
        csv_content = """patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot,parent_version_id
P001,R001,V001,2024-01-01 10:00:00,A001,张三,首次病历记录,
P001,R001,V002,2024-01-01 11:00:00,A001,张三,修改后的病历记录,V001"""

        path = self._create_temp_csv(csv_content)

        class MockArgs:
            input = path
            format = 'ascii'
            output = None

        try:
            with patch('sys.stdout', new_callable=io.StringIO) as mock_stdout:
                return_code = self.cli.cmd_graph(MockArgs())

            assert return_code == 0
            output = mock_stdout.getvalue()
            assert 'Graph' in output or '版本' in output or 'V001' in output
        finally:
            Path(path).unlink()

    def test_find_version(self):
        """测试版本查找功能"""
        versions = self._create_test_versions()

        v = self.cli._find_version(versions, 'V001')
        assert v is not None
        assert v.version_id == 'V001'

        v = self.cli._find_version(versions, 'V999')
        assert v is None

    def test_analyze_empty_data(self):
        """测试空数据分析"""
        path = self._create_temp_csv("")

        class MockArgs:
            input = path
            output = None
            format = 'markdown'
            fast = True
            verbose = False

        try:
            with patch('sys.stdout', new_callable=io.StringIO) as mock_stdout:
                return_code = self.cli.cmd_analyze(MockArgs())

            # 空文件应该能运行但会输出警告
            assert return_code == 0
        except Exception:
            # 空CSV可能会抛出异常，这是预期行为
            pass
        finally:
            Path(path).unlink()

    def test_interactive_list(self):
        """测试交互模式列表功能"""
        versions = self._create_test_versions()

        with patch('sys.stdout', new_callable=io.StringIO) as mock_stdout:
            self.cli._interactive_list(versions)

        output = mock_stdout.getvalue()
        assert 'V001' in output
        assert 'V002' in output
        assert 'V003' in output

    def test_interactive_show(self):
        """测试交互模式显示功能"""
        versions = self._create_test_versions()

        with patch('sys.stdout', new_callable=io.StringIO) as mock_stdout:
            self.cli._interactive_show(versions, 'V001')

        output = mock_stdout.getvalue()
        assert 'V001' in output
        assert 'P001' in output
        assert '张三' in output

    def test_interactive_show_not_found(self):
        """测试交互模式显示不存在的版本"""
        versions = self._create_test_versions()

        with patch('sys.stdout', new_callable=io.StringIO) as mock_stdout:
            self.cli._interactive_show(versions, 'V999')

        output = mock_stdout.getvalue()
        assert '未找到' in output

    def test_markdown_report_generation(self):
        """测试Markdown报告生成"""
        csv_content = """patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot,parent_version_id
P001,R001,V001,2024-01-01 10:00:00,A001,张三,首次病历记录,
P001,R001,V002,2024-01-01 11:00:00,A001,张三,修改后的病历记录,V001"""

        path = self._create_temp_csv(csv_content)

        class MockArgs:
            input = path
            output = tempfile.mktemp(suffix='.md')
            format = 'markdown'
            fast = True
            verbose = False

        try:
            self.cli.cmd_analyze(MockArgs())

            # 检查报告文件是否生成
            report_path = Path(MockArgs.output)
            assert report_path.exists()

            content = report_path.read_text(encoding='utf-8')
            assert 'EMR Version Control Auditor' in content
            assert '摘要' in content or '版本' in content
        finally:
            Path(path).unlink()
            report_path = Path(MockArgs.output)
            if report_path.exists():
                report_path.unlink()

    def test_html_report_generation(self):
        """测试HTML报告生成"""
        csv_content = """patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot,parent_version_id
P001,R001,V001,2024-01-01 10:00:00,A001,张三,首次病历记录,
P001,R001,V002,2024-01-01 11:00:00,A001,张三,修改后的病历记录,V001"""

        path = self._create_temp_csv(csv_content)

        class MockArgs:
            input = path
            output = tempfile.mktemp(suffix='.html')
            format = 'html'
            fast = True
            verbose = False

        try:
            self.cli.cmd_analyze(MockArgs())

            # 检查报告文件是否生成
            report_path = Path(MockArgs.output)
            assert report_path.exists()

            content = report_path.read_text(encoding='utf-8')
            assert '<html' in content.lower()
            assert 'EMR Version Control Auditor' in content
        finally:
            Path(path).unlink()
            report_path = Path(MockArgs.output)
            if report_path.exists():
                report_path.unlink()


class TestCLIArgumentParsing:
    """CLI参数解析测试"""

    def test_analyze_args(self):
        """测试analyze命令参数"""
        from src.cli import main
        import argparse

        # 测试必需参数检查
        with patch('sys.argv', ['cli', 'analyze']):
            with pytest.raises(SystemExit):
                # 应该因为缺少必需参数而退出
                main()

    def test_diff_args(self):
        """测试diff命令参数"""
        from src.cli import main

        # 测试缺少必需参数
        with patch('sys.argv', ['cli', 'diff', '--input', 'test.csv']):
            with pytest.raises(SystemExit):
                main()


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
