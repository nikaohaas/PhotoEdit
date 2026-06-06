#!/usr/bin/env python3
"""
Image Batch Processor - 命令行界面 (CLI)
支持通过命令行进行图片批量处理
"""

import argparse
import sys
import os
from pathlib import Path
from typing import List, Optional

from .image_processor import (
    ImageProcessor, BatchConfig, ResizeConfig, FilterConfig,
    WatermarkConfig, OutputConfig, RenameConfig,
    get_supported_formats_info, SUPPORTED_INPUT_FORMATS
)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        prog="image-batch",
        description="图片批处理工具 - 批量处理图片的瑞士军刀",
        epilog="示例:\n"
               "  image-batch -i ./photos -o ./output --resize 800 600\n"
               "  image-batch -i photo.jpg -o . --format png --grayscale\n"
               "  image-batch -i ./images --recursive --watermark-text '2024' --resize 50%%\n"
               "  image-batch -i ./photos --quality 80 --suffix _compressed\n"
               "  image-batch -i ./photos --rename-pattern 'IMG_{index:04d}{ext}' --format webp",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    # 输入选项
    input_group = parser.add_argument_group("[输入选项]")
    input_group.add_argument("-i", "--input", nargs="+", default=[],
                              help="输入文件或目录路径（支持多个）")
    input_group.add_argument("--recursive", action="store_true",
                              help="递归搜索子目录")
    input_group.add_argument("--glob", default="*",
                              help="文件匹配模式，如 *.jpg (默认: *)")

    # 输出选项
    output_group = parser.add_argument_group("[输出选项]")
    output_group.add_argument("-o", "--output-dir",
                               help="输出目录（默认：原目录）")
    output_group.add_argument("--format", choices=["jpg", "jpeg", "png", "webp", "bmp", "tiff", "ico"],
                               help="输出格式（转换格式）")
    output_group.add_argument("--quality", type=int, default=95,
                               help="输出质量 1-100 (默认: 95)")
    output_group.add_argument("--suffix", default="",
                               help="输出文件后缀，如 _edited")
    output_group.add_argument("--overwrite", action="store_true",
                               help="覆盖已有文件")
    output_group.add_argument("--dry-run", action="store_true",
                               help="仅预览，不实际处理")

    # 重命名
    rename_group = parser.add_argument_group("[重命名选项]")
    rename_group.add_argument("--rename-pattern",
                               help="重命名模式，支持 {prefix} {index} {original} {ext} {date}")
    rename_group.add_argument("--rename-prefix", default="image",
                               help="重命名前缀 (默认: image)")
    rename_group.add_argument("--rename-start", type=int, default=1,
                               help="起始编号 (默认: 1)")
    rename_group.add_argument("--rename-digits", type=int, default=4,
                               help="编号位数 (默认: 4)")

    # 缩放
    resize_group = parser.add_argument_group("[缩放选项]")
    resize_group.add_argument("--resize", nargs=2, metavar=("W", "H"),
                               help="缩放到指定宽高，如 800 600")
    resize_group.add_argument("--resize-percent", type=float, metavar="PCT",
                               help="按百分比缩放，如 50 表示50%%")
    resize_group.add_argument("--resize-width", type=int, metavar="W",
                               help="按宽度缩放，保持比例")
    resize_group.add_argument("--resize-height", type=int, metavar="H",
                               help="按高度缩放，保持比例")
    resize_group.add_argument("--fit", choices=["contain", "cover", "fill"],
                               default="contain",
                               help="适应模式: contain(包含) cover(裁剪) fill(拉伸) (默认: contain)")
    resize_group.add_argument("--upsample", action="store_true",
                               help="允许放大图片")

    # 滤镜
    filter_group = parser.add_argument_group("[滤镜选项]")
    filter_group.add_argument("--grayscale", action="store_true", help="灰度化")
    filter_group.add_argument("--sepia", action="store_true", help="怀旧色调")
    filter_group.add_argument("--invert", action="store_true", help="反色")
    filter_group.add_argument("--blur", type=float, default=0, metavar="R",
                               help="高斯模糊半径")
    filter_group.add_argument("--sharpen", action="store_true", help="锐化")
    filter_group.add_argument("--edge-enhance", action="store_true", help="边缘增强")
    filter_group.add_argument("--emboss", action="store_true", help="浮雕效果")
    filter_group.add_argument("--smooth", action="store_true", help="平滑")
    filter_group.add_argument("--brightness", type=float, default=1.0,
                               help="亮度 0.0-2.0 (默认: 1.0)")
    filter_group.add_argument("--contrast", type=float, default=1.0,
                               help="对比度 0.0-2.0 (默认: 1.0)")
    filter_group.add_argument("--saturation", type=float, default=1.0,
                               help="饱和度 0.0-2.0 (默认: 1.0)")
    filter_group.add_argument("--sharpness", type=float, default=1.0,
                               help="锐度 0.0-2.0 (默认: 1.0)")

    filter_group.add_argument("--beauty", action="store_true", help="美颜（皮肤磨皮）")
    filter_group.add_argument("--beauty-level", type=float, default=1.0,
                               help="美颜强度 0.5-3.0 (默认: 1.0)")
    filter_group.add_argument("--pencil-sketch", action="store_true", help="铅笔画效果")
    filter_group.add_argument("--oil-paint", action="store_true", help="油画效果")
    filter_group.add_argument("--oil-paint-radius", type=int, default=3,
                               help="油画笔触半径 1-8 (默认: 3)")

    # 变换
    transform_group = parser.add_argument_group("[变换选项]")
    transform_group.add_argument("--rotate", type=float, metavar="deg",
                                  help="旋转角度（顺时针）")
    transform_group.add_argument("--flip-h", action="store_true",
                                  help="水平翻转")
    transform_group.add_argument("--flip-v", action="store_true",
                                  help="垂直翻转")
    transform_group.add_argument("--crop", nargs=4, type=int,
                                  metavar=("L", "T", "R", "B"),
                                  help="裁剪 (左 上 右 下)")
    transform_group.add_argument("--no-auto-orient", action="store_true",
                                  help="不自动旋转（EXIF）")

    # 水印
    watermark_group = parser.add_argument_group("[水印选项]")
    watermark_group.add_argument("--watermark-text", metavar="TEXT",
                                  help="文字水印内容")
    watermark_group.add_argument("--watermark-font", metavar="PATH",
                                  help="水印字体文件路径")
    watermark_group.add_argument("--watermark-size", type=int, default=36,
                                  help="水印字号 (默认: 36)")
    watermark_group.add_argument("--watermark-color", default="255,255,255,128",
                                  help="水印颜色 R,G,B,A (默认: 255,255,255,128)")
    watermark_group.add_argument("--watermark-position",
                                  choices=["top-left", "top-right", "bottom-left",
                                           "bottom-right", "center", "tile"],
                                  default="bottom-right",
                                  help="水印位置 (默认: bottom-right)")
    watermark_group.add_argument("--watermark-image", metavar="PATH",
                                  help="图片水印路径")
    watermark_group.add_argument("--watermark-rotate", type=float, default=0,
                                  help="水印旋转角度")

    return parser.parse_args(argv)


def build_config(args: argparse.Namespace) -> BatchConfig:
    """从命令行参数构建配置对象"""
    config = BatchConfig()

    # 输入
    config.input_paths = [os.path.abspath(p) for p in args.input]
    config.recursive = args.recursive
    config.glob_pattern = args.glob

    # 输出
    config.output = OutputConfig(
        output_dir=os.path.abspath(args.output_dir) if args.output_dir else None,
        format=args.format.upper() if args.format else None,
        quality=min(100, max(1, args.quality)),
        overwrite=args.overwrite,
        suffix=args.suffix,
        rename=None,
    )

    # 重命名
    if args.rename_pattern:
        config.output.rename = RenameConfig(
            pattern=args.rename_pattern,
            prefix=args.rename_prefix,
            start_index=args.rename_start,
            digits=args.rename_digits,
        )

    # 缩放
    if args.resize:
        config.resize = ResizeConfig(
            width=int(args.resize[0]),
            height=int(args.resize[1]),
            fit_mode=args.fit,
            upsample=args.upsample,
        )
    elif args.resize_percent:
        config.resize = ResizeConfig(
            percent=args.resize_percent,
            keep_aspect_ratio=True,
            upsample=args.upsample,
        )
    elif args.resize_width:
        config.resize = ResizeConfig(
            width=args.resize_width,
            keep_aspect_ratio=True,
            upsample=args.upsample,
        )
    elif args.resize_height:
        config.resize = ResizeConfig(
            height=args.resize_height,
            keep_aspect_ratio=True,
            upsample=args.upsample,
        )

    # 滤镜
    has_filter = any([
        args.grayscale, args.sepia, args.invert,
        args.blur > 0, args.sharpen, args.edge_enhance,
        args.emboss, args.smooth,
        args.brightness != 1.0, args.contrast != 1.0,
        args.saturation != 1.0, args.sharpness != 1.0,
        args.beauty, args.pencil_sketch, args.oil_paint,
    ])
    if has_filter:
        config.filter = FilterConfig(
            grayscale=args.grayscale,
            sepia=args.sepia,
            invert=args.invert,
            blur_radius=args.blur,
            sharpen=args.sharpen,
            edge_enhance=args.edge_enhance,
            emboss=args.emboss,
            smooth=args.smooth,
            brightness=args.brightness,
            contrast=args.contrast,
            saturation=args.saturation,
            sharpness=args.sharpness,
            beauty=args.beauty,
            beauty_level=args.beauty_level,
            pencil_sketch=args.pencil_sketch,
            oil_paint=args.oil_paint,
            oil_paint_radius=args.oil_paint_radius,
        )

    # 变换
    config.rotate = args.rotate
    config.flip_horizontal = args.flip_h
    config.flip_vertical = args.flip_v
    if args.crop:
        config.crop_box = tuple(args.crop)
    config.auto_orient = not args.no_auto_orient

    # 水印
    has_watermark = args.watermark_text or args.watermark_image
    if has_watermark:
        color_parts = [int(x.strip()) for x in args.watermark_color.split(",")]
        if len(color_parts) < 3:
            color_parts = [255, 255, 255, 128]
        while len(color_parts) < 4:
            color_parts.append(255)

        config.watermark = WatermarkConfig(
            text=args.watermark_text,
            font_path=args.watermark_font,
            font_size=args.watermark_size,
            color=tuple(color_parts[:4]),
            position=args.watermark_position,
            image_path=args.watermark_image,
            rotation=args.watermark_rotate,
        )

    # 通用
    config.dry_run = args.dry_run

    return config


def main():
    """CLI入口"""
    args = parse_args()
    config = build_config(args)

    if not config.input_paths and not config.input_dir:
        print("[错误] 请指定输入文件或目录 (使用 -i 或 --input)")
        print("   使用 -h 查看帮助\n")
        print("示例:")
        print("  image-batch -i ./photos -o ./output --resize 800 600")
        print("  image-batch -i image.jpg --grayscale --format png")
        sys.exit(1)

    # 验证输入路径
    valid_paths = []
    for p in config.input_paths:
        if os.path.exists(p):
            valid_paths.append(p)
        else:
            print(f"[警告] 路径不存在: {p}")
    config.input_paths = valid_paths

    if not config.input_paths and not config.input_dir:
        print("[错误] 没有有效的输入路径")
        sys.exit(1)

    processor = ImageProcessor()
    processor.process(config)


if __name__ == "__main__":
    main()
