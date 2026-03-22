"""
Tests for Loader Factory
病历版本加载器工厂的单元测试
"""

import csv
import json
import tempfile
import pytest
from pathlib import Path

from src.loaders import LoaderFactory, LoaderFactoryError, CSVLoader, JSONLoader, ExcelLoader
from src.models import VersionRecord


class TestLoaderFactory:
    """加载器工厂测试类"""

    def setup_method(self):
        """每个测试方法前的setup"""
        pass

    def _create_temp_csv(self, content: str) -> str:
        """创建临时CSV文件并返回路径"""
        fd, path = tempfile.mkstemp(suffix='.csv', text=True)
        with open(fd, 'w', encoding='utf-8', newline='') as f:
            f.write(content)
        return path

    def _create_temp_json(self, content: str) -> str:
        """创建临时JSON文件并返回路径"""
        fd, path = tempfile.mkstemp(suffix='.json', text=True)
        with open(fd, 'w', encoding='utf-8') as f:
            f.write(content)
        return path

    def _create_temp_excel(self, data: list) -> str:
        """创建临时Excel文件并返回路径"""
        try:
            import openpyxl
        except ImportError:
            pytest.skip("openpyxl not installed")

        fd, path = tempfile.mkstemp(suffix='.xlsx')
        import os
        os.close(fd)  # 关闭文件描述符
        Path(path).unlink()  # 删除由mkstemp创建的空文件

        workbook = openpyxl.Workbook()
        worksheet = workbook.active

        # 写入表头
        headers = ['patient_id', 'record_id', 'version_id', 'timestamp',
                   'author_id', 'author_name', 'content_snapshot', 'parent_version_id']
        worksheet.append(headers)

        # 写入数据
        for row in data:
            worksheet.append(row)

        workbook.save(path)
        return path

    def test_get_loader_csv(self):
        """测试获取CSV加载器"""
        loader = LoaderFactory.get_loader("test.csv")
        assert isinstance(loader, CSVLoader)

    def test_get_loader_json(self):
        """测试获取JSON加载器"""
        loader = LoaderFactory.get_loader("test.json")
        assert isinstance(loader, JSONLoader)

    def test_get_loader_jsonl(self):
        """测试获取JSONL加载器"""
        loader = LoaderFactory.get_loader("test.jsonl")
        assert isinstance(loader, JSONLoader)

    def test_get_loader_xlsx(self):
        """测试获取Excel加载器"""
        loader = LoaderFactory.get_loader("test.xlsx")
        assert isinstance(loader, ExcelLoader)

    def test_get_loader_xls(self):
        """测试获取Excel加载器(xls格式)"""
        loader = LoaderFactory.get_loader("test.xls")
        assert isinstance(loader, ExcelLoader)

    def test_get_loader_unsupported(self):
        """测试不支持的文件格式"""
        with pytest.raises(LoaderFactoryError) as exc_info:
            LoaderFactory.get_loader("test.txt")
        assert "不支持的文件格式" in str(exc_info.value)

    def test_load_csv_file(self):
        """测试加载CSV文件"""
        csv_content = """patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot,parent_version_id
P001,R001,V001,2024-01-01 10:00:00,A001,张三,首次病历记录,
P001,R001,V002,2024-01-01 11:00:00,A001,张三,修改后的病历记录,V001"""

        path = self._create_temp_csv(csv_content)
        try:
            versions = LoaderFactory.load(path)
            assert len(versions) == 2
            assert versions[0].patient_id == "P001"
            assert versions[0].version_id == "V001"
        finally:
            Path(path).unlink()

    def test_load_json_file(self):
        """测试加载JSON文件"""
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
            versions = LoaderFactory.load(path)
            assert len(versions) == 2
            assert versions[0].patient_id == "P001"
            assert versions[0].version_id == "V001"
        finally:
            Path(path).unlink()

    def test_load_nonexistent_file(self):
        """测试加载不存在的文件"""
        with pytest.raises(LoaderFactoryError) as exc_info:
            LoaderFactory.load("/nonexistent/path.csv")
        assert "文件不存在" in str(exc_info.value)

    def test_load_directory(self):
        """测试加载目录中的所有文件"""
        # 创建临时目录
        temp_dir = tempfile.mkdtemp()
        csv_content = """patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot,parent_version_id
P001,R001,V001,2024-01-01 10:00:00,A001,张三,首次病历记录,
P001,R001,V002,2024-01-01 11:00:00,A001,张三,修改后的病历记录,V001"""

        csv_path1 = Path(temp_dir) / "file1.csv"
        csv_path2 = Path(temp_dir) / "file2.csv"

        with open(csv_path1, 'w', encoding='utf-8', newline='') as f:
            f.write(csv_content)
        with open(csv_path2, 'w', encoding='utf-8', newline='') as f:
            f.write(csv_content)

        try:
            versions = LoaderFactory.load_directory(temp_dir)
            assert len(versions) == 4  # 2 versions from each of 2 files
        finally:
            Path(csv_path1).unlink()
            Path(csv_path2).unlink()
            Path(temp_dir).rmdir()

    def test_load_directory_nonexistent(self):
        """测试加载不存在的目录"""
        with pytest.raises(LoaderFactoryError) as exc_info:
            LoaderFactory.load_directory("/nonexistent/dir")
        assert "目录不存在" in str(exc_info.value)

    def test_load_directory_not_a_directory(self):
        """测试传入文件路径而非目录"""
        csv_content = """patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot,parent_version_id
P001,R001,V001,2024-01-01 10:00:00,A001,张三,首次病历记录,"""
        path = self._create_temp_csv(csv_content)
        try:
            with pytest.raises(LoaderFactoryError) as exc_info:
                LoaderFactory.load_directory(path)
            assert "路径不是目录" in str(exc_info.value)
        finally:
            Path(path).unlink()

    def test_load_directory_recursive(self):
        """测试递归加载目录"""
        # 创建临时目录结构
        temp_dir = tempfile.mkdtemp()
        sub_dir = Path(temp_dir) / "subdir"
        sub_dir.mkdir()

        csv_content = """patient_id,record_id,version_id,timestamp,author_id,author_name,content_snapshot,parent_version_id
P001,R001,V001,2024-01-01 10:00:00,A001,张三,首次病历记录,
P001,R001,V002,2024-01-01 11:00:00,A001,张三,修改后的病历记录,V001"""

        csv_path1 = Path(temp_dir) / "file1.csv"
        csv_path2 = sub_dir / "file2.csv"

        with open(csv_path1, 'w', encoding='utf-8', newline='') as f:
            f.write(csv_content)
        with open(csv_path2, 'w', encoding='utf-8', newline='') as f:
            f.write(csv_content)

        try:
            # 非递归应该只加载根目录
            versions = LoaderFactory.load_directory(temp_dir, recursive=False)
            assert len(versions) == 2

            # 递归应该加载所有文件
            versions = LoaderFactory.load_directory(temp_dir, recursive=True)
            assert len(versions) == 4
        finally:
            Path(csv_path1).unlink()
            Path(csv_path2).unlink()
            sub_dir.rmdir()
            Path(temp_dir).rmdir()

    def test_get_loader_case_insensitive(self):
        """测试扩展名大小写不敏感"""
        loader = LoaderFactory.get_loader("test.CSV")
        assert isinstance(loader, CSVLoader)
        loader = LoaderFactory.get_loader("test.Json")
        assert isinstance(loader, JSONLoader)
        loader = LoaderFactory.get_loader("test.XLSX")
        assert isinstance(loader, ExcelLoader)

    def test_load_excel_file(self):
        """测试加载Excel文件"""
        try:
            import openpyxl
        except ImportError:
            pytest.skip("openpyxl not installed")

        data = [
            ["P001", "R001", "V001", "2024-01-01 10:00:00", "A001", "张三", "首次病历记录", None],
            ["P001", "R001", "V002", "2024-01-01 11:00:00", "A001", "张三", "修改后的病历记录", "V001"],
        ]

        path = self._create_temp_excel(data)
        try:
            versions = LoaderFactory.load(path)
            assert len(versions) == 2
            assert versions[0].patient_id == "P001"
            assert versions[0].version_id == "V001"
            assert versions[1].parent_version_id == "V001"
        finally:
            Path(path).unlink()
