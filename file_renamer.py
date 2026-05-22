#!/usr/bin/env python3
"""
批量文件重命名脚本 - 为指定目录下的文件添加前缀或后缀
"""

import os

def batch_rename():
    print("📂 批量文件重命名工具")
    
    directory = input("请输入目标目录路径: ").strip()
    if not os.path.exists(directory):
        print("❌ 错误：目录不存在")
        return
    
    print("请选择操作:")
    print("1. 添加前缀")
    print("2. 添加后缀")
    choice = input("请输入选项 (1 或 2): ").strip()
    
    if choice not in ['1', '2']:
        print("❌ 错误：无效选项")
        return
    
    text = input("请输入要添加的文本: ").strip()
    if not text:
        print("❌ 错误：文本不能为空")
        return
    
    files = [f for f in os.listdir(directory) if os.path.isfile(os.path.join(directory, f))]
    
    if not files:
        print("⚠️ 目录中没有文件")
        return
    
    print(f"\n找到 {len(files)} 个文件，开始重命名...")
    
    count = 0
    for filename in files:
        name, ext = os.path.splitext(filename)
        if choice == '1':
            new_name = f"{text}{filename}"
        else:
            new_name = f"{name}{text}{ext}"
        
        old_path = os.path.join(directory, filename)
        new_path = os.path.join(directory, new_name)
        
        os.rename(old_path, new_path)
        print(f"  ✅ {filename} → {new_name}")
        count += 1
    
    print(f"\n🎉 完成！共重命名 {count} 个文件")

if __name__ == "__main__":
    batch_rename()
