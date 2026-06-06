#!/usr/bin/env python3
"""
📷 图片批处理工具 - 命令行入口

使用方式:
  python run_cli.py -i ./图片目录 -o ./输出目录 --resize 800 600
  python run_cli.py -i photo.jpg --grayscale --format png
  python run_cli.py -h  # 查看完整帮助
"""

import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.cli import main

if __name__ == "__main__":
    main()
