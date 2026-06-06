#!/usr/bin/env python3
"""
Image Batch Processor - 图形界面 (GUI)
基于 tkinter 的桌面图片批处理工具
"""

import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser
from pathlib import Path
from typing import Optional

from PIL import Image, ImageTk

from .image_processor import (
    ImageProcessor, BatchConfig, ResizeConfig, FilterConfig,
    WatermarkConfig, OutputConfig, RenameConfig,
    SUPPORTED_INPUT_FORMATS
)


class ImageBatchGUI:
    """图片批处理GUI主窗口"""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("图片批处理工具 v2.0")
        self.root.geometry("960x720")
        self.root.minsize(800, 600)

        # 处理状态
        self.is_processing = False
        self.processing_thread: Optional[threading.Thread] = None
        self.processor = ImageProcessor()

        # 预览相关
        self.preview_image: Optional[ImageTk.PhotoImage] = None
        self.original_preview_img: Optional[Image.Image] = None  # 原图 PIL
        self.current_preview_path: Optional[str] = None          # 当前预览文件路径

        # 内置预设
        self.presets = {
            "默认": BatchConfig(),
            "网页缩略图": BatchConfig(
                resize=ResizeConfig(width=300, height=300, fit_mode="contain"),
                output=OutputConfig(suffix="_thumb", quality=85),
            ),
            "社交媒体": BatchConfig(
                resize=ResizeConfig(width=1200, height=630, fit_mode="cover"),
                output=OutputConfig(suffix="_social", quality=90),
            ),
            "灰度模式": BatchConfig(
                filter=FilterConfig(grayscale=True),
                output=OutputConfig(suffix="_bw"),
            ),
            "高清压缩": BatchConfig(
                resize=ResizeConfig(width=1920, upsample=False),
                output=OutputConfig(suffix="_compressed", quality=80),
            ),
        }

        self._build_ui()
        self._bind_events()

    def _build_ui(self):
        """构建界面"""
        # 主菜单
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        file_menu.add_command(label="添加图片...", command=self._add_files, accelerator="Ctrl+O")
        file_menu.add_command(label="添加目录...", command=self._add_directory, accelerator="Ctrl+D")
        file_menu.add_separator()
        file_menu.add_command(label="清空列表", command=self._clear_files)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.root.quit)

        preset_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="预设", menu=preset_menu)
        for name in self.presets:
            preset_menu.add_command(label=name, command=lambda n=name: self._load_preset(n))

        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        help_menu.add_command(label="关于", command=self._show_about)
        help_menu.add_command(label="支持的格式", command=self._show_formats)

        # 主布局：左右分栏
        main_paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_paned.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # ===== 左侧：设置面板 =====
        left_frame = ttk.Frame(main_paned)
        main_paned.add(left_frame, weight=2)

        # 创建 Notebook (标签页)
        notebook = ttk.Notebook(left_frame)
        notebook.pack(fill=tk.BOTH, expand=True)

        # ---- 标签1: 输入/输出 ----
        io_tab = ttk.Frame(notebook)
        notebook.add(io_tab, text=" 输入/输出 ")

        # 文件列表
        file_frame = ttk.LabelFrame(io_tab, text="待处理文件", padding=5)
        file_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        btn_frame = ttk.Frame(file_frame)
        btn_frame.pack(fill=tk.X, pady=(0, 5))
        ttk.Button(btn_frame, text="添加文件", command=self._add_files).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="添加目录", command=self._add_directory).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="清空", command=self._clear_files).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="移除选中", command=self._remove_selected).pack(side=tk.LEFT, padx=2)
        self.lbl_file_count = ttk.Label(btn_frame, text="共 0 张", anchor=tk.E)
        self.lbl_file_count.pack(side=tk.RIGHT, padx=5)

        list_frame = ttk.Frame(file_frame)
        list_frame.pack(fill=tk.BOTH, expand=True)

        scroll_y = ttk.Scrollbar(list_frame, orient=tk.VERTICAL)
        scroll_x = ttk.Scrollbar(list_frame, orient=tk.HORIZONTAL)

        self.file_listbox = tk.Listbox(
            list_frame,
            selectmode=tk.EXTENDED,
            yscrollcommand=scroll_y.set,
            xscrollcommand=scroll_x.set,
            font=("Consolas", 9),
        )
        scroll_y.config(command=self.file_listbox.yview)
        scroll_x.config(command=self.file_listbox.xview)

        self.file_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        scroll_x.pack(side=tk.BOTTOM, fill=tk.X)

        # 输出设置
        out_frame = ttk.LabelFrame(io_tab, text="输出设置", padding=5)
        out_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Label(out_frame, text="输出目录:").grid(row=0, column=0, sticky=tk.W, padx=5)
        self.out_dir_var = tk.StringVar()
        ttk.Entry(out_frame, textvariable=self.out_dir_var).grid(row=0, column=1, sticky=tk.EW, padx=5)
        ttk.Button(out_frame, text="浏览...", command=self._choose_output_dir).grid(row=0, column=2, padx=5)
        out_frame.columnconfigure(1, weight=1)

        ttk.Label(out_frame, text="输出格式:").grid(row=1, column=0, sticky=tk.W, padx=5)
        self.format_var = tk.StringVar(value="原格式")
        fmt_menu = ttk.Combobox(out_frame, textvariable=self.format_var,
                                 values=["原格式", "JPG", "PNG", "WEBP", "BMP", "TIFF"],
                                 state="readonly", width=15)
        fmt_menu.grid(row=1, column=1, sticky=tk.W, padx=5)

        ttk.Label(out_frame, text="质量:").grid(row=2, column=0, sticky=tk.W, padx=5)
        self.quality_var = tk.IntVar(value=95)
        quality_scale = ttk.Scale(out_frame, from_=1, to=100, orient=tk.HORIZONTAL,
                                   variable=self.quality_var, length=200)
        quality_scale.grid(row=2, column=1, sticky=tk.W, padx=5)
        self.quality_label = ttk.Label(out_frame, text="95")
        self.quality_label.grid(row=2, column=2, padx=5)

        self.overwrite_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(out_frame, text="覆盖已有文件", variable=self.overwrite_var).grid(
            row=3, column=1, sticky=tk.W, padx=5)

        ttk.Label(out_frame, text="后缀:").grid(row=4, column=0, sticky=tk.W, padx=5)
        self.suffix_var = tk.StringVar()
        ttk.Entry(out_frame, textvariable=self.suffix_var, width=15).grid(row=4, column=1, sticky=tk.W, padx=5)
        ttk.Label(out_frame, text='如 "_edited"', foreground="gray", font=("", 8)).grid(row=4, column=2, sticky=tk.W)

        # ---- 标签2: 缩放与变换 ----
        transform_tab = ttk.Frame(notebook)
        notebook.add(transform_tab, text=" 缩放与变换 ")

        # 缩放
        resize_frame = ttk.LabelFrame(transform_tab, text="缩放", padding=5)
        resize_frame.pack(fill=tk.X, padx=5, pady=5)

        self.resize_enabled = tk.BooleanVar(value=False)
        ttk.Checkbutton(resize_frame, text="启用缩放", variable=self.resize_enabled,
                         command=self._toggle_resize).grid(row=0, column=0, columnspan=3, sticky=tk.W)

        ttk.Label(resize_frame, text="宽度:").grid(row=1, column=0, sticky=tk.W, padx=5)
        self.resize_w_var = tk.StringVar()
        ttk.Entry(resize_frame, textvariable=self.resize_w_var, width=10).grid(row=1, column=1, sticky=tk.W)
        ttk.Label(resize_frame, text="px").grid(row=1, column=2, sticky=tk.W)

        ttk.Label(resize_frame, text="高度:").grid(row=2, column=0, sticky=tk.W, padx=5)
        self.resize_h_var = tk.StringVar()
        ttk.Entry(resize_frame, textvariable=self.resize_h_var, width=10).grid(row=2, column=1, sticky=tk.W)
        ttk.Label(resize_frame, text="px").grid(row=2, column=2, sticky=tk.W)

        ttk.Label(resize_frame, text="百分比:").grid(row=3, column=0, sticky=tk.W, padx=5)
        self.resize_pct_var = tk.StringVar()
        ttk.Entry(resize_frame, textvariable=self.resize_pct_var, width=10).grid(row=3, column=1, sticky=tk.W)
        ttk.Label(resize_frame, text="%").grid(row=3, column=2, sticky=tk.W)

        ttk.Label(resize_frame, text="适应模式:").grid(row=4, column=0, sticky=tk.W, padx=5)
        self.fit_var = tk.StringVar(value="contain")
        fit_menu = ttk.Combobox(resize_frame, textvariable=self.fit_var,
                                 values=["contain", "cover", "fill"],
                                 state="readonly", width=10)
        fit_menu.grid(row=4, column=1, sticky=tk.W)

        self.upsample_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(resize_frame, text="允许放大", variable=self.upsample_var).grid(
            row=5, column=0, columnspan=3, sticky=tk.W, padx=5)

        # 变换
        rotate_frame = ttk.LabelFrame(transform_tab, text="变换", padding=5)
        rotate_frame.pack(fill=tk.X, padx=5, pady=5)

        ttk.Label(rotate_frame, text="旋转:").grid(row=0, column=0, sticky=tk.W, padx=5)
        self.rotate_var = tk.StringVar()
        rotate_spin = ttk.Spinbox(rotate_frame, from_=-360, to=360, textvariable=self.rotate_var,
                                   width=8)
        rotate_spin.grid(row=0, column=1, sticky=tk.W)
        ttk.Label(rotate_frame, text="°").grid(row=0, column=2, sticky=tk.W)

        self.flip_h_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(rotate_frame, text="水平翻转", variable=self.flip_h_var).grid(
            row=1, column=0, columnspan=2, sticky=tk.W, padx=5)

        self.flip_v_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(rotate_frame, text="垂直翻转", variable=self.flip_v_var).grid(
            row=2, column=0, columnspan=2, sticky=tk.W, padx=5)

        # 裁剪
        crop_frame = ttk.LabelFrame(transform_tab, text="裁剪 (左 上 右 下)", padding=5)
        crop_frame.pack(fill=tk.X, padx=5, pady=5)

        self.crop_enabled = tk.BooleanVar(value=False)
        ttk.Checkbutton(crop_frame, text="启用裁剪", variable=self.crop_enabled,
                         command=self._toggle_crop).grid(row=0, column=0, columnspan=4, sticky=tk.W)

        for i, (label, var) in enumerate(zip(
            ["左:", "上:", "右:", "下:"],
            [tk.StringVar() for _ in range(4)]
        )):
            setattr(self, f"crop_{['l','t','r','b'][i]}_var", var)
            ttk.Label(crop_frame, text=label).grid(row=1, column=i*2, padx=5, pady=2)
            ttk.Entry(crop_frame, textvariable=var, width=8).grid(row=1, column=i*2+1, padx=2)

        # ---- 标签3: 滤镜与水印 ----
        filter_tab = ttk.Frame(notebook)
        notebook.add(filter_tab, text=" 滤镜与水印 ")

        # 滤镜
        filter_frame = ttk.LabelFrame(filter_tab, text="滤镜效果", padding=5)
        filter_frame.pack(fill=tk.X, padx=5, pady=5)

        self.filter_vars = {}
        filters = [
            ("grayscale", "灰度化"),
            ("sepia", "怀旧色调"),
            ("invert", "反色"),
            ("sharpen", "锐化"),
            ("edge_enhance", "边缘增强"),
            ("emboss", "浮雕效果"),
            ("smooth", "平滑"),
            ("beauty", "美颜"),
            ("pencil_sketch", "铅笔画"),
            ("oil_paint", "油画"),
        ]
        for i, (key, label) in enumerate(filters):
            var = tk.BooleanVar(value=False)
            self.filter_vars[key] = var
            ttk.Checkbutton(filter_frame, text=label, variable=var).grid(
                row=i//3, column=i%3, sticky=tk.W, padx=15, pady=2)

        # 滑动调节
        adj_frame = ttk.Frame(filter_tab)
        adj_frame.pack(fill=tk.X, padx=10, pady=5)

        self.adj_vars = {}
        for i, (key, label, default) in enumerate([
            ("brightness", "亮度", 1.0),
            ("contrast", "对比度", 1.0),
            ("saturation", "饱和度", 1.0),
            ("sharpness", "锐度", 1.0),
            ("blur", "模糊半径", 0.0),
        ]):
            ttk.Label(adj_frame, text=f"{label}:").grid(row=i, column=0, sticky=tk.W, padx=5)
            var = tk.DoubleVar(value=default)
            self.adj_vars[key] = var
            scale = ttk.Scale(adj_frame, from_=0.0, to=2.0 if key != "blur" else 10.0,
                               variable=var, orient=tk.HORIZONTAL, length=150,
                               command=lambda v, k=key: self._update_adj_label(k))
            scale.grid(row=i, column=1, sticky=tk.W, padx=5)
            label_var = tk.StringVar(value=str(default))
            setattr(self, f"adj_{key}_label", ttk.Label(adj_frame, textvariable=label_var, width=6))
            getattr(self, f"adj_{key}_label").grid(row=i, column=2, padx=5)
            setattr(self, f"adj_{key}_var", label_var)

        # 特殊滤镜参数
        special_frame = ttk.Frame(filter_tab)
        special_frame.pack(fill=tk.X, padx=10, pady=2)

        ttk.Label(special_frame, text="美颜强度:").grid(row=0, column=0, sticky=tk.W, padx=5)
        self.beauty_level_var = tk.DoubleVar(value=1.0)
        beauty_scale = ttk.Scale(special_frame, from_=0.5, to=3.0,
                                  variable=self.beauty_level_var, orient=tk.HORIZONTAL,
                                  length=120, command=lambda v: self._beauty_level_label_var.set(f"{self.beauty_level_var.get():.1f}"))
        beauty_scale.grid(row=0, column=1, sticky=tk.W, padx=5)
        self._beauty_level_label_var = tk.StringVar(value="1.0")
        ttk.Label(special_frame, textvariable=self._beauty_level_label_var, width=5).grid(row=0, column=2, padx=5)

        ttk.Label(special_frame, text="油画半径:").grid(row=1, column=0, sticky=tk.W, padx=5)
        self.oil_radius_var = tk.IntVar(value=3)
        oil_spin = ttk.Spinbox(special_frame, from_=1, to=8, textvariable=self.oil_radius_var, width=5)
        oil_spin.grid(row=1, column=1, sticky=tk.W, padx=5)
        ttk.Label(special_frame, text="px").grid(row=1, column=2, sticky=tk.W)

        # 水印
        wm_frame = ttk.LabelFrame(filter_tab, text="水印", padding=5)
        wm_frame.pack(fill=tk.X, padx=5, pady=5)

        self.wm_enabled = tk.BooleanVar(value=False)
        ttk.Checkbutton(wm_frame, text="添加水印", variable=self.wm_enabled,
                         command=self._toggle_watermark).grid(row=0, column=0, columnspan=3, sticky=tk.W)

        ttk.Label(wm_frame, text="文字水印:").grid(row=1, column=0, sticky=tk.W, padx=5)
        self.wm_text_var = tk.StringVar(value="©2024")
        ttk.Entry(wm_frame, textvariable=self.wm_text_var, width=20).grid(row=1, column=1, sticky=tk.W, padx=5)

        ttk.Label(wm_frame, text="字号:").grid(row=2, column=0, sticky=tk.W, padx=5)
        self.wm_size_var = tk.IntVar(value=36)
        ttk.Spinbox(wm_frame, from_=8, to=200, textvariable=self.wm_size_var, width=8).grid(
            row=2, column=1, sticky=tk.W, padx=5)

        ttk.Label(wm_frame, text="位置:").grid(row=3, column=0, sticky=tk.W, padx=5)
        self.wm_pos_var = tk.StringVar(value="bottom-right")
        wm_pos_menu = ttk.Combobox(wm_frame, textvariable=self.wm_pos_var,
                                    values=["top-left", "top-right", "bottom-left",
                                            "bottom-right", "center", "tile"],
                                    state="readonly", width=15)
        wm_pos_menu.grid(row=3, column=1, sticky=tk.W, padx=5)

        self.wm_color_var = tk.StringVar(value="255,255,255,128")
        color_frame = ttk.Frame(wm_frame)
        color_frame.grid(row=4, column=0, columnspan=3, sticky=tk.W, padx=5, pady=5)
        ttk.Label(color_frame, text="颜色:").pack(side=tk.LEFT)
        self.wm_color_btn = tk.Button(color_frame, text="选择颜色",
                                       command=self._choose_wm_color, bg="white", width=10)
        self.wm_color_btn.pack(side=tk.LEFT, padx=5)

        ttk.Label(wm_frame, text="图片水印:").grid(row=5, column=0, sticky=tk.W, padx=5)
        self.wm_img_var = tk.StringVar()
        ttk.Entry(wm_frame, textvariable=self.wm_img_var, width=20).grid(row=5, column=1, sticky=tk.W, padx=5)
        ttk.Button(wm_frame, text="浏览...", command=self._choose_wm_image).grid(row=5, column=2, padx=5)

        ttk.Label(wm_frame, text="旋转:").grid(row=6, column=0, sticky=tk.W, padx=5)
        self.wm_rotate_var = tk.StringVar(value="0")
        ttk.Spinbox(wm_frame, from_=-360, to=360, textvariable=self.wm_rotate_var, width=8).grid(
            row=6, column=1, sticky=tk.W, padx=5)
        ttk.Label(wm_frame, text="°").grid(row=6, column=2, sticky=tk.W)

        # ---- 标签4: 重命名 ----
        rename_tab = ttk.Frame(notebook)
        notebook.add(rename_tab, text=" 重命名 ")

        rename_frame = ttk.LabelFrame(rename_tab, text="批量重命名", padding=10)
        rename_frame.pack(fill=tk.X, padx=10, pady=10)

        self.rename_enabled = tk.BooleanVar(value=False)
        ttk.Checkbutton(rename_frame, text="启用批量重命名", variable=self.rename_enabled).grid(
            row=0, column=0, columnspan=3, sticky=tk.W)

        ttk.Label(rename_frame, text="命名模式:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.rename_pattern_var = tk.StringVar(value="{prefix}_{index:04d}{ext}")
        ttk.Entry(rename_frame, textvariable=self.rename_pattern_var, width=40).grid(
            row=1, column=1, columnspan=2, sticky=tk.EW, padx=5)
        rename_frame.columnconfigure(1, weight=1)

        ttk.Label(rename_frame, text="可用变量:").grid(row=2, column=0, sticky=tk.W, pady=2)
        ttk.Label(rename_frame,
                   text="{prefix}前缀 | {index}编号 | {original}原名 | {ext}扩展名",
                   foreground="gray").grid(row=2, column=1, columnspan=2, sticky=tk.W, padx=5)

        ttk.Label(rename_frame, text="前缀:").grid(row=3, column=0, sticky=tk.W, pady=5)
        self.rename_prefix_var = tk.StringVar(value="image")
        ttk.Entry(rename_frame, textvariable=self.rename_prefix_var, width=20).grid(
            row=3, column=1, sticky=tk.W, padx=5)

        ttk.Label(rename_frame, text="起始编号:").grid(row=4, column=0, sticky=tk.W, pady=5)
        self.rename_start_var = tk.IntVar(value=1)
        ttk.Spinbox(rename_frame, from_=0, to=9999, textvariable=self.rename_start_var, width=10).grid(
            row=4, column=1, sticky=tk.W, padx=5)

        # 预览
        preview_frame = ttk.LabelFrame(rename_tab, text="预览效果", padding=5)
        preview_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.rename_preview_text = tk.Text(preview_frame, height=8, font=("Consolas", 10))
        self.rename_preview_text.pack(fill=tk.BOTH, expand=True)
        ttk.Button(preview_frame, text="预览重命名", command=self._preview_rename).pack(pady=5)

        # ===== 右侧：预览面板 =====
        right_frame = ttk.Frame(main_paned)
        main_paned.add(right_frame, weight=1)

        # 预览图片
        preview_label_frame = ttk.LabelFrame(right_frame, text="图片预览", padding=5)
        preview_label_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.preview_canvas = tk.Canvas(preview_label_frame, bg="#2d2d2d", highlightthickness=0)
        self.preview_canvas.pack(fill=tk.BOTH, expand=True)

        self.preview_info_var = tk.StringVar(value="选择图片预览")
        info_label = ttk.Label(preview_label_frame, textvariable=self.preview_info_var,
                               foreground="#888888", font=("", 9))
        info_label.pack(pady=2)

        # 预览控制按钮
        preview_btn_frame = ttk.Frame(preview_label_frame)
        preview_btn_frame.pack(fill=tk.X, pady=2)
        self.preview_btn = ttk.Button(preview_btn_frame, text="▶ 应用设置到预览",
                                       command=self._update_preview)
        self.preview_btn.pack(side=tk.LEFT, padx=2)
        self.auto_preview_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(preview_btn_frame, text="自动更新",
                         variable=self.auto_preview_var).pack(side=tk.LEFT, padx=5)

        # 进度
        progress_frame = ttk.LabelFrame(right_frame, text="处理进度", padding=5)
        progress_frame.pack(fill=tk.X, padx=5, pady=5)

        self.progress_var = tk.DoubleVar(value=0.0)
        self.progress_bar = ttk.Progressbar(progress_frame, variable=self.progress_var,
                                             maximum=100, length=200)
        self.progress_bar.pack(fill=tk.X, pady=5)

        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(progress_frame, textvariable=self.status_var, foreground="blue").pack()

        self.log_text = tk.Text(progress_frame, height=6, font=("Consolas", 9), state=tk.DISABLED)
        self.log_text.pack(fill=tk.BOTH, expand=True, pady=5)

        # 操作按钮
        btn_frame_main = ttk.Frame(right_frame)
        btn_frame_main.pack(fill=tk.X, padx=5, pady=5)

        self.process_btn = ttk.Button(btn_frame_main, text=">> 开始处理",
                                       command=self._start_processing, style="Accent.TButton")
        self.process_btn.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=2)

        ttk.Button(btn_frame_main, text="清空日志", command=self._clear_log).pack(
            side=tk.RIGHT, padx=2)

        # 样式
        style = ttk.Style()
        style.configure("Accent.TButton", font=("", 12, "bold"), foreground="green")

    def _bind_events(self):
        """绑定事件"""
        self.file_listbox.bind("<<ListboxSelect>>", self._on_file_select)
        self.preview_canvas.bind("<Configure>", self._on_canvas_resize)

        # 质量标签更新
        self.quality_var.trace_add("write", lambda *a: self.quality_label.config(
            text=str(self.quality_var.get())))

        # 自动预览：绑定各控件的变更事件
        self._bind_preview_events()

    def _bind_preview_events(self):
        """绑定所有会触发预览更新的控件事件"""
        # 缩放
        self.resize_enabled.trace_add("write", lambda *a: self._auto_preview())
        for var in [self.resize_w_var, self.resize_h_var, self.resize_pct_var]:
            var.trace_add("write", lambda *a: self._auto_preview())
        self.fit_var.trace_add("write", lambda *a: self._auto_preview())
        self.upsample_var.trace_add("write", lambda *a: self._auto_preview())

        # 变换
        self.rotate_var.trace_add("write", lambda *a: self._auto_preview())
        self.flip_h_var.trace_add("write", lambda *a: self._auto_preview())
        self.flip_v_var.trace_add("write", lambda *a: self._auto_preview())
        self.crop_enabled.trace_add("write", lambda *a: self._auto_preview())
        for v in ['l', 't', 'r', 'b']:
            var = getattr(self, f'crop_{v}_var', None)
            if var:
                var.trace_add("write", lambda *a: self._auto_preview())

        # 滤镜
        for var in self.filter_vars.values():
            var.trace_add("write", lambda *a: self._auto_preview())
        for var in self.adj_vars.values():
            var.trace_add("write", lambda *a: self._auto_preview())

        # 特殊滤镜参数
        self.beauty_level_var.trace_add("write", lambda *a: self._auto_preview())
        self.oil_radius_var.trace_add("write", lambda *a: self._auto_preview())

        # 水印
        self.wm_enabled.trace_add("write", lambda *a: self._auto_preview())
        self.wm_text_var.trace_add("write", lambda *a: self._auto_preview())
        self.wm_size_var.trace_add("write", lambda *a: self._auto_preview())
        self.wm_pos_var.trace_add("write", lambda *a: self._auto_preview())
        self.wm_color_var.trace_add("write", lambda *a: self._auto_preview())
        self.wm_img_var.trace_add("write", lambda *a: self._auto_preview())
        self.wm_rotate_var.trace_add("write", lambda *a: self._auto_preview())

    def _auto_preview(self):
        """自动预览（如果开启自动更新）"""
        if self.auto_preview_var.get() and self.original_preview_img is not None:
            # 使用 after 防止频繁触发
            if hasattr(self, '_preview_timer'):
                self.root.after_cancel(self._preview_timer)
            self._preview_timer = self.root.after(300, self._update_preview)

    def _toggle_resize(self):
        """切换缩放选项状态"""
        self._auto_preview()

    def _toggle_crop(self):
        """切换裁剪选项状态"""
        self._auto_preview()

    def _toggle_watermark(self):
        """切换水印选项状态"""
        self._auto_preview()

    def _update_adj_label(self, key: str):
        """更新调节标签"""
        var = self.adj_vars[key]
        label_var = getattr(self, f"adj_{key}_var")
        label_var.set(f"{var.get():.2f}")

    def _add_files(self):
        """添加文件"""
        files = filedialog.askopenfilenames(
            title="选择图片文件",
            filetypes=[
                ("所有图片", " *.jpg *.jpeg *.png *.bmp *.webp *.tiff *.tif *.ico *.gif"),
                ("JPEG", " *.jpg *.jpeg"),
                ("PNG", " *.png"),
                ("WebP", " *.webp"),
                ("BMP", " *.bmp"),
                ("TIFF", " *.tiff *.tif"),
                ("所有文件", "*.*"),
            ]
        )
        for f in files:
            if f not in self.file_listbox.get(0, tk.END):
                self.file_listbox.insert(tk.END, f)
        self._update_file_count()

    def _add_directory(self):
        """添加目录"""
        directory = filedialog.askdirectory(title="选择图片目录")
        if directory:
            count = 0
            for f in sorted(Path(directory).iterdir()):
                if f.suffix.lower() in SUPPORTED_INPUT_FORMATS:
                    path_str = str(f)
                    if path_str not in self.file_listbox.get(0, tk.END):
                        self.file_listbox.insert(tk.END, path_str)
                        count += 1
            self._update_file_count()
            if count > 0:
                self._log(f"[导入] 从 {directory} 添加了 {count} 张图片")

    def _remove_selected(self):
        """移除选中文件"""
        selected = self.file_listbox.curselection()
        for i in reversed(selected):
            self.file_listbox.delete(i)
        self._update_file_count()

    def _clear_files(self):
        """清空文件列表"""
        self.file_listbox.delete(0, tk.END)
        self._update_file_count()

    def _update_file_count(self):
        """更新文件计数"""
        count = self.file_listbox.size()
        self.lbl_file_count.config(text=f"共 {count} 张")

    def _choose_output_dir(self):
        """选择输出目录"""
        directory = filedialog.askdirectory(title="选择输出目录")
        if directory:
            self.out_dir_var.set(directory)

    def _choose_wm_color(self):
        """选择水印颜色"""
        color = colorchooser.askcolor(title="选择水印颜色", initialcolor="#ffffff")
        if color[0]:
            r, g, b = [int(c) for c in color[0]]
            self.wm_color_var.set(f"{r},{g},{b},128")
            hex_color = f"#{r:02x}{g:02x}{b:02x}"
            self.wm_color_btn.config(bg=hex_color)

    def _choose_wm_image(self):
        """选择水印图片"""
        file = filedialog.askopenfilename(
            title="选择水印图片",
            filetypes=[("图片文件", " *.png *.jpg *.jpeg *.bmp *.gif")]
        )
        if file:
            self.wm_img_var.set(file)

    def _on_file_select(self, event):
        """文件选择事件 - 更新预览"""
        selected = self.file_listbox.curselection()
        if not selected:
            return

        file_path = self.file_listbox.get(selected[0])
        try:
            # 打开原图并保存
            self.original_preview_img = Image.open(file_path).copy()
            self.current_preview_path = file_path

            # 显示原图信息
            img_info = self.original_preview_img
            self.preview_info_var.set(
                f"{os.path.basename(file_path)}  |  {img_info.size[0]} x {img_info.size[1]} px  |  {img_info.format}"
            )

            # 显示预览
            self._render_preview(img_info)

        except Exception as e:
            self.preview_info_var.set(f"无法预览: {e}")
            self.original_preview_img = None

    def _on_canvas_resize(self, event):
        """画布大小变化时重绘预览"""
        if self.original_preview_img is not None:
            # 如果开启了自动预览，重新生成效果图；否则显示原图
            if self.auto_preview_var.get():
                self._update_preview()
            else:
                self._render_preview(self.original_preview_img)

    def _update_preview(self):
        """根据当前设置生成效果预览"""
        if self.original_preview_img is None:
            return

        try:
            config = self._build_config_from_ui()
            processor = ImageProcessor()

            # 复制原图
            img = self.original_preview_img.copy()

            # 应用变换（简化版预览）
            if config.auto_orient:
                try:
                    from PIL import ImageOps
                    img = ImageOps.exif_transpose(img) or img
                except Exception:
                    pass

            if img.mode == "P":
                img = img.convert("RGBA") if img.info.get("transparency") else img.convert("RGB")
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGB")

            # 预览裁剪（用绿色框示意，不实际裁剪）
            if config.crop_box:
                l, t, r, b = config.crop_box
                if r > l and b > t:
                    from PIL import ImageDraw
                    # 半透明遮罩
                    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
                    draw_overlay = ImageDraw.Draw(overlay)
                    draw_overlay.rectangle([0, 0, img.width, t], (0, 0, 0, 160))
                    draw_overlay.rectangle([0, b, img.width, img.height], (0, 0, 0, 160))
                    draw_overlay.rectangle([0, t, l, b], (0, 0, 0, 160))
                    draw_overlay.rectangle([r, t, img.width, b], (0, 0, 0, 160))
                    if img.mode == "RGBA":
                        img = Image.alpha_composite(img, overlay)
                    else:
                        img_rgba = img.convert("RGBA")
                        img_rgba = Image.alpha_composite(img_rgba, overlay)
                        img = img_rgba.convert("RGB")
                    # 绿色裁剪框
                    draw = ImageDraw.Draw(img)
                    draw.rectangle([l, t, r, b], outline=(0, 255, 0), width=2)

            # 旋转
            if config.rotate:
                fill_color = (128, 128, 128)
                img = img.rotate(config.rotate, expand=True, fillcolor=fill_color)

            # 翻转
            if config.flip_horizontal:
                from PIL import ImageOps as IOps
                img = IOps.mirror(img)
            if config.flip_vertical:
                from PIL import ImageOps as IOps
                img = IOps.flip(img)

            # 缩放
            if config.resize:
                img = processor._apply_resize(img, config.resize)

            # 滤镜
            if config.filter:
                img = processor._apply_filters(img, config.filter)

            # 水印
            if config.watermark:
                img = processor._apply_watermark(img, config.watermark)

            self._render_preview(img)

        except Exception as e:
            self.preview_info_var.set(f"预览生成失败: {e}")
            import traceback
            traceback.print_exc()

    def _render_preview(self, img: Image.Image):
        """在画布上渲染预览图，自适应大小"""
        try:
            canvas_w = self.preview_canvas.winfo_width()
            canvas_h = self.preview_canvas.winfo_height()
        except Exception:
            canvas_w, canvas_h = 300, 300

        # 留边距
        canvas_w = max(canvas_w - 10, 50)
        canvas_h = max(canvas_h - 10, 50)

        # 等比缩放，使图片填满画布尽可能大的区域
        img_w, img_h = img.size
        scale = min(canvas_w / img_w, canvas_h / img_h, 2.0)  # 最大放大2倍
        new_w = int(img_w * scale)
        new_h = int(img_h * scale)

        if new_w < img_w or new_h < img_h or scale > 1.0:
            img_resized = img.resize((new_w, new_h), Image.LANCZOS)
        else:
            img_resized = img

        self.preview_image = ImageTk.PhotoImage(img_resized)
        self.preview_canvas.delete("all")

        # 居中显示
        cx = canvas_w // 2 + 5
        cy = canvas_h // 2 + 5
        self.preview_canvas.create_image(cx, cy, image=self.preview_image, anchor=tk.CENTER)

        # 显示尺寸信息覆盖
        info_text = f"{img_w} x {img_h} px"
        self.preview_info_var.set(
            f"{os.path.basename(self.current_preview_path) if self.current_preview_path else ''}  |  {info_text}"
        )

    def _build_config_from_ui(self) -> BatchConfig:
        """从UI构建配置"""
        config = BatchConfig()

        # 文件列表
        config.input_paths = list(self.file_listbox.get(0, tk.END))

        # 输出
        fmt = self.format_var.get()
        output_config = OutputConfig(
            output_dir=self.out_dir_var.get() or None,
            format=None if fmt == "原格式" else fmt,
            quality=self.quality_var.get(),
            overwrite=self.overwrite_var.get(),
            suffix=self.suffix_var.get() if hasattr(self, 'suffix_var') else "",
        )

        # 重命名
        if self.rename_enabled.get():
            output_config.rename = RenameConfig(
                pattern=self.rename_pattern_var.get(),
                prefix=self.rename_prefix_var.get(),
                start_index=self.rename_start_var.get(),
            )

        config.output = output_config

        # 缩放
        if self.resize_enabled.get():
            w_str = self.resize_w_var.get().strip()
            h_str = self.resize_h_var.get().strip()
            pct_str = self.resize_pct_var.get().strip()

            if pct_str:
                try:
                    config.resize = ResizeConfig(
                        percent=float(pct_str),
                        fit_mode=self.fit_var.get(),
                        upsample=self.upsample_var.get(),
                    )
                except ValueError:
                    pass
            elif w_str and h_str:
                try:
                    config.resize = ResizeConfig(
                        width=int(w_str), height=int(h_str),
                        fit_mode=self.fit_var.get(),
                        upsample=self.upsample_var.get(),
                    )
                except ValueError:
                    pass
            elif w_str:
                try:
                    config.resize = ResizeConfig(
                        width=int(w_str),
                        keep_aspect_ratio=True,
                        upsample=self.upsample_var.get(),
                    )
                except ValueError:
                    pass

        # 滤镜
        has_filter = any(v.get() for v in self.filter_vars.values()) or \
                     any(v.get() != 1.0 for k, v in self.adj_vars.items() if k != "blur") or \
                     self.adj_vars["blur"].get() > 0

        if has_filter:
            config.filter = FilterConfig(
                grayscale=self.filter_vars["grayscale"].get(),
                sepia=self.filter_vars["sepia"].get(),
                invert=self.filter_vars["invert"].get(),
                sharpen=self.filter_vars["sharpen"].get(),
                edge_enhance=self.filter_vars["edge_enhance"].get(),
                emboss=self.filter_vars["emboss"].get(),
                smooth=self.filter_vars["smooth"].get(),
                brightness=self.adj_vars["brightness"].get(),
                contrast=self.adj_vars["contrast"].get(),
                saturation=self.adj_vars["saturation"].get(),
                sharpness=self.adj_vars["sharpness"].get(),
                blur_radius=self.adj_vars["blur"].get(),
                beauty=self.filter_vars.get("beauty", tk.BooleanVar(value=False)).get(),
                beauty_level=self.beauty_level_var.get(),
                pencil_sketch=self.filter_vars.get("pencil_sketch", tk.BooleanVar(value=False)).get(),
                oil_paint=self.filter_vars.get("oil_paint", tk.BooleanVar(value=False)).get(),
                oil_paint_radius=self.oil_radius_var.get(),
            )

        # 变换
        try:
            config.rotate = float(self.rotate_var.get()) if self.rotate_var.get() else None
        except ValueError:
            pass
        config.flip_horizontal = self.flip_h_var.get()
        config.flip_vertical = self.flip_v_var.get()

        # 裁剪
        if self.crop_enabled.get():
            try:
                config.crop_box = (
                    int(self.crop_l_var.get()),
                    int(self.crop_t_var.get()),
                    int(self.crop_r_var.get()),
                    int(self.crop_b_var.get()),
                )
            except (ValueError, AttributeError):
                pass

        # 水印
        if self.wm_enabled.get():
            try:
                color_parts = [int(x.strip()) for x in self.wm_color_var.get().split(",")]
            except (ValueError, AttributeError):
                color_parts = [255, 255, 255, 128]
            while len(color_parts) < 4:
                color_parts.append(255)

            config.watermark = WatermarkConfig(
                text=self.wm_text_var.get() or None,
                font_size=self.wm_size_var.get(),
                color=tuple(color_parts[:4]),
                position=self.wm_pos_var.get(),
                image_path=self.wm_img_var.get() or None,
                rotation=float(self.wm_rotate_var.get() or 0),
            )

        return config

    def _start_processing(self):
        """开始处理"""
        if self.is_processing:
            return

        # 验证
        if self.file_listbox.size() == 0:
            messagebox.showwarning("提示", "请先添加要处理的图片文件！")
            return

        self.is_processing = True
        self.process_btn.config(text="处理中...", state=tk.DISABLED)
        self._clear_log()

        def process_task():
            try:
                config = self._build_config_from_ui()

                def progress_callback(current, total, img_path):
                    pct = (current / total) * 100
                    self.root.after(0, lambda: self.progress_var.set(pct))
                    self.root.after(0, lambda: self.progress_bar.update())
                    self.root.after(0, lambda: self.status_var.set(
                        f"处理中: {current}/{total} - {img_path.name}"))

                self.processor.process(config, progress_callback)

                self.root.after(0, lambda: self.status_var.set("处理完成！"))
                self.root.after(0, lambda: self._log("所有图片处理完成！"))
                self.root.after(0, lambda: messagebox.showinfo("完成", "图片批处理完成！"))

            except Exception as e:
                self.root.after(0, lambda: self.status_var.set(f"处理出错: {e}"))
                self.root.after(0, lambda: self._log(f"错误: {e}"))
            finally:
                self.is_processing = False
                self.root.after(0, lambda: self.process_btn.config(
                    text=">> 开始处理", state=tk.NORMAL))
                self.root.after(0, lambda: self.progress_var.set(0))

        thread = threading.Thread(target=process_task, daemon=True)
        thread.start()

    def _preview_rename(self):
        """预览重命名效果"""
        self.rename_preview_text.delete(1.0, tk.END)
        files = self.file_listbox.get(0, tk.END)
        if not files:
            self.rename_preview_text.insert(tk.END, "请先添加文件")
            return

        if not self.rename_enabled.get():
            self.rename_preview_text.insert(tk.END, "重命名未启用")
            return

        pattern = self.rename_pattern_var.get()
        prefix = self.rename_prefix_var.get()
        start = self.rename_start_var.get()

        preview_lines = []
        for i, f in enumerate(files[:20]):
            p = Path(f)
            new_name = pattern.format(
                prefix=prefix,
                index=start + i,
                original=p.stem,
                ext=p.suffix,
            )
            if not new_name.endswith(p.suffix):
                new_name += p.suffix
            preview_lines.append(f"  {p.name:>30}  →  {new_name}")

        if len(files) > 20:
            preview_lines.append(f"  ... 还有 {len(files) - 20} 个文件")

        self.rename_preview_text.insert(tk.END, "\n".join(preview_lines))

    def _load_preset(self, name: str):
        """加载预设"""
        preset = self.presets.get(name)
        if not preset:
            return

        self._log(f"[预设] 加载: {name}")

        # 重置UI状态
        self.resize_enabled.set(preset.resize is not None)
        self.wm_enabled.set(preset.watermark is not None)
        self.crop_enabled.set(preset.crop_box is not None)
        self.rename_enabled.set(preset.output.rename is not None)

        if preset.resize:
            if preset.resize.width:
                self.resize_w_var.set(str(preset.resize.width))
            if preset.resize.height:
                self.resize_h_var.set(str(preset.resize.height))
            if preset.resize.percent:
                self.resize_pct_var.set(str(preset.resize.percent))
            self.fit_var.set(preset.resize.fit_mode)
            self.upsample_var.set(preset.resize.upsample)

        if preset.output:
            if preset.output.quality != 95:
                self.quality_var.set(preset.output.quality)

        self._log(f"[完成] 预设 '{name}' 已加载，请根据需要调整设置")

    def _show_about(self):
        """显示关于信息"""
        messagebox.showinfo(
            "关于 图片批处理工具",
            "图片批处理工具 v2.0\n\n"
            "基于 Python + Pillow 开发\n"
            "支持批量：缩放、格式转换、滤镜、水印、旋转、重命名等"
        )

    def _show_formats(self):
        """显示支持的格式"""
        from .image_processor import get_supported_formats_info
        messagebox.showinfo("支持的格式", get_supported_formats_info())

    def _log(self, message: str):
        """添加日志"""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def _clear_log(self):
        """清空日志"""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)


def main():
    """GUI入口"""
    root = tk.Tk()
    app = ImageBatchGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
