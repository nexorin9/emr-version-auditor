"""
Tests for Excel Loader
病历版本Excel加载器的单元测试
"""

import tempfile
import pytest
from pathlib import Path
from datetime import datetime

from src.loaders.excel_loader import ExcelLoader, ExcelLoaderError
from src.models import VersionRecord


class TestExcelLoader:
    """Excel加载器测试类"""

    def setup_method(self):
        """每个测试方法前的setup"""
        self.loader = ExcelLoader()

    def _create_temp_excel(self, content: dict) -> str:
        """
        创建临时Excel文件并返回路径

        Args:
            content: 字典，键为表头，值为数据行列表

        Returns:
            临时文件路径
        """
        import openpyxl
        import os

        fd, path = tempfile.mkstemp(suffix='.xlsx')
        os.close(fd)  # 关闭文件描述符，只保留路径

        workbook = openpyxl.Workbook()
        worksheet = workbook.active

        # 写入表头
        headers = list(content.keys())
        worksheet.append(headers)

        # 写入数据行
        for row_data in zip(*content.values()):
            worksheet.append(list(row_data))

        workbook.save(path)
        workbook.close()

        return path

    def _create_simple_excel(self, rows: list) -> str:
        """
        创建简单格式的临时Excel文件

        Args:
            rows: 行数据列表，每行是包含所有字段值的列表

        Returns:
            临时文件路径
        """
        import openpyxl
        import os

        fd, path = tempfile.mkstemp(suffix='.xlsx')
        os.close(fd)  # 关闭文件描述符，只保留路径

        workbook = openpyxl.Workbook()
        worksheet = workbook.active

        # 写入表头
        headers = ['patient_id', 'record_id', 'version_id', 'timestamp',
                   'author_id', 'author_name', 'content_snapshot', 'parent_version_id']
        worksheet.append(headers)

        # 写入数据行
        for row in rows:
            worksheet.append(row)

        workbook.save(path)
        workbook.close()

        return path

    def test_load_simple_excel(self):
        """测试加载简单Excel文件"""
        rows = [
            ['P001', 'R001', 'V001', '2024-01-01 10:00:00', 'A001', '张三', '首次病历记录', None],
            ['P001', 'R001', 'V002', '2024-01-01 11:00:00', 'A001', '张三', '修改后的病历记录', 'V001'],
            ['P001', 'R001', 'V003', '2024-01-01 12:00:00', 'A002', '李四', '再次修改', 'V002'],
        ]

        path = self._create_simple_excel(rows)
        try:
            versions = self.loader.load(path)
            assert len(versions) == 3
            assert versions[0].patient_id == "P001"
            assert versions[0].version_id == "V001"
            assert versions[0].author_name == "张三"
            assert versions[1].parent_version_id == "V001"
        finally:
            Path(path).unlink()

    def test_load_excel_without_parent(self):
        """测试加载没有parent_version_id的Excel"""
        rows = [
            ['P001', 'R001', 'V001', '2024-01-01 10:00:00', 'A001', '张三', '病历内容', ''],
        ]

        path = self._create_simple_excel(rows)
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
        ]

        for ts_str, expected in test_cases:
            result = self.loader.parse_timestamp(ts_str)
            assert result == expected, f"Failed for {ts_str}"

    def test_parse_timestamp_invalid(self):
        """测试无效时间戳解析"""
        with pytest.raises(ExcelLoaderError):
            self.loader.parse_timestamp("")
        with pytest.raises(ExcelLoaderError):
            self.loader.parse_timestamp("not-a-date")
        with pytest.raises(ExcelLoaderError):
            self.loader.parse_timestamp(None)

    def test_load_nonexistent_file(self):
        """测试加载不存在的文件"""
        with pytest.raises(ExcelLoaderError) as exc_info:
            self.loader.load("/nonexistent/path/file.xlsx")
        assert "文件不存在" in str(exc_info.value)

    def test_load_non_excel_file(self):
        """测试加载非Excel文件"""
        import os
        fd, path = tempfile.mkstemp(suffix='.txt')
        os.close(fd)
        try:
            with open(path, 'w') as f:
                f.write("not excel content")
            with pytest.raises(ExcelLoaderError) as exc_info:
                self.loader.load(path)
            assert "不是Excel格式" in str(exc_info.value)
        finally:
            Path(path).unlink()

    def test_load_missing_required_columns(self):
        """测试加载缺少必需列的Excel"""
        import openpyxl
        import os

        fd, path = tempfile.mkstemp(suffix='.xlsx')
        os.close(fd)

        # 创建一个缺少必需列的Excel
        workbook = openpyxl.Workbook()
        worksheet = workbook.active
        # 只添加部分列
        worksheet.append(['patient_id', 'record_id'])  # 缺少其他必需列
        worksheet.append(['P001', 'R001'])
        workbook.save(path)
        workbook.close()

        try:
            with pytest.raises(ExcelLoaderError) as exc_info:
                self.loader.load(path)
            assert "缺少必需列" in str(exc_info.value)
        finally:
            Path(path).unlink()

    def test_load_with_whitespace(self):
        """测试加载带空白字符的Excel"""
        rows = [
            ['  P001  ', '  R001  ', '  V001  ', '  2024-01-01 10:00:00  ', '  A001  ', '  张三  ', '  病历内容  ', None],
        ]

        path = self._create_simple_excel(rows)
        try:
            versions = self.loader.load(path)
            assert len(versions) == 1
            assert versions[0].patient_id == "P001"
            assert versions[0].record_id == "R001"
            assert versions[0].author_name == "张三"
        finally:
            Path(path).unlink()

    def test_load_empty_sheet(self):
        """测试加载空工作表"""
        import openpyxl
        import os

        fd, path = tempfile.mkstemp(suffix='.xlsx')
        os.close(fd)

        workbook = openpyxl.Workbook()
        worksheet = workbook.active
        # 不添加任何数据
        workbook.save(path)
        workbook.close()

        try:
            with pytest.raises(ExcelLoaderError) as exc_info:
                self.loader.load(path)
            assert "为空" in str(exc_info.value) or "缺少必需列" in str(exc_info.value)
        finally:
            Path(path).unlink()

    def test_load_with_empty_rows(self):
        """测试加载包含空行的Excel"""
        rows = [
            ['P001', 'R001', 'V001', '2024-01-01 10:00:00', 'A001', '张三', '病历内容', None],
            [None, None, None, None, None, None, None, None],  # 空行
            ['P001', 'R001', 'V002', '2024-01-01 11:00:00', 'A001', '张三', '修改', 'V001'],
        ]

        path = self._create_simple_excel(rows)
        try:
            versions = self.loader.load(path)
            assert len(versions) == 2  # 空行应该被跳过
        finally:
            Path(path).unlink()

    def test_version_record_types(self):
        """测试VersionRecord的类型转换"""
        rows = [
            ['P001', 'R001', 'V001', '2024-01-01 10:00:00', 'A001', '张三', '病历内容', None],
        ]

        path = self._create_simple_excel(rows)
        try:
            versions = self.loader.load(path)
            assert isinstance(versions[0], VersionRecord)
            assert isinstance(versions[0].timestamp, datetime)
        finally:
            Path(path).unlink()

    def test_content_with_newlines(self):
        """测试包含换行符的病历内容"""
        rows = [
            ['P001', 'R001', 'V001', '2024-01-01 10:00:00', 'A001', '张三', '第一行\n第二行\n第三行', None],
            ['P001', 'R001', 'V002', '2024-01-01 11:00:00', 'A001', '张三', '修改后', 'V001'],
        ]

        path = self._create_simple_excel(rows)
        try:
            versions = self.loader.load(path)
            assert len(versions) == 2
            assert "\n" in versions[0].content_snapshot
        finally:
            Path(path).unlink()

    def test_parse_row_missing_fields(self):
        """测试解析缺少字段的行"""
        row = ('P001', 'R001')  # 只有两个字段
        header = ['patient_id', 'record_id', 'version_id', 'timestamp',
                  'author_id', 'author_name', 'content_snapshot']

        with pytest.raises(ExcelLoaderError) as exc_info:
            self.loader._parse_row(row, header, 2)
        assert "缺少必填字段" in str(exc_info.value)

    def test_load_xls_format(self):
        """测试加载旧版xls格式（模拟）"""
        # 注意：openpyxl主要支持xlsx，对于xls需要xlrd
        # 这里测试一下xls扩展名会被拒绝
        import openpyxl
        import os

        fd, path = tempfile.mkstemp(suffix='.xls')
        os.close(fd)

        workbook = openpyxl.Workbook()
        worksheet = workbook.active
        headers = ['patient_id', 'record_id', 'version_id', 'timestamp',
                   'author_id', 'author_name', 'content_snapshot']
        worksheet.append(headers)
        worksheet.append(['P001', 'R001', 'V001', '2024-01-01 10:00:00', 'A001', '张三', '病历'])
        workbook.save(path)
        workbook.close()

        try:
            with pytest.raises(ExcelLoaderError) as exc_info:
                self.loader.load(path)
            # openpyxl会抛出不支持xls格式的错误
            assert "不是Excel格式" in str(exc_info.value) or "openpyxl does not support" in str(exc_info.value)
        finally:
            Path(path).unlink()

    def test_load_multiple_rows_same_author(self):
        """测试加载同一作者的多个版本"""
        rows = [
            ['P001', 'R001', 'V001', '2024-01-01 08:00:00', 'A001', '张三', '初始病历', None],
            ['P001', 'R001', 'V002', '2024-01-01 09:00:00', 'A001', '张三', '第一次修改', 'V001'],
            ['P001', 'R001', 'V003', '2024-01-01 10:00:00', 'A001', '张三', '第二次修改', 'V002'],
            ['P001', 'R001', 'V004', '2024-01-01 11:00:00', 'A001', '张三', '第三次修改', 'V003'],
        ]

        path = self._create_simple_excel(rows)
        try:
            versions = self.loader.load(path)
            assert len(versions) == 4
            # 验证版本链
            assert versions[1].parent_version_id == "V001"
            assert versions[2].parent_version_id == "V002"
            assert versions[3].parent_version_id == "V003"
            # 验证作者一致
            for v in versions:
                assert v.author_id == "A001"
                assert v.author_name == "张三"
        finally:
            Path(path).unlink()

    def test_load_different_patients(self):
        """测试加载不同患者的病历"""
        rows = [
            ['P001', 'R001', 'V001', '2024-01-01 10:00:00', 'A001', '张三', 'P001的病历', None],
            ['P002', 'R002', 'V001', '2024-01-01 11:00:00', 'A002', '李四', 'P002的病历', None],
            ['P003', 'R003', 'V001', '2024-01-01 12:00:00', 'A001', '张三', 'P003的病历', None],
        ]

        path = self._create_simple_excel(rows)
        try:
            versions = self.loader.load(path)
            assert len(versions) == 3
            patient_ids = [v.patient_id for v in versions]
            assert 'P001' in patient_ids
            assert 'P002' in patient_ids
            assert 'P003' in patient_ids
        finally:
            Path(path).unlink()