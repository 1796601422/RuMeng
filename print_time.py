#!/usr/bin/env python3
"""简单脚本：打印当前时间并计算两数之和"""

from datetime import datetime

# 打印当前时间
now = datetime.now()
print(f"当前时间：{now.strftime('%Y-%m-%d %H:%M:%S')}")

# 计算两数之和
a = 10
b = 25
result = a + b
print(f"{a} + {b} = {result}")
