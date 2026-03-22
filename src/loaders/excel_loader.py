"""
Excel Data Loader for EMR Version Records
病历版本记录的Excel数据加载器
"""

from datetime import datetime
from typing import List, Optional
from pathlib import Path

from ..models import VersionRecord


class ExcelLoaderError(Exception):
    """Excel加载器异常"""
    pass


class ExcelLoader:
    """
    Excel格式病历版本数据加载器

    支持的Excel格式 (.xlsx, .xls):
    - patient_id, record_id, version_id, timestamp, author_id, author_name, content_snapshot, parent_version_id
    """

    # 支持的时间格式列表
    TIMESTAMP_FORMATS = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S.%fZ",
        "%Y-%m-%d %H:%M:%S%z",
        "%Y/%m/%d %H:%M:%S",
        "%Y-%m-%d",
        "%Y/%m/%d",
    ]

    def __init__(self, encoding: str = "utf-8"):
        """
        初始化Excel加载器

        Args:
            encoding: 文件编码，默认utf-8
        """
        self.encoding = encoding

    def parse_timestamp(self, timestamp_value) -> datetime:
        """
        解析时间戳，支持多种格式

        Args:
            timestamp_value: 时间戳值（字符串或Excel日期值）

        Returns:
            datetime对象

        Raises:
            ExcelLoaderError: 无法解析时间戳时
        """
        # 处理None或空值
        if timestamp_value is None:
            raise ExcelLoaderError("时间戳为空或无效: None")

        # 如果已经是datetime对象
        if isinstance(timestamp_value, datetime):
            return timestamp_value

        # 如果是浮点数（Excel日期序列号）
        if isinstance(timestamp_value, (int, float)):
            try:
                from openpyxl.utils.datetime import from_excel
                return from_excel(timestamp_value)
            except Exception as e:
                raise ExcelLoaderError(f"无法解析Excel日期值 '{timestamp_value}': {e}")

        # 处理字符串
        timestamp_str = str(timestamp_value).strip()

        if not timestamp_str:
            raise ExcelLoaderError(f"时间戳字符串为空或无效: '{timestamp_value}'")

        # 尝试每种支持的格式
        for fmt in self.TIMESTAMP_FORMATS:
            try:
                if timestamp_str.endswith('Z'):
                    timestamp_str = timestamp_str.replace('Z', '+00:00')
                return datetime.strptime(timestamp_str, fmt)
            except ValueError:
                continue

        # 尝试ISO格式作为最后手段
        try:
            dt = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            if dt.tzinfo is not None:
                dt = dt.replace(tzinfo=None) - dt.utcoffset()
            return dt
        except ValueError as e:
            raise ExcelLoaderError(f"无法解析时间戳 '{timestamp_str}': {e}")

    def _get_column_index(self, header_row: list, column_name: str) -> int:
        """
        获取列索引

        Args:
            header_row: 表头行
            column_name: 列名

        Returns:
            列索引

        Raises:
            ExcelLoaderError: 列不存在时
        """
        try:
            return header_row.index(column_name)
        except ValueError:
            raise ExcelLoaderError(f"缺少必需列: {column_name}")

    def _parse_row(self, row: tuple, header_row: list, line_number: int) -> VersionRecord:
        """
        解析Excel行数据为VersionRecord对象

        Args:
            row: Excel行数据（元组）
            header_row: 表头行
            line_number: 行号（用于错误报告）

        Returns:
            VersionRecord对象

        Raises:
            ExcelLoaderError: 必填字段缺失或类型转换失败
        """
        # 将行数据转为字典
        row_dict = {}
        for i, header in enumerate(header_row):
            if i < len(row):
                row_dict[header] = row[i]
            else:
                row_dict[header] = None

        # 检查必填字段
        required_fields = ['patient_id', 'record_id', 'version_id', 'timestamp',
                          'author_id', 'author_name', 'content_snapshot']
        missing_fields = []
        for f in required_fields:
            val = row_dict.get(f)
            if val is None or (isinstance(val, str) and not val.strip()):
                missing_fields.append(f)

        if missing_fields:
            raise ExcelLoaderError(f"行 {line_number}: 缺少必填字段 {missing_fields}")

        try:
            # 解析时间戳
            timestamp = self.parse_timestamp(row_dict['timestamp'])

            # 构建VersionRecord
            parent_id = row_dict.get('parent_version_id')
            if parent_id is None or (isinstance(parent_id, str) and not parent_id.strip()):
                parent_id = None
            elif isinstance(parent_id, str):
                parent_id = parent_id.strip()

            def get_str_value(val):
                if val is None:
                    return None
                return str(val).strip() if isinstance(val, str) else str(val)

            return VersionRecord(
                patient_id=get_str_value(row_dict['patient_id']),
                record_id=get_str_value(row_dict['record_id']),
                version_id=get_str_value(row_dict['version_id']),
                timestamp=timestamp,
                author_id=get_str_value(row_dict['author_id']),
                author_name=get_str_value(row_dict['author_name']),
                content_snapshot=get_str_value(row_dict['content_snapshot']),
                parent_version_id=parent_id
            )
        except datetime.datetime as e:
            raise ExcelLoaderError(f"行 {line_number}: 时间戳解析失败 - {e}")
        except Exception as e:
            raise ExcelLoaderError(f"行 {line_number}: 解析失败 - {e}")

    def load(self, file_path: str) -> List[VersionRecord]:
        """
        从Excel文件加载病历版本记录

        Args:
            file_path: Excel文件路径

        Returns:
            VersionRecord列表

        Raises:
            ExcelLoaderError: 文件不存在、格式错误或解析失败
        """
        path = Path(file_path)

        if not path.exists():
            raise ExcelLoaderError(f"文件不存在: {file_path}")

        if not path.is_file():
            raise ExcelLoaderError(f"路径不是文件: {file_path}")

        suffix = path.suffix.lower()
        if suffix not in ['.xlsx', '.xls']:
            raise ExcelLoaderError(f"文件不是Excel格式 (.xlsx, .xls): {file_path}")

        try:
            import openpyxl
        except ImportError:
            raise ExcelLoaderError("openpyxl库未安装，请运行: pip install openpyxl")

        versions = []
        errors = []

        try:
            # 打开Excel文件
            workbook = openpyxl.load_workbook(path, data_only=True)
            # 默认使用第一个工作表
            worksheet = workbook.active

            # 获取表头行
            header_row = []
            for cell in worksheet[1]:
                header_row.append(cell.value)

            if not header_row or not any(header_row):
                raise ExcelLoaderError("Excel文件为空或无法读取表头")

            # 验证必需列
            required_cols = ['patient_id', 'record_id', 'version_id', 'timestamp',
                            'author_id', 'author_name', 'content_snapshot']
            missing_cols = [col for col in required_cols if col not in header_row]
            if missing_cols:
                raise ExcelLoaderError(f"Excel缺少必需列: {missing_cols}")

            # 遍历数据行
            for row_idx, row in enumerate(worksheet.iter_rows(min_row=2, values_only=True), start=2):
                # 跳过空行
                if not any(cell is not None for cell in row):
                    continue

                try:
                    version = self._parse_row(row, header_row, row_idx)
                    versions.append(version)
                except ExcelLoaderError as e:
                    errors.append(str(e))

            workbook.close()

        except ExcelLoaderError:
            raise
        except ImportError as e:
            raise ExcelLoaderError(f"openpyxl导入失败: {e}")
        except Exception as e:
            raise ExcelLoaderError(f"Excel读取错误: {e}")

        if errors:
            # 记录错误但继续加载有效的行
            pass

        return versions

    def load_from_sheet(self, worksheet) -> List[VersionRecord]:
        """
        从openpyxl工作表对象加载病历版本记录

        Args:
            worksheet: openpyxl工作表对象

        Returns:
            VersionRecord列表
        """
        versions = []
        errors = []

        # 获取表头行
        header_row = []
        for cell in worksheet[1]:
            header_row.append(cell.value)

        if not header_row or not any(header_row):
            raise ExcelLoaderError("工作表为空或无法读取表头")

        # 验证必需列
        required_cols = ['patient_id', 'record_id', 'version_id', 'timestamp',
                        'author_id', 'author_name', 'content_snapshot']
        missing_cols = [col for col in required_cols if col not in header_row]
        if missing_cols:
            raise ExcelLoaderError(f"工作表缺少必需列: {missing_cols}")

        # 遍历数据行
        for row_idx, row in enumerate(worksheet.iter_rows(min_row=2, values_only=True), start=2):
            # 跳过空行
            if not any(cell is not None for cell in row):
                continue

            try:
                version = self._parse_row(row, header_row, row_idx)
                versions.append(version)
            except ExcelLoaderError as e:
                errors.append(str(e))

        return versions


__all__ = ["ExcelLoader", "ExcelLoaderError"]