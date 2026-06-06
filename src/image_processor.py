#!/usr/bin/env python3
"""
Image Batch Processor - Core Image Processing Module
支持批量处理图片：缩放、格式转换、滤镜、水印、旋转、压缩等
"""

import os
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple, Callable, Union
from dataclasses import dataclass, field
from enum import Enum

from PIL import Image, ImageEnhance, ImageFilter, ImageDraw, ImageFont, ImageOps


class ImageFormat(str, Enum):
    """支持的图片格式"""
    JPEG = "JPEG"
    PNG = "PNG"
    BMP = "BMP"
    WEBP = "WEBP"
    TIFF = "TIFF"
    ICO = "ICO"
    GIF = "GIF"


SUPPORTED_INPUT_FORMATS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tiff", ".tif", ".ico", ".gif"}
SUPPORTED_OUTPUT_FORMATS = {fmt.value.lower(): fmt.value for fmt in ImageFormat}


@dataclass
class ResizeConfig:
    """缩放配置"""
    width: Optional[int] = None
    height: Optional[int] = None
    percent: Optional[float] = None  # 如 50 表示缩放到 50%
    keep_aspect_ratio: bool = True
    fit_mode: str = "contain"  # contain, cover, fill
    upsample: bool = False    # 是否允许放大


@dataclass
class FilterConfig:
    """滤镜配置"""
    grayscale: bool = False
    sepia: bool = False
    invert: bool = False
    blur_radius: float = 0.0
    sharpen: bool = False
    edge_enhance: bool = False
    emboss: bool = False
    smooth: bool = False
    brightness: float = 1.0      # 0.0 ~ 2.0
    contrast: float = 1.0        # 0.0 ~ 2.0
    saturation: float = 1.0      # 0.0 ~ 2.0
    sharpness: float = 1.0       # 0.0 ~ 2.0
    beauty: bool = False         # 美颜（皮肤磨皮）
    beauty_level: float = 1.0    # 美颜强度 0.5~3.0
    pencil_sketch: bool = False  # 铅笔画效果
    oil_paint: bool = False      # 油画效果
    oil_paint_radius: int = 3    # 油画笔触半径 1~8


@dataclass
class WatermarkConfig:
    """水印配置"""
    text: Optional[str] = None
    font_path: Optional[str] = None
    font_size: int = 36
    color: Tuple[int, int, int, int] = (255, 255, 255, 128)  # RGBA
    position: str = "bottom-right"  # top-left, top-right, bottom-left, bottom-right, center, tile
    margin: int = 20
    rotation: float = 0.0
    image_path: Optional[str] = None  # 图片水印路径


@dataclass
class RenameConfig:
    """重命名配置"""
    pattern: str = "{prefix}_{index:04d}{ext}"  # 支持 {prefix}, {index}, {original}, {ext}, {date}
    prefix: str = "image"
    start_index: int = 1
    digits: int = 4


@dataclass
class OutputConfig:
    """输出配置"""
    output_dir: Optional[str] = None
    format: Optional[str] = None        # 转换格式
    quality: int = 95                     # JPEG/WEBP 质量 1-100
    overwrite: bool = False
    suffix: str = ""                      # 输出文件后缀，如 "_edited"
    rename: Optional[RenameConfig] = None
    flatten_gif: bool = True             # GIF 只取第一帧


@dataclass
class BatchConfig:
    """完整批处理配置"""
    input_paths: List[str] = field(default_factory=list)
    input_dir: Optional[str] = None
    recursive: bool = False
    glob_pattern: str = "*"
    resize: Optional[ResizeConfig] = None
    filter: Optional[FilterConfig] = None
    watermark: Optional[WatermarkConfig] = None
    rotate: Optional[float] = None        # 旋转角度
    flip_horizontal: bool = False
    flip_vertical: bool = False
    crop_box: Optional[Tuple[int, int, int, int]] = None  # (left, top, right, bottom)
    auto_orient: bool = True              # 根据EXIF自动旋转
    output: OutputConfig = field(default_factory=OutputConfig)
    dry_run: bool = False                 # 仅预览不执行


class ImageProcessor:
    """核心图片处理器"""

    def __init__(self):
        self.statistics = {
            "processed": 0,
            "skipped": 0,
            "errors": 0,
            "error_details": [],
        }

    def collect_images(self, config: BatchConfig) -> List[Path]:
        """收集待处理的图片文件"""
        images = []

        # 直接指定的文件路径
        for path_str in config.input_paths:
            p = Path(path_str)
            if p.is_file() and p.suffix.lower() in SUPPORTED_INPUT_FORMATS:
                images.append(p)
            elif p.is_dir():
                images.extend(self._scan_directory(p, config.recursive, config.glob_pattern))

        # 指定的输入目录
        if config.input_dir:
            dir_path = Path(config.input_dir)
            if dir_path.is_dir():
                images.extend(self._scan_directory(dir_path, config.recursive, config.glob_pattern))

        # 去重并保持顺序
        seen = set()
        unique = []
        for img in images:
            if img not in seen:
                seen.add(img)
                unique.append(img)

        return unique

    def _scan_directory(self, directory: Path, recursive: bool, pattern: str) -> List[Path]:
        """扫描目录中的图片"""
        images = []
        if recursive:
            iterator = directory.rglob(pattern)
        else:
            iterator = directory.glob(pattern)

        for file_path in iterator:
            if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_INPUT_FORMATS:
                images.append(file_path)
        return sorted(images)

    def process(self, config: BatchConfig, progress_callback: Optional[Callable] = None) -> dict:
        """执行批量处理"""
        images = self.collect_images(config)
        total = len(images)

        if total == 0:
            print("[提示] 未找到匹配的图片文件")
            return self.statistics

        print(f"[信息] 找到 {total} 张图片，开始处理...\n")

        for idx, img_path in enumerate(images, 1):
            try:
                self._process_single(img_path, config, idx, total, progress_callback)
            except Exception as e:
                self.statistics["errors"] += 1
                self.statistics["error_details"].append(f"{img_path}: {str(e)}")
                print(f"  [错误] {img_path.name} - {e}")

        self._print_summary()
        return self.statistics

    def _process_single(self, img_path: Path, config: BatchConfig, idx: int, total: int, callback=None):
        """处理单张图片"""
        if callback:
            callback(idx, total, img_path)

        output_path = self._get_output_path(img_path, config, idx=idx)
        if output_path.exists() and not config.output.overwrite:
            self.statistics["skipped"] += 1
            print(f"  [跳过] (已存在): {img_path.name}")
            return

        output_path.parent.mkdir(parents=True, exist_ok=True)

        if config.dry_run:
            print(f"  [预览] {img_path.name} -> {output_path}")
            return

        # 打开图片
        img = Image.open(img_path)
        original_format = img.format or "PNG"

        # 自动旋转（EXIF）
        if config.auto_orient:
            try:
                img = ImageOps.exif_transpose(img) or img
            except Exception:
                pass

        # 如果是 GIF 且配置了 flatten，只取第一帧
        if img_path.suffix.lower() in (".gif",) and config.output.flatten_gif:
            img = img.convert("RGBA") if img.mode in ("RGBA", "P") else img.convert("RGB")

        # 确保图片模式支持所有操作
        if img.mode == "P":
            img = img.convert("RGBA") if img.info.get("transparency") else img.convert("RGB")
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")

        # 1. 裁剪
        if config.crop_box:
            img = img.crop(config.crop_box)

        # 2. 旋转
        if config.rotate:
            fill_color = (255, 255, 255, 0) if img.mode == "RGBA" else (255, 255, 255)
            img = img.rotate(config.rotate, expand=True, fillcolor=fill_color)

        # 3. 翻转
        if config.flip_horizontal:
            img = ImageOps.mirror(img)
        if config.flip_vertical:
            img = ImageOps.flip(img)

        # 4. 缩放
        if config.resize:
            img = self._apply_resize(img, config.resize)

        # 5. 滤镜
        if config.filter:
            img = self._apply_filters(img, config.filter)

        # 6. 水印
        if config.watermark:
            img = self._apply_watermark(img, config.watermark)

        # 7. 保存
        output_format = (config.output.format or original_format).upper()
        self._save_image(img, output_path, output_format, config.output.quality)

        self.statistics["processed"] += 1
        print(f"  [OK] {idx:>4d}/{total}  {img_path.name} -> {output_path.name}")

    def _apply_resize(self, img: Image.Image, cfg: ResizeConfig) -> Image.Image:
        """应用缩放"""
        orig_w, orig_h = img.size

        if cfg.percent:
            factor = cfg.percent / 100.0
            new_w = int(orig_w * factor)
            new_h = int(orig_h * factor)
        elif cfg.width and cfg.height:
            new_w, new_h = cfg.width, cfg.height
        elif cfg.width:
            ratio = cfg.width / orig_w if cfg.keep_aspect_ratio else 1
            new_w = cfg.width
            new_h = int(orig_h * ratio) if cfg.keep_aspect_ratio else orig_h
        elif cfg.height:
            ratio = cfg.height / orig_h if cfg.keep_aspect_ratio else 1
            new_h = cfg.height
            new_w = int(orig_w * ratio) if cfg.keep_aspect_ratio else orig_w
        else:
            return img

        # 检查是否允许放大
        if not cfg.upsample and (new_w > orig_w or new_h > orig_h):
            new_w = min(new_w, orig_w)
            new_h = min(new_h, orig_h)

        # 确保最小尺寸为1
        new_w = max(1, new_w)
        new_h = max(1, new_h)

        if cfg.fit_mode == "contain":
            img.thumbnail((new_w, new_h), Image.LANCZOS)
            # 创建画布填充
            if img.size != (new_w, new_h):
                canvas = Image.new("RGBA" if img.mode == "RGBA" else "RGB",
                                   (new_w, new_h), (255, 255, 255, 255))
                paste_x = (new_w - img.size[0]) // 2
                paste_y = (new_h - img.size[1]) // 2
                canvas.paste(img, (paste_x, paste_y))
                img = canvas
        elif cfg.fit_mode == "cover":
            # 先缩放再裁剪
            img = ImageOps.fit(img, (new_w, new_h), Image.LANCZOS)
        else:  # fill
            img = img.resize((new_w, new_h), Image.LANCZOS)

        return img

    def _apply_filters(self, img: Image.Image, cfg: FilterConfig) -> Image.Image:
        """应用滤镜"""
        # 基础调整
        if cfg.brightness != 1.0:
            img = ImageEnhance.Brightness(img).enhance(cfg.brightness)
        if cfg.contrast != 1.0:
            img = ImageEnhance.Contrast(img).enhance(cfg.contrast)
        if cfg.saturation != 1.0:
            img = ImageEnhance.Color(img).enhance(cfg.saturation)
        if cfg.sharpness != 1.0:
            img = ImageEnhance.Sharpness(img).enhance(cfg.sharpness)

        # 模糊
        if cfg.blur_radius > 0:
            img = img.filter(ImageFilter.GaussianBlur(radius=cfg.blur_radius))

        # PIL内置滤镜
        if cfg.sharpen:
            img = img.filter(ImageFilter.SHARPEN)
        if cfg.edge_enhance:
            img = img.filter(ImageFilter.EDGE_ENHANCE)
        if cfg.emboss:
            img = img.filter(ImageFilter.EMBOSS)
        if cfg.smooth:
            img = img.filter(ImageFilter.SMOOTH)

        # 灰度
        if cfg.grayscale:
            img = ImageOps.grayscale(img)
            if img.mode != "RGB":
                img = img.convert("RGB")

        # 反色
        if cfg.invert:
            if img.mode == "RGBA":
                r, g, b, a = img.split()
                rgb_img = Image.merge("RGB", (r, g, b))
                inverted = ImageOps.invert(rgb_img)
                r2, g2, b2 = inverted.split()
                img = Image.merge("RGBA", (r2, g2, b2, a))
            else:
                img = ImageOps.invert(img)

        # 怀旧(sepia)
        if cfg.sepia:
            if img.mode == "RGBA":
                img = img.convert("RGB")
            gray = ImageOps.grayscale(img)
            w, h = gray.size
            sepia_img = Image.new("RGB", (w, h))
            for x in range(w):
                for y in range(h):
                    g = gray.getpixel((x, y))
                    r = min(255, int(g * 1.2))
                    b = min(255, int(g * 0.8))
                    sepia_img.putpixel((x, y), (r, g, b))
            img = sepia_img

        # 美颜（皮肤磨皮）—— 双边滤波风格，保留边缘的同时平滑皮肤
        if cfg.beauty:
            img = self._apply_beauty(img, cfg.beauty_level)

        # 铅笔画效果
        if cfg.pencil_sketch:
            img = self._apply_pencil_sketch(img)

        # 油画效果
        if cfg.oil_paint:
            img = self._apply_oil_paint(img, cfg.oil_paint_radius)

        return img

    def _apply_beauty(self, img: Image.Image, level: float = 1.0) -> Image.Image:
        """
        美颜滤镜 —— 皮肤磨皮、柔化
        使用表面模糊（Surface Blur）思路：对亮度通道做选择性模糊，
        保留边缘同时平滑皮肤纹理。level 控制强度 (0.5~3.0)
        """
        if img.mode == "RGBA":
            img = img.convert("RGB")

        # 1. 转为 HSV，对 V（明度）通道做双边滤波风格的处理
        from PIL.ImageFilter import GaussianBlur

        # 方法：多层高斯模糊 + 边缘蒙版混合
        radius = max(1, int(5 * level))
        blur_img = img.filter(GaussianBlur(radius=radius))

        # 计算边缘蒙版（原图与模糊图的差异）
        import math
        w, h = img.size
        edge_mask = Image.new("L", (w, h))
        edge_pixels = []
        img_pixels = list(img.getdata())
        blur_pixels = list(blur_img.getdata())

        for y in range(h):
            for x in range(w):
                idx = y * w + x
                r1, g1, b1 = img_pixels[idx]
                r2, g2, b2 = blur_pixels[idx]
                # 计算像素差异作为边缘权重
                diff = abs(r1 - r2) + abs(g1 - g2) + abs(b1 - b2)
                diff = min(255, int(diff * 2.55 * level))
                edge_pixels.append(diff)

        edge_mask.putdata(edge_pixels)

        # 边缘区域保留原图细节，平滑区域用模糊图
        # 强度控制：level 越高，模糊权重越大
        blend_factor = min(0.9, 0.3 + level * 0.2)
        result = Image.new("RGB", (w, h))
        result_pixels = []
        for i in range(len(img_pixels)):
            edge_weight = edge_pixels[i] / 255.0
            # 边缘强的地方用原图，弱的地方用模糊图
            alpha = blend_factor * (1 - edge_weight)
            r = int(img_pixels[i][0] * (1 - alpha) + blur_pixels[i][0] * alpha)
            g = int(img_pixels[i][1] * (1 - alpha) + blur_pixels[i][1] * alpha)
            b = int(img_pixels[i][2] * (1 - alpha) + blur_pixels[i][2] * alpha)
            result_pixels.append((r, g, b))

        result.putdata(result_pixels)

        # 轻微提高亮度/对比度，让肤色更亮
        enhancer = ImageEnhance.Brightness(result)
        result = enhancer.enhance(1.05)
        enhancer = ImageEnhance.Contrast(result)
        result = enhancer.enhance(1.03)

        return result

    def _apply_pencil_sketch(self, img: Image.Image) -> Image.Image:
        """
        铅笔画效果
        原理：灰度图 → 反相 → 高斯模糊 → 颜色减淡混合
        """
        if img.mode == "RGBA":
            img = img.convert("RGB")

        # 灰度
        gray = ImageOps.grayscale(img)

        # 反相
        inverted = ImageOps.invert(gray)

        # 高斯模糊
        from PIL.ImageFilter import GaussianBlur
        blurred = inverted.filter(GaussianBlur(radius=7))

        # 颜色减淡混合（dodge）：C = min(A / (255 - B) * 255, 255)
        w, h = gray.size
        result = Image.new("L", (w, h))
        result_pixels = []
        gray_pixels = list(gray.getdata())
        blur_pixels = list(blurred.getdata())

        for i in range(len(gray_pixels)):
            g = gray_pixels[i]
            b = blur_pixels[i]
            if b == 255:
                result_pixels.append(255)
            else:
                val = int(g * 255 / (255 - b))
                result_pixels.append(min(255, val))

        result.putdata(result_pixels)

        # 轻微增强对比度让线条更清晰
        enhancer = ImageEnhance.Contrast(result)
        result = enhancer.enhance(1.2)

        # 返回 RGB 模式
        return result.convert("RGB")

    def _apply_oil_paint(self, img: Image.Image, radius: int = 3) -> Image.Image:
        """
        油画效果
        原理：对每个像素的邻域做颜色直方图统计，
        用出现次数最多的颜色作为该像素颜色。
        radius 控制笔触大小 (1~8)
        """
        if img.mode == "RGBA":
            img = img.convert("RGB")

        radius = max(1, min(8, radius))
        w, h = img.size
        img_pixels = list(img.getdata())
        result = Image.new("RGB", (w, h))
        result_pixels = [None] * (w * h)

        # 量化级别（减少颜色数增强油画感）
        levels = 4  # 将 0-255 量化为 4 个区间

        for cy in range(h):
            for cx in range(w):
                # 统计邻域内各量化颜色的出现次数
                hist = {}
                y_min = max(0, cy - radius)
                y_max = min(h - 1, cy + radius)
                x_min = max(0, cx - radius)
                x_max = min(w - 1, cx + radius)

                for y in range(y_min, y_max + 1):
                    for x in range(x_min, x_max + 1):
                        idx = y * w + x
                        r, g, b = img_pixels[idx]
                        # 量化
                        qr = r // (256 // levels)
                        qg = g // (256 // levels)
                        qb = b // (256 // levels)
                        key = (qr, qg, qb)
                        hist[key] = hist.get(key, 0) + 1

                # 找出出现次数最多的量化颜色
                max_count = 0
                best_key = (0, 0, 0)
                for key, count in hist.items():
                    if count > max_count:
                        max_count = count
                        best_key = key

                # 取该量化区间的中间值作为结果颜色
                step = 256 // levels
                out_r = best_key[0] * step + step // 2
                out_g = best_key[1] * step + step // 2
                out_b = best_key[2] * step + step // 2

                result_pixels[cy * w + cx] = (min(255, out_r), min(255, out_g), min(255, out_b))

        result.putdata(result_pixels)
        return result

    def _apply_watermark(self, img: Image.Image, cfg: WatermarkConfig) -> Image.Image:
        """应用水印"""
        watermark_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(watermark_layer)

        if cfg.text:
            # 加载字体
            try:
                if cfg.font_path and os.path.exists(cfg.font_path):
                    font = ImageFont.truetype(cfg.font_path, cfg.font_size)
                else:
                    font = ImageFont.load_default()
            except Exception:
                font = ImageFont.load_default()

            # 获取文本尺寸
            bbox = draw.textbbox((0, 0), cfg.text, font=font)
            text_w = bbox[2] - bbox[0]
            text_h = bbox[3] - bbox[1]

            if cfg.position == "tile":
                # 平铺水印
                spacing = cfg.margin + cfg.font_size
                for y in range(0, img.height, spacing):
                    for x in range(0, img.width, spacing):
                        draw.text((x, y), cfg.text, font=font, fill=cfg.color)
            else:
                # 单个位置
                pos = self._calc_position(img.size, (text_w, text_h), cfg.position, cfg.margin)
                draw.text(pos, cfg.text, font=font, fill=cfg.color)

        if cfg.image_path:
            try:
                wm_img = Image.open(cfg.image_path).convert("RGBA")
                # 调整水印大小
                wm_max_w = img.width // 4
                wm_max_h = img.height // 4
                wm_img.thumbnail((wm_max_w, wm_max_h), Image.LANCZOS)

                if cfg.position == "tile":
                    sw, sh = wm_img.size
                    for y in range(0, img.height, sh + cfg.margin):
                        for x in range(0, img.width, sw + cfg.margin):
                            watermark_layer.paste(wm_img, (x, y), wm_img)
                else:
                    pos = self._calc_position(img.size, wm_img.size, cfg.position, cfg.margin)
                    watermark_layer.paste(wm_img, pos, wm_img)
            except Exception as e:
                print(f"    [警告] 水印图片加载失败: {e}")

        # 旋转水印层
        if cfg.rotation != 0 and cfg.position != "tile":
            watermark_layer = watermark_layer.rotate(cfg.rotation, expand=False, center=(img.width//2, img.height//2))

        # 合并
        if img.mode == "RGBA":
            result = Image.alpha_composite(img, watermark_layer)
        else:
            img_rgba = img.convert("RGBA")
            result = Image.alpha_composite(img_rgba, watermark_layer)
            result = result.convert("RGB")

        return result

    def _calc_position(self, img_size: Tuple[int, int],
                       obj_size: Tuple[int, int],
                       position: str,
                       margin: int) -> Tuple[int, int]:
        """计算位置"""
        iw, ih = img_size
        ow, oh = obj_size
        margin = max(margin, 0)

        positions = {
            "top-left": (margin, margin),
            "top-right": (iw - ow - margin, margin),
            "center": ((iw - ow) // 2, (ih - oh) // 2),
            "bottom-left": (margin, ih - oh - margin),
            "bottom-right": (iw - ow - margin, ih - oh - margin),
        }
        return positions.get(position, positions["bottom-right"])

    def _get_output_path(self, img_path: Path, config: BatchConfig, idx: int = 1) -> Path:
        """计算输出文件路径"""
        output = config.output
        out_dir = Path(output.output_dir) if output.output_dir else img_path.parent

        # 重命名逻辑
        if output.rename:
            rc = output.rename
            index = rc.start_index + idx - 1
            ext = img_path.suffix
            if output.format:
                ext = "." + output.format.lower()
            new_name = rc.pattern.format(
                prefix=rc.prefix,
                index=index,
                original=img_path.stem,
                ext=ext
            )
            # 确保扩展名正确
            if not new_name.endswith(ext):
                new_name += ext
        else:
            stem = img_path.stem
            ext = img_path.suffix
            if output.format:
                ext = "." + output.format.lower()
            new_name = f"{stem}{output.suffix}{ext}"

        return out_dir / new_name

    def _save_image(self, img: Image.Image, output_path: Path, fmt: str, quality: int):
        """保存图片"""
        save_kwargs = {}

        if fmt in ("JPEG", "JPG"):
            save_kwargs["quality"] = quality
            save_kwargs["optimize"] = True
            if img.mode == "RGBA":
                img = img.convert("RGB")
        elif fmt == "PNG":
            save_kwargs["optimize"] = True
        elif fmt == "WEBP":
            save_kwargs["quality"] = quality
            save_kwargs["lossless"] = (quality > 90)
        elif fmt == "GIF":
            if img.mode != "P":
                img = img.convert("P", palette=Image.Palette.ADAPTIVE)

        img.save(output_path, format=fmt, **save_kwargs)

    def _print_summary(self):
        """打印处理摘要"""
        total = self.statistics["processed"] + self.statistics["skipped"] + self.statistics["errors"]
        print(f"\n{'='*50}")
        print(f"处理完成!")
        print(f"   [成功] {self.statistics['processed']} 张")
        print(f"   [跳过] {self.statistics['skipped']} 张")
        print(f"   [失败] {self.statistics['errors']} 张")
        if self.statistics["errors"] > 0:
            print(f"\n错误详情:")
            for err in self.statistics["error_details"]:
                print(f"   - {err}")
        print(f"{'='*50}")


def get_supported_formats_info() -> str:
    """获取支持的格式信息"""
    inputs = ", ".join(sorted(SUPPORTED_INPUT_FORMATS))
    outputs = ", ".join(sorted(SUPPORTED_OUTPUT_FORMATS.keys()))
    return f"输入: {inputs}\n输出: {outputs}"


if __name__ == "__main__":
    print("Image Batch Processor - 核心模块")
    print(get_supported_formats_info())
