#!/usr/bin/env python3
"""
批量文件重命名工具
功能：将指定目录下的所有文件按序号重命名，例如 file_001.txt, file_002.jpg ...
用法：python batch_rename.py <目录路径> [前缀名]
示例：python batch_rename.py ./my_photos photo
"""

import os
import sys

def batch_rename(directory, prefix="file"):
    """批量重命名目录下的文件"""
    if not os.path.isdir(directory):
        print(f"错误：目录 '{directory}' 不存在")
        return

    files = [f for f in os.listdir(directory) if os.path.isfile(os.path.join(directory, f))]
    files.sort()

    if not files:
        print(f"目录 '{directory}' 中没有文件")
        return

    total = len(files)
    digits = len(str(total))

    print(f"找到 {total} 个文件，开始重命名...")

    for i, filename in enumerate(files, start=1):
        old_path = os.path.join(directory, filename)
        ext = os.path.splitext(filename)[1]
        new_name = f"{prefix}_{i:0{digits}d}{ext}"
        new_path = os.path.join(directory, new_name)

        os.rename(old_path, new_path)
        print(f"  [{i}/{total}] {filename} -> {new_name}")

    print("重命名完成！")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法：python batch_rename.py <目录路径> [前缀名]")
        print("示例：python batch_rename.py ./my_photos photo")
        sys.exit(1)

    directory = sys.argv[1]
    prefix = sys.argv[2] if len(sys.argv) > 2 else "file"
    batch_rename(directory, prefix)
