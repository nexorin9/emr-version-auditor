# Data loaders module
from pathlib import Path
from typing import List, Union, TYPE_CHECKING

from .csv_loader import CSVLoader, CSVLoaderError
from .json_loader import JSONLoader, JSONLoaderError
from .excel_loader import ExcelLoader, ExcelLoaderError

if TYPE_CHECKING:
    from ..models import VersionRecord


class LoaderFactoryError(Exception):
    """加载器工厂异常"""
    pass


class LoaderFactory:
    """
    数据加载器工厂

    根据文件扩展名自动选择合适的加载器，支持：
    - .csv -> CSVLoader
    - .json, .jsonl -> JSONLoader
    - .xlsx, .xls -> ExcelLoader
    """

    # 扩展名到加载器的映射
    LOADER_MAPPING = {
        '.csv': CSVLoader,
        '.json': JSONLoader,
        '.jsonl': JSONLoader,
        '.xlsx': ExcelLoader,
        '.xls': ExcelLoader,
    }

    @classmethod
    def get_loader(cls, file_path: str):
        """
        根据文件扩展名返回合适的加载器

        Args:
            file_path: 文件路径

        Returns:
            对应的加载器实例

        Raises:
            LoaderFactoryError: 不支持的文件格式
        """
        path = Path(file_path)
        suffix = path.suffix.lower()

        if suffix not in cls.LOADER_MAPPING:
            supported = ', '.join(cls.LOADER_MAPPING.keys())
            raise LoaderFactoryError(
                f"不支持的文件格式: '{suffix}'。支持的格式: {supported}"
            )

        loader_class = cls.LOADER_MAPPING[suffix]
        return loader_class()

    @classmethod
    def load(cls, file_path: str) -> List["VersionRecord"]:
        """
        加载单个文件，根据扩展名选择加载器

        Args:
            file_path: 文件路径

        Returns:
            VersionRecord列表

        Raises:
            LoaderFactoryError: 文件不存在或不支持的文件格式
        """
        path = Path(file_path)

        if not path.exists():
            raise LoaderFactoryError(f"文件不存在: {file_path}")

        if not path.is_file():
            raise LoaderFactoryError(f"路径不是文件: {file_path}")

        loader = cls.get_loader(file_path)
        return loader.load(file_path)

    @classmethod
    def load_directory(cls, dir_path: str, recursive: bool = False) -> List["VersionRecord"]:
        """
        加载目录中的所有支持的文件

        Args:
            dir_path: 目录路径
            recursive: 是否递归搜索子目录

        Returns:
            所有文件的VersionRecord列表

        Raises:
            LoaderFactoryError: 目录不存在
        """
        path = Path(dir_path)

        if not path.exists():
            raise LoaderFactoryError(f"目录不存在: {dir_path}")

        if not path.is_dir():
            raise LoaderFactoryError(f"路径不是目录: {dir_path}")

        all_versions = []
        patterns = ["*.csv", "*.json", "*.jsonl", "*.xlsx", "*.xls"]

        try:
            if recursive:
                files = []
                for pattern in patterns:
                    files.extend(path.rglob(pattern))
            else:
                files = []
                for pattern in patterns:
                    files.extend(path.glob(pattern))

            for file_path in sorted(files):
                try:
                    versions = cls.load(str(file_path))
                    all_versions.extend(versions)
                except (CSVLoaderError, JSONLoaderError, ExcelLoaderError, LoaderFactoryError) as e:
                    # 记录错误但继续加载其他文件
                    pass

        except Exception as e:
            raise LoaderFactoryError(f"加载目录失败: {e}")

        return all_versions


__all__ = ["CSVLoader", "JSONLoader", "ExcelLoader", "LoaderFactory", "LoaderFactoryError"]
