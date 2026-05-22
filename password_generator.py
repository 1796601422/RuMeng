#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
随机密码生成器

功能说明：
1. 用户可指定密码长度（默认12位）
2. 可选择是否包含大写字母、小写字母、数字、特殊符号
3. 生成的密码随机且安全，适合日常账号注册使用

使用方法：
    python password_generator.py
    或导入模块：from password_generator import generate_password
"""

import random
import string


def generate_password(length=12, use_upper=True, use_lower=True, use_digits=True, use_symbols=True):
    """
    生成随机密码的主函数

    参数:
        length (int): 密码长度，默认为12
        use_upper (bool): 是否包含大写字母，默认为True
        use_lower (bool): 是否包含小写字母，默认为True
        use_digits (bool): 是否包含数字，默认为True
        use_symbols (bool): 是否包含特殊符号，默认为True

    返回:
        str: 生成的随机密码

    异常:
        ValueError: 当密码长度小于所选字符集数量时抛出
    """
    # 构建可用字符池
    char_pool = ""

    if use_upper:
        char_pool += string.ascii_uppercase  # A-Z
    if use_lower:
        char_pool += string.ascii_lowercase  # a-z
    if use_digits:
        char_pool += string.digits           # 0-9
    if use_symbols:
        char_pool += "!@#$%^&*()-_=+[]{}|;:,.<>?/"

    # 检查是否至少选择了一种字符类型
    if not char_pool:
        raise ValueError("至少需要选择一种字符类型（大写、小写、数字、符号）")

    # 确保密码长度不小于字符集种类数量，以保证每种字符至少出现一次
    min_length = sum([use_upper, use_lower, use_digits, use_symbols])
    if length < min_length:
        raise ValueError(f"密码长度至少为 {min_length}，以确保包含所有选中的字符类型")

    # 生成密码：先保证每种选中字符至少出现一次
    password_chars = []
    if use_upper:
        password_chars.append(random.choice(string.ascii_uppercase))
    if use_lower:
        password_chars.append(random.choice(string.ascii_lowercase))
    if use_digits:
        password_chars.append(random.choice(string.digits))
    if use_symbols:
        password_chars.append(random.choice("!@#$%^&*()-_=+[]{}|;:,.<>?/"))

    # 剩余位数随机填充
    remaining = length - len(password_chars)
    password_chars.extend(random.choices(char_pool, k=remaining))

    # 打乱顺序，避免固定格式（如首字母总是大写）
    random.shuffle(password_chars)

    return "".join(password_chars)


def main():
    """主交互函数：命令行交互式生成密码"""
    print("=" * 50)
    print("      🔐 随机密码生成器")
    print("=" * 50)

    try:
        # 获取用户输入
        length_input = input("请输入密码长度（回车默认12位）: ").strip()
        length = int(length_input) if length_input else 12

        # 询问字符类型偏好
        use_upper = input("包含大写字母？(y/n，回车默认y): ").strip().lower() != "n"
        use_lower = input("包含小写字母？(y/n，回车默认y): ").strip().lower() != "n"
        use_digits = input("包含数字？(y/n，回车默认y): ").strip().lower() != "n"
        use_symbols = input("包含特殊符号？(y/n，回车默认y): ").strip().lower() != "n"

        # 生成密码
        password = generate_password(length, use_upper, use_lower, use_digits, use_symbols)

        print("\n" + "-" * 50)
        print(f"✅ 生成的密码：{password}")
        print(f"📏 密码长度：{len(password)} 位")
        print(f"🔢 字符组成：", end="")
        components = []
        if use_upper:
            components.append("大写字母")
        if use_lower:
            components.append("小写字母")
        if use_digits:
            components.append("数字")
        if use_symbols:
            components.append("特殊符号")
        print(" + ".join(components))
        print("-" * 50)

    except ValueError as e:
        print(f"❌ 输入错误：{e}")
    except KeyboardInterrupt:
        print("\n👋 已退出密码生成器")


if __name__ == "__main__":
    main()
