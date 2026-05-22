#!/usr/bin/env python3
"""
当前时间与倒计时计算器
功能：打印当前时间，并计算距离明天0点还有多少秒、分钟和小时
"""

from datetime import datetime, timedelta

# 获取当前时间
now = datetime.now()
print(f"当前时间：{now.strftime('%Y-%m-%d %H:%M:%S')}")

# 计算明天0点
tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
remaining = tomorrow - now

total_seconds = int(remaining.total_seconds())
hours = total_seconds // 3600
minutes = (total_seconds % 3600) // 60
seconds = total_seconds % 60

print(f"距离明天0点还有：{hours}小时 {minutes}分钟 {seconds}秒")
print(f"（共 {total_seconds} 秒）")
