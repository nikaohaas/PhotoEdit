"""
📷 Image Batch Processor - 图片批处理工具
批量处理图片：缩放、格式转换、滤镜、水印、旋转、重命名等
"""

__version__ = "2.0.0"
__author__ = "Claude"

from .image_processor import (
    ImageProcessor,
    BatchConfig,
    ResizeConfig,
    FilterConfig,
    WatermarkConfig,
    OutputConfig,
    RenameConfig,
    ImageFormat,
)
