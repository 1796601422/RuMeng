#!/usr/bin/env python3
"""
随机密码生成器 - 一个简单实用的Python脚本
功能：生成指定长度和复杂度的随机密码
"""

import random
import string

def generate_password(length=12, use_digits=True, use_special=True):
    """生成随机密码"""
    # 基础字符集：大小写字母
    chars = string.ascii_letters
    
    if use_digits:
        chars += string.digits
    if use_special:
        chars += "!@#$%^&*"
    
    if len(chars) == 0:
        return ""
    
    password = ''.join(random.choice(chars) for _ in range(length))
    return password

def main():
    print("=" * 40)
    print("     随机密码生成器")
    print("=" * 40)
    
    # 生成几个不同长度的密码示例
    print("\n🔐 生成的密码：")
    print("-" * 40)
    
    for length in [8, 12, 16]:
        pwd = generate_password(length)
        print(f"  {length}位密码:  {pwd}")
    
    print("-" * 40)
    print(f"\n✅ 共生成 3 个密码，请妥善保管！")

if __name__ == "__main__":
    main()
