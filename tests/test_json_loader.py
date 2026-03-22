"""
Tests for JSON Loader
病历版本JSON加载器的单元测试
"""

import json
import tempfile
import pytest
from pathlib import Path
from datetime import datetime

from src.loaders.json_loader import JSONLoader, JSONLoaderError
from src.models import VersionRecord


class TestJSONLoader:
    """JSON加载器测试类"""

    def setup_method(self):
        """每个测试方法前的setup"""
        self.loader = JSONLoader()

    def _create_temp_json(self, content: str) -> str:
        """创建临时JSON文件并返回路径"""
        fd, path = tempfile.mkstemp(suffix='.json', text=True)
        with open(fd, 'w', encoding='utf-8') as f:
            f.write(content)
        return path

    def test_load_simple_flat_json(self):
        """测试加载简单扁平JSON文件"""
        json_content = json.dumps([
            {
                "patient_id": "P001",
                "record_id": "R001",
                "version_id": "V001",
                "timestamp": "2024-01-01 10:00:00",
                "author_id": "A001",
                "author_name": "张三",
                "content_snapshot": "首次病历记录"
            },
            {
                "patient_id": "P001",
                "record_id": "R001",
                "version_id": "V002",
                "timestamp": "2024-01-01 11:00:00",
                "author_id": "A001",
                "author_name": "张三",
                "content_snapshot": "修改后的病历记录",
                "parent_version_id": "V001"
            }
        ])

        path = self._create_temp_json(json_content)
        try:
            versions = self.loader.load(path)
            assert len(versions) == 2
            assert versions[0].patient_id == "P001"
            assert versions[0].version_id == "V001"
            assert versions[0].author_name == "张三"
            assert versions[1].parent_version_id == "V001"
        finally:
            Path(path).unlink()

    def test_load_nested_json_versions_key(self):
        """测试加载嵌套在versions键下的JSON"""
        json_content = json.dumps({
            "versions": [
                {
                    "patient_id": "P001",
                    "record_id": "R001",
                    "version_id": "V001",
                    "timestamp": "2024-01-01 10:00:00",
                    "author_id": "A001",
                    "author_name": "张三",
                    "content_snapshot": "病历内容"
                }
            ]
        })

        path = self._create_temp_json(json_content)
        try:
            versions = self.loader.load(path)
            assert len(versions) == 1
            assert versions[0].patient_id == "P001"
        finally:
            Path(path).unlink()

    def test_load_nested_json_data_key(self):
        """测试加载嵌套在data键下的JSON"""
        json_content = json.dumps({
            "data": {
                "versions": [
                    {
                        "patient_id": "P002",
                        "record_id": "R002",
                        "version_id": "V001",
                        "timestamp": "2024-01-02 10:00:00",
                        "author_id": "A002",
                        "author_name": "李四",
                        "content_snapshot": "病历内容"
                    }
                ]
            }
        })

        path = self._create_temp_json(json_content)
        try:
            versions = self.loader.load(path)
            assert len(versions) == 1
            assert versions[0].patient_id == "P002"
        finally:
            Path(path).unlink()

    def test_load_camel_case_fields(self):
        """测试加载驼峰命名字段的JSON"""
        json_content = json.dumps([
            {
                "patientId": "P001",
                "recordId": "R001",
                "versionId": "V001",
                "timestamp": "2024-01-01 10:00:00",
                "authorId": "A001",
                "authorName": "张三",
                "contentSnapshot": "病历内容"
            }
        ])

        path = self._create_temp_json(json_content)
        try:
            versions = self.loader.load(path)
            assert len(versions) == 1
            assert versions[0].patient_id == "P001"
            assert versions[0].author_name == "张三"
        finally:
            Path(path).unlink()

    def test_load_without_parent(self):
        """测试加载没有parent_version_id的JSON"""
        json_content = json.dumps([
            {
                "patient_id": "P001",
                "record_id": "R001",
                "version_id": "V001",
                "timestamp": "2024-01-01 10:00:00",
                "author_id": "A001",
                "author_name": "张三",
                "content_snapshot": "病历内容"
            }
        ])

        path = self._create_temp_json(json_content)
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
        with pytest.raises(JSONLoaderError):
            self.loader.parse_timestamp("")
        with pytest.raises(JSONLoaderError):
            self.loader.parse_timestamp("not-a-date")
        with pytest.raises(JSONLoaderError):
            self.loader.parse_timestamp(None)

    def test_load_nonexistent_file(self):
        """测试加载不存在的文件"""
        with pytest.raises(JSONLoaderError) as exc_info:
            self.loader.load("/nonexistent/path/file.json")
        assert "文件不存在" in str(exc_info.value)

    def test_load_non_json_file(self):
        """测试加载非JSON文件"""
        fd, path = tempfile.mkstemp(suffix='.txt')
        try:
            with open(fd, 'w') as f:
                f.write("not json content")
            with pytest.raises(JSONLoaderError) as exc_info:
                self.loader.load(path)
            assert "不是JSON格式" in str(exc_info.value)
        finally:
            Path(path).unlink()

    def test_load_invalid_json(self):
        """测试加载无效JSON"""
        fd, path = tempfile.mkstemp(suffix='.json')
        try:
            with open(fd, 'w') as f:
                f.write("{ invalid json }")
            with pytest.raises(JSONLoaderError) as exc_info:
                self.loader.load(path)
            assert "JSON格式错误" in str(exc_info.value)
        finally:
            Path(path).unlink()

    def test_load_missing_required_fields(self):
        """测试加载缺少必需字段的JSON"""
        json_content = json.dumps([
            {
                "patient_id": "P001",
                "record_id": "R001"
                # 缺少其他必需字段
            }
        ])

        path = self._create_temp_json(json_content)
        try:
            versions = self.loader.load(path)
            # 应该跳过无效记录但不抛出异常
            assert len(versions) == 0
        finally:
            Path(path).unlink()

    def test_load_from_string(self):
        """测试从字符串加载JSON"""
        json_content = json.dumps([
            {
                "patient_id": "P001",
                "record_id": "R001",
                "version_id": "V001",
                "timestamp": "2024-01-01 10:00:00",
                "author_id": "A001",
                "author_name": "张三",
                "content_snapshot": "病历内容"
            }
        ])

        versions = self.loader.load_from_string(json_content)
        assert len(versions) == 1
        assert versions[0].patient_id == "P001"

    def test_load_records_key(self):
        """测试从records键加载JSON"""
        json_content = json.dumps({
            "records": [
                {
                    "patient_id": "P001",
                    "record_id": "R001",
                    "version_id": "V001",
                    "timestamp": "2024-01-01 10:00:00",
                    "author_id": "A001",
                    "author_name": "张三",
                    "content_snapshot": "病历内容"
                }
            ]
        })

        path = self._create_temp_json(json_content)
        try:
            versions = self.loader.load(path)
            assert len(versions) == 1
            assert versions[0].patient_id == "P001"
        finally:
            Path(path).unlink()

    def test_load_items_key(self):
        """测试从items键加载JSON"""
        json_content = json.dumps({
            "items": [
                {
                    "patient_id": "P001",
                    "record_id": "R001",
                    "version_id": "V001",
                    "timestamp": "2024-01-01 10:00:00",
                    "author_id": "A001",
                    "author_name": "张三",
                    "content_snapshot": "病历内容"
                }
            ]
        })

        path = self._create_temp_json(json_content)
        try:
            versions = self.loader.load(path)
            assert len(versions) == 1
        finally:
            Path(path).unlink()

    def test_load_jsonl_file(self):
        """测试加载JSONL文件"""
        fd, path = tempfile.mkstemp(suffix='.jsonl')
        try:
            with open(fd, 'w', encoding='utf-8') as f:
                f.write('{"patient_id": "P001", "record_id": "R001", "version_id": "V001", "timestamp": "2024-01-01 10:00:00", "author_id": "A001", "author_name": "张三", "content_snapshot": "内容1"}\n')
                f.write('{"patient_id": "P001", "record_id": "R001", "version_id": "V002", "timestamp": "2024-01-01 11:00:00", "author_id": "A001", "author_name": "张三", "content_snapshot": "内容2"}\n')
            versions = self.loader.load_jsonl(path)
            assert len(versions) == 2
        finally:
            Path(path).unlink()

    def test_parse_record_invalid_type(self):
        """测试解析非字典记录"""
        record = "not a dict"
        with pytest.raises(JSONLoaderError) as exc_info:
            self.loader._parse_record(record, 0)
        assert "期望字典类型" in str(exc_info.value)

    def test_version_record_types(self):
        """测试VersionRecord的类型转换"""
        json_content = json.dumps([
            {
                "patient_id": "P001",
                "record_id": "R001",
                "version_id": "V001",
                "timestamp": "2024-01-01 10:00:00",
                "author_id": "A001",
                "author_name": "张三",
                "content_snapshot": "病历内容"
            }
        ])

        path = self._create_temp_json(json_content)
        try:
            versions = self.loader.load(path)
            assert isinstance(versions[0], VersionRecord)
            assert isinstance(versions[0].timestamp, datetime)
        finally:
            Path(path).unlink()

    def test_normalize_record_aliases(self):
        """测试字段别名规范化"""
        record = {
            "patientId": "P001",
            "recordId": "R001",
            "versionId": "V001",
            "created_at": "2024-01-01 10:00:00",
            "author": "张三",
            "body": "病历内容"
        }
        normalized = self.loader._normalize_record(record)
        assert normalized['patient_id'] == "P001"
        assert normalized['record_id'] == "R001"
        assert normalized['timestamp'] == "2024-01-01 10:00:00"
        assert normalized['author_name'] == "张三"
        assert normalized['content_snapshot'] == "病历内容"