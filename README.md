# 图片批处理工具 (Image Batch Processor)

一个功能强大的图片批量处理工具，支持命令行和图形界面两种操作方式。

## 功能特性

- **批量缩放** - 按尺寸、百分比缩放，支持 contain/cover/fill 模式
- **格式转换** - 支持 JPG、PNG、BMP、WEBP、TIFF、ICO 等格式互转
- **滤镜效果** - 灰度、怀旧、反色、模糊、锐化、边缘增强、浮雕等
- **色彩调节** - 亮度、对比度、饱和度、锐度可调
- **批量重命名** - 自定义命名模式，支持前缀、序号、原文件名等变量
- **水印添加** - 文字水印、图片水印，位置可自定义
- **几何变换** - 旋转、水平/垂直翻转、裁剪
- **EXIF自动旋转** - 自动根据照片方向信息旋转
- **压缩优化** - 控制输出质量和文件大小

## 系统要求

- Python 3.8 或更高版本
- Pillow 10.0+
- tqdm 4.65+

## 安装

```bash
# 安装依赖
pip install -r requirements.txt
```

## 使用方法

### 图形界面

直接双击 `run_gui.bat` 或运行：

```bash
python run_gui.py
```

### 命令行

```bash
# 查看帮助
python run_cli.py --help

# 基础使用：将所有图片缩放到 800x600
python run_cli.py -i ./图片目录 -o ./输出目录 --resize 800 600

# 格式转换 + 灰度
python run_cli.py -i photo.jpg -o . --format png --grayscale

# 批量处理 + 水印 + 重命名
python run_cli.py -i ./照片 --recursive --watermark-text "©2024" --rename-pattern "IMG_{index:04d}{ext}"

# 压缩图片
python run_cli.py -i ./大图 --quality 80 --suffix _compressed

# 转换为 WebP 格式
python run_cli.py -i ./图片 -o ./webp输出 --format webp --quality 90

# 预览（不实际处理）
python run_cli.py -i ./图片 --resize 50% --dry-run
```

## 项目结构

```
├── src/
│   ├── __init__.py          # 模块定义
│   ├── image_processor.py   # 核心图片处理引擎
│   ├── cli.py               # 命令行界面
│   └── gui.py               # 图形界面
├── run_cli.py               # CLI 启动脚本
├── run_gui.py               # GUI 启动脚本
├── run_cli.bat              # Windows CLI 快捷启动
├── run_gui.bat              # Windows GUI 快捷启动
├── requirements.txt         # 依赖清单
└── README.md                # 本文件
```

## 命令行参数详解

### 输入选项
| 参数 | 说明 |
|------|------|
| `-i, --input` | 输入文件或目录路径（支持多个） |
| `--recursive` | 递归搜索子目录 |
| `--glob` | 文件匹配模式，如 `*.jpg` |

### 输出选项
| 参数 | 说明 |
|------|------|
| `-o, --output-dir` | 输出目录 |
| `--format` | 输出格式：jpg/png/webp/bmp/tiff/ico |
| `--quality` | 输出质量 1-100 |
| `--suffix` | 输出文件名后缀 |
| `--overwrite` | 覆盖已有文件 |
| `--dry-run` | 仅预览不处理 |

### 缩放选项
| 参数 | 说明 |
|------|------|
| `--resize W H` | 缩放到指定宽高 |
| `--resize-percent %` | 按百分比缩放 |
| `--resize-width W` | 按宽度缩放，保持比例 |
| `--resize-height H` | 按高度缩放，保持比例 |
| `--fit` | 适应模式：contain/cover/fill |
| `--upsample` | 允许放大 |

### 滤镜选项
| 参数 | 说明 |
|------|------|
| `--grayscale` | 灰度化 |
| `--sepia` | 怀旧色调 |
| `--invert` | 反色 |
| `--blur R` | 高斯模糊半径 |
| `--sharpen` | 锐化 |
| `--edge-enhance` | 边缘增强 |
| `--emboss` | 浮雕效果 |
| `--smooth` | 平滑 |
| `--brightness` | 亮度 0.0-2.0 |
| `--contrast` | 对比度 0.0-2.0 |
| `--saturation` | 饱和度 0.0-2.0 |
| `--sharpness` | 锐度 0.0-2.0 |

### 变换选项
| 参数 | 说明 |
|------|------|
| `--rotate deg` | 旋转角度 |
| `--flip-h` | 水平翻转 |
| `--flip-v` | 垂直翻转 |
| `--crop L T R B` | 裁剪 (左 上 右 下) |
| `--no-auto-orient` | 禁用EXIF自动旋转 |

### 水印选项
| 参数 | 说明 |
|------|------|
| `--watermark-text TEXT` | 文字水印内容 |
| `--watermark-font PATH` | 字体文件路径 |
| `--watermark-size` | 水印字号 |
| `--watermark-color` | 水印颜色 R,G,B,A |
| `--watermark-position` | 水印位置 |
| `--watermark-image PATH` | 图片水印路径 |
| `--watermark-rotate` | 水印旋转角度 |

## 使用示例

### 批量生成网页缩略图
```bash
python run_cli.py -i ./原始照片 -o ./缩略图 --resize 300 300 --quality 85 --suffix _thumb --format webp
```

### 批量添加版权水印
```bash
python run_cli.py -i ./作品集 -o ./带水印 --watermark-text "© 2024 My Company" --watermark-position bottom-right --watermark-size 48
```

### 批量转换并压缩
```bash
python run_cli.py -i ./raw_photos --recursive -o ./compressed --format jpg --quality 75 --resize-width 1920 --upsample
```

## License

MIT
