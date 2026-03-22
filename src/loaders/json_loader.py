"""
JSON Data Loader for EMR Version Records
病历版本记录的JSON数据加载器
"""

import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Union

from ..models import VersionRecord


class JSONLoaderError(Exception):
    """JSON加载器异常"""
    pass


class JSONLoader:
    """
    JSON格式病历版本数据加载器

    支持两种JSON结构:
    - 扁平结构: [ {version}, {version}, ... ]
    - 嵌套结构: { "versions": [ ... ] } 或 { "data": { "versions": [ ... ] } }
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
        初始化JSON加载器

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
            JSONLoaderError: 无法解析时间戳时
        """
        if not timestamp_str or timestamp_str.strip() == "":
            raise JSONLoaderError(f"时间戳字符串为空或无效: '{timestamp_str}'")

        timestamp_str = timestamp_str.strip()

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
            raise JSONLoaderError(f"无法解析时间戳 '{timestamp_str}': {e}")

    def _normalize_record(self, record: Dict[str, Any]) -> Dict[str, Any]:
        """
        规范化记录字段，支持嵌套结构展开

        Args:
            record: 原始记录字典

        Returns:
            规范化后的字典
        """
        normalized = {}

        # 定义字段映射（支持嵌套和扁平）
        field_mappings = {
            'patient_id': ['patient_id', 'patientId', 'patient', 'patientId'],
            'record_id': ['record_id', 'recordId', 'record', 'recordId'],
            'version_id': ['version_id', 'versionId', 'version', 'versionId', 'id'],
            'timestamp': ['timestamp', 'time', 'created_at', 'createdAt', 'datetime', 'date'],
            'author_id': ['author_id', 'authorId', 'author', 'authorId', 'user_id', 'userId'],
            'author_name': ['author_name', 'authorName', 'author', 'name', 'user_name', 'userName'],
            'content_snapshot': ['content_snapshot', 'contentSnapshot', 'content', 'snapshot', 'body', 'text'],
            'parent_version_id': ['parent_version_id', 'parentVersionId', 'parent', 'parentId', 'parent_version'],
        }

        for field, aliases in field_mappings.items():
            for alias in aliases:
                if alias in record:
                    normalized[field] = record[alias]
                    break
            else:
                normalized[field] = None

        return normalized

    def _parse_record(self, record: Dict[str, Any], index: int) -> VersionRecord:
        """
        解析JSON记录为VersionRecord对象

        Args:
            record: 记录字典
            index: 记录索引（用于错误报告）

        Returns:
            VersionRecord对象

        Raises:
            JSONLoaderError: 必填字段缺失或类型转换失败
        """
        if not isinstance(record, dict):
            raise JSONLoaderError(f"记录 {index}: 期望字典类型，实际为 {type(record).__name__}")

        normalized = self._normalize_record(record)

        # 检查必填字段
        required_fields = ['patient_id', 'record_id', 'version_id', 'timestamp',
                          'author_id', 'author_name', 'content_snapshot']
        missing_fields = [f for f in required_fields
                         if not normalized.get(f) or str(normalized.get(f, '')).strip() == '']
        if missing_fields:
            raise JSONLoaderError(f"记录 {index}: 缺少必填字段 {missing_fields}, 原始数据: {record}")

        try:
            # 解析时间戳
            timestamp = self.parse_timestamp(str(normalized['timestamp']))

            # 构建VersionRecord
            return VersionRecord(
                patient_id=str(normalized['patient_id']).strip(),
                record_id=str(normalized['record_id']).strip(),
                version_id=str(normalized['version_id']).strip(),
                timestamp=timestamp,
                author_id=str(normalized['author_id']).strip(),
                author_name=str(normalized['author_name']).strip(),
                content_snapshot=str(normalized['content_snapshot']).strip(),
                parent_version_id=str(normalized['parent_version_id']).strip() if normalized.get('parent_version_id') else None
            )
        except datetime as e:
            raise JSONLoaderError(f"记录 {index}: 时间戳解析失败 - {e}")
        except Exception as e:
            raise JSONLoaderError(f"记录 {index}: 解析失败 - {e}")

    def _extract_versions_list(self, data: Union[List, Dict]) -> List:
        """
        从JSON数据中提取版本列表

        支持的格式:
        - [version, version, ...]  # 扁平列表
        - {"versions": [...]}     # 嵌套在versions键下
        - {"data": {"versions": [...]}}  # 双重嵌套
        - {"records": [...]}      # 嵌套在records键下
        - {"items": [...]}        # 嵌套在items键下
        - {"data": [...]}         # 嵌套在data键下
        """
        # 如果是列表，直接返回
        if isinstance(data, list):
            return data

        # 如果是字典，尝试提取版本列表
        if isinstance(data, dict):
            # 尝试常见的键名
            keys_to_try = ['versions', 'records', 'items', 'data', 'results', 'rows', 'entries']

            for key in keys_to_try:
                if key in data:
                    nested = data[key]
                    # 如果嵌套的值还是字典，尝试进一步提取
                    if isinstance(nested, dict):
                        for subkey in keys_to_try:
                            if subkey in nested:
                                return nested[subkey]
                        # 如果字典里没有上述键，可能整个字典就是一条记录
                        return [nested]
                    elif isinstance(nested, list):
                        return nested

            # 如果字典里没有上述键，可能整个字典就是一条记录
            return [data]

        raise JSONLoaderError(f"无法识别的JSON数据结构类型: {type(data)}")

    def load(self, file_path: str) -> List[VersionRecord]:
        """
        从JSON文件加载病历版本记录

        Args:
            file_path: JSON文件路径

        Returns:
            VersionRecord列表

        Raises:
            JSONLoaderError: 文件不存在、格式错误或解析失败
        """
        path = Path(file_path)

        if not path.exists():
            raise JSONLoaderError(f"文件不存在: {file_path}")

        if not path.is_file():
            raise JSONLoaderError(f"路径不是文件: {file_path}")

        suffix = path.suffix.lower()
        if suffix not in ['.json', '.jsonl']:
            raise JSONLoaderError(f"文件不是JSON格式: {file_path}")

        try:
            with open(path, 'r', encoding=self.encoding) as f:
                data = json.load(f)
        except UnicodeDecodeError as e:
            raise JSONLoaderError(f"文件编码错误 (expected {self.encoding}): {e}")
        except json.JSONDecodeError as e:
            raise JSONLoaderError(f"JSON格式错误: {e}")
        except IOError as e:
            raise JSONLoaderError(f"文件读取错误: {e}")

        return self._parse_data(data)

    def _parse_data(self, data: Union[List, Dict]) -> List[VersionRecord]:
        """
        解析JSON数据为VersionRecord列表

        Args:
            data: JSON数据

        Returns:
            VersionRecord列表
        """
        versions_list = self._extract_versions_list(data)

        if not versions_list:
            raise JSONLoaderError("JSON中没有找到版本记录")

        versions = []
        errors = []

        for idx, record in enumerate(versions_list):
            try:
                if not isinstance(record, dict):
                    raise JSONLoaderError(f"记录 {idx}: 期望字典类型，实际为 {type(record)}")
                version = self._parse_record(record, idx)
                versions.append(version)
            except JSONLoaderError as e:
                errors.append(str(e))

        if errors:
            # 记录错误但继续加载有效的行
            pass

        return versions

    def load_from_string(self, json_content: str) -> List[VersionRecord]:
        """
        从JSON字符串内容加载病历版本记录

        Args:
            json_content: JSON格式字符串

        Returns:
            VersionRecord列表
        """
        try:
            data = json.loads(json_content)
        except json.JSONDecodeError as e:
            raise JSONLoaderError(f"JSON格式错误: {e}")

        return self._parse_data(data)

    def load_jsonl(self, file_path: str) -> List[VersionRecord]:
        """
        从JSONL文件加载病历版本记录（每行一个JSON对象）

        Args:
            file_path: JSONL文件路径

        Returns:
            VersionRecord列表
        """
        path = Path(file_path)

        if not path.exists():
            raise JSONLoaderError(f"文件不存在: {file_path}")

        if not path.is_file():
            raise JSONLoaderError(f"路径不是文件: {file_path}")

        if path.suffix.lower() != '.jsonl':
            raise JSONLoaderError(f"文件不是JSONL格式: {file_path}")

        versions = []
        errors = []

        try:
            with open(path, 'r', encoding=self.encoding) as f:
                for line_num, line in enumerate(f, start=1):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        record = json.loads(line)
                        version = self._parse_record(record, line_num)
                        versions.append(version)
                    except JSONLoaderError as e:
                        errors.append(str(e))
                    except json.JSONDecodeError as e:
                        errors.append(f"行 {line_num}: JSON解析失败 - {e}")
        except IOError as e:
            raise JSONLoaderError(f"文件读取错误: {e}")

        return versions


__all__ = ["JSONLoader"]