"""
Tests for CSV Loader
病历版本CSV加载器的单元测试
"""

import csv
import tempfile
import pytest
from pathlib import Path
from datetime import datetime

from src.loaders.csv_loader import CSVLoader, CSVLoaderError
from src.models import VersionRecord


class TestCSVLoader:
    """CSV加载器测试类"""

    def setup_method(self):
        """每个测试方法前的setup"""
        self.loader = CSVLoader()

    def _create_temp_csv(self, content: str) -> str:
        """创建临时CSV文件并返回路径"""
        fd, path = tempfile.mkstemp(suffix='.csv', text=True)
        with open(fd, 'w', encoding='utf-8', newline='') as f:
            f.write(content)
        return path

    def test_load_simple_csv(self):
        """测试加载简单CSV文件"""
        csv_content = """patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot,parent_version_id
P001,R001,V001,2024-01-01 10:00:00,A001,张三,首次病历记录,
P001,R001,V002,2024-01-01 11:00:00,A001,张三,修改后的病历记录,V001
P001,R001,V003,2024-01-01 12:00:00,A002,李四,再次修改,V002"""

        path = self._create_temp_csv(csv_content)
        try:
            versions = self.loader.load(path)
            assert len(versions) == 3
            assert versions[0].patient_id == "P001"
            assert versions[0].version_id == "V001"
            assert versions[0].author_name == "张三"
            assert versions[1].parent_version_id == "V001"
        finally:
            Path(path).unlink()

    def test_load_csv_without_parent(self):
        """测试加载没有parent_version_id的CSV"""
        csv_content = """patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot
P001,R001,V001,2024-01-01 10:00:00,A001,张三,病历内容"""

        path = self._create_temp_csv(csv_content)
        try:
            versions = self.loader.load(path)
            assert len(versions) == 1
            assert versions[0].parent_version_id is None
        finally:
            Path(path).unlink()

    def test_parse_timestamp_formats(self):
        """测试多种时间戳格式解析"""
        test_cases = [
            ("2024-01-01 10:00:00", datetime(2024, 1, 1, 10, 0, 0)),
            ("2024-01-01T10:00:00", datetime(2024, 1, 1, 10, 0, 0)),
            ("2024-01-01T10:00:00Z", datetime(2024, 1, 1, 10, 0, 0)),
            ("2024-01-01", datetime(2024, 1, 1, 0, 0, 0)),
            ("2024/01/01 10:00:00", datetime(2024, 1, 1, 10, 0, 0)),
            ("2024-01-01 10:00:00.123", datetime(2024, 1, 1, 10, 0, 0, 123000)),
        ]

        for ts_str, expected in test_cases:
            result = self.loader.parse_timestamp(ts_str)
            assert result == expected, f"Failed for {ts_str}"

    def test_parse_timestamp_invalid(self):
        """测试无效时间戳解析"""
        with pytest.raises(CSVLoaderError):
            self.loader.parse_timestamp("")
        with pytest.raises(CSVLoaderError):
            self.loader.parse_timestamp("not-a-date")
        with pytest.raises(CSVLoaderError):
            self.loader.parse_timestamp(None)

    def test_load_nonexistent_file(self):
        """测试加载不存在的文件"""
        with pytest.raises(CSVLoaderError) as exc_info:
            self.loader.load("/nonexistent/path/file.csv")
        assert "文件不存在" in str(exc_info.value)

    def test_load_non_csv_file(self):
        """测试加载非CSV文件"""
        fd, path = tempfile.mkstemp(suffix='.txt')
        try:
            with open(fd, 'w') as f:
                f.write("not csv content")
            with pytest.raises(CSVLoaderError) as exc_info:
                self.loader.load(path)
            assert "不是CSV格式" in str(exc_info.value)
        finally:
            Path(path).unlink()

    def test_load_missing_required_columns(self):
        """测试加载缺少必需列的CSV"""
        csv_content = """patient_id,record_id,version_id
P001,R001,V001"""

        path = self._create_temp_csv(csv_content)
        try:
            with pytest.raises(CSVLoaderError) as exc_info:
                self.loader.load(path)
            assert "缺少必需列" in str(exc_info.value)
        finally:
            Path(path).unlink()

    def test_load_from_string(self):
        """测试从字符串加载CSV"""
        csv_content = """patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot
P001,R001,V001,2024-01-01 10:00:00,A001,张三,病历内容"""

        versions = self.loader.load_from_string(csv_content)
        assert len(versions) == 1
        assert versions[0].patient_id == "P001"

    def test_load_with_whitespace(self):
        """测试加载带空白字符的CSV"""
        csv_content = """patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot
  P001  ,  R001  ,  V001  ,  2024-01-01 10:00:00  ,  A001  ,  张三  ,  病历内容  """

        path = self._create_temp_csv(csv_content)
        try:
            versions = self.loader.load(path)
            assert len(versions) == 1
            assert versions[0].patient_id == "P001"
            assert versions[0].record_id == "R001"
            assert versions[0].author_name == "张三"
        finally:
            Path(path).unlink()

    def test_load_empty_content(self):
        """测试加载空内容"""
        with pytest.raises(CSVLoaderError):
            self.loader.load_from_string("")

    def test_load_with_different_delimiters(self):
        """测试加载不同分隔符的CSV"""
        csv_content = """patient_id;record_id;version_id;timestamp;author_id;author_name;content_snapshot
P001;R001;V001;2024-01-01 10:00:00;A001;张三;病历内容"""

        fd, path = tempfile.mkstemp(suffix='.csv')
        try:
            with open(fd, 'w', encoding='utf-8', newline='') as f:
                f.write(csv_content)
            # 应该能自动检测分号作为分隔符
            versions = self.loader.load(path)
            assert len(versions) == 1
        finally:
            Path(path).unlink()

    def test_parse_row_missing_fields(self):
        """测试解析缺少字段的行"""
        row = {'patient_id': 'P001', 'record_id': 'R001'}
        with pytest.raises(CSVLoaderError) as exc_info:
            self.loader._parse_row(row, 1)
        assert "缺少必填字段" in str(exc_info.value)

    def test_content_with_multiline(self):
        """测试包含多行内容的病历"""
        csv_content = """patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot
P001,R001,V001,"2024-01-01 10:00:00",A001,张三,"第一行
第二行
第三行"
P001,R001,V002,2024-01-01 11:00:00,A001,张三,修改后"""

        path = self._create_temp_csv(csv_content)
        try:
            versions = self.loader.load(path)
            assert len(versions) == 2
            assert "\n" in versions[0].content_snapshot
        finally:
            Path(path).unlink()

    def test_version_record_types(self):
        """测试VersionRecord的类型转换"""
        csv_content = """patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot
P001,R001,V001,2024-01-01 10:00:00,A001,张三,病历内容"""

        path = self._create_temp_csv(csv_content)
        try:
            versions = self.loader.load(path)
            assert isinstance(versions[0], VersionRecord)
            assert isinstance(versions[0].timestamp, datetime)
        finally:
            Path(path).unlink()
