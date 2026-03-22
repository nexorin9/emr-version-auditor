"""
CSV Data Loader for EMR Version Records
病历版本记录的CSV数据加载器
"""

import csv
from datetime import datetime
from typing import List, Optional
from pathlib import Path

from ..models import VersionRecord


class CSVLoaderError(Exception):
    """CSV加载器异常"""
    pass


class CSVLoader:
    """
    CSV格式病历版本数据加载器

    支持的CSV格式:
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
        初始化CSV加载器

        Args:
            encoding: 文件编码，默认utf-8
        """
        self.encoding = encoding

    def parse_timestamp(self, timestamp_str: str) -> datetime:
        """
        解析时间戳字符串，支持多种格式

        Args:
            timestamp_str: 时间戳字符串

        Returns:
            datetime对象

        Raises:
            CSVLoaderError: 无法解析时间戳时
        """
        if not timestamp_str or timestamp_str.strip() == "":
            raise CSVLoaderError(f"时间戳字符串为空或无效: '{timestamp_str}'")

        timestamp_str = timestamp_str.strip()

        # 尝试每种支持的格式
        for fmt in self.TIMESTAMP_FORMATS:
            try:
                # 处理带时区的格式
                if timestamp_str.endswith('Z'):
                    timestamp_str = timestamp_str.replace('Z', '+00:00')
                return datetime.strptime(timestamp_str, fmt)
            except ValueError:
                continue

        # 尝试ISO格式作为最后手段
        try:
            dt = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            # 如果有时区信息且是UTC，转换为不带时区的本地时间
            if dt.tzinfo is not None:
                dt = dt.replace(tzinfo=None) - dt.utcoffset()
            return dt
        except ValueError as e:
            raise CSVLoaderError(f"无法解析时间戳 '{timestamp_str}': {e}")

    def _parse_row(self, row: dict, line_number: int) -> VersionRecord:
        """
        解析CSV行数据为VersionRecord对象

        Args:
            row: CSV行字典
            line_number: 行号（用于错误报告）

        Returns:
            VersionRecord对象

        Raises:
            CSVLoaderError: 必填字段缺失或类型转换失败
        """
        # 检查必填字段
        required_fields = ['patient_id', 'record_id', 'version_id', 'timestamp',
                          'author_id', 'author_name', 'content_snapshot']
        missing_fields = [f for f in required_fields if not row.get(f, '').strip()]
        if missing_fields:
            raise CSVLoaderError(f"行 {line_number}: 缺少必填字段 {missing_fields}")

        try:
            # 解析时间戳
            timestamp = self.parse_timestamp(row['timestamp'])

            # 构建VersionRecord
            return VersionRecord(
                patient_id=row['patient_id'].strip(),
                record_id=row['record_id'].strip(),
                version_id=row['version_id'].strip(),
                timestamp=timestamp,
                author_id=row['author_id'].strip(),
                author_name=row['author_name'].strip(),
                content_snapshot=row['content_snapshot'].strip(),
                parent_version_id=row.get('parent_version_id', '').strip() or None
            )
        except datetime.datetime as e:
            raise CSVLoaderError(f"行 {line_number}: 时间戳解析失败 - {e}")
        except Exception as e:
            raise CSVLoaderError(f"行 {line_number}: 解析失败 - {e}")

    def load(self, file_path: str) -> List[VersionRecord]:
        """
        从CSV文件加载病历版本记录

        Args:
            file_path: CSV文件路径

        Returns:
            VersionRecord列表

        Raises:
            CSVLoaderError: 文件不存在、格式错误或解析失败
        """
        path = Path(file_path)

        if not path.exists():
            raise CSVLoaderError(f"文件不存在: {file_path}")

        if not path.is_file():
            raise CSVLoaderError(f"路径不是文件: {file_path}")

        if path.suffix.lower() != '.csv':
            raise CSVLoaderError(f"文件不是CSV格式: {file_path}")

        versions = []
        errors = []

        try:
            with open(path, 'r', encoding=self.encoding, newline='') as f:
                # 尝试检测分隔符
                sample = f.read(4096)
                f.seek(0)
                try:
                    dialect = csv.Sniffer().sniff(sample, delimiters=',;\t')
                except csv.Error:
                    dialect = csv.excel

                reader = csv.DictReader(f, dialect=dialect)

                # 验证必需列
                if reader.fieldnames is None:
                    raise CSVLoaderError("CSV文件为空或无法读取列名")

                required_cols = ['patient_id', 'record_id', 'version_id', 'timestamp',
                                'author_id', 'author_name', 'content_snapshot']
                missing_cols = [col for col in required_cols if col not in reader.fieldnames]
                if missing_cols:
                    raise CSVLoaderError(f"CSV缺少必需列: {missing_cols}")

                for line_number, row in enumerate(reader, start=2):  # 从2开始，因为1是表头
                    try:
                        version = self._parse_row(row, line_number)
                        versions.append(version)
                    except CSVLoaderError as e:
                        errors.append(str(e))

        except UnicodeDecodeError as e:
            raise CSVLoaderError(f"文件编码错误 (expected {self.encoding}): {e}")
        except csv.Error as e:
            raise CSVLoaderError(f"CSV格式错误: {e}")
        except IOError as e:
            raise CSVLoaderError(f"文件读取错误: {e}")

        if errors:
            # 记录错误但继续加载有效的行
            # 可以通过警告日志输出
            pass

        return versions

    def load_from_string(self, csv_content: str) -> List[VersionRecord]:
        """
        从CSV字符串内容加载病历版本记录

        Args:
            csv_content: CSV格式字符串

        Returns:
            VersionRecord列表
        """
        import io
        versions = []
        errors = []

        try:
            reader = csv.DictReader(io.StringIO(csv_content))

            if reader.fieldnames is None:
                raise CSVLoaderError("CSV内容为空或无法读取列名")

            required_cols = ['patient_id', 'record_id', 'version_id', 'timestamp',
                            'author_id', 'author_name', 'content_snapshot']
            missing_cols = [col for col in required_cols if col not in reader.fieldnames]
            if missing_cols:
                raise CSVLoaderError(f"CSV缺少必需列: {missing_cols}")

            for line_number, row in enumerate(reader, start=2):
                try:
                    version = self._parse_row(row, line_number)
                    versions.append(version)
                except CSVLoaderError as e:
                    errors.append(str(e))

        except Exception as e:
            raise CSVLoaderError(f"CSV解析错误: {e}")

        return versions
