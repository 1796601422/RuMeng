#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
脚本2：倒计时计算器 - 计算距离重要日期的天数
"""
from datetime import datetime, timezone, timedelta

def days_until(target_date_str, name=""):
    """计算距离目标日期还有多少天"""
    tz = timezone(timedelta(hours=8))
    today = datetime.now(tz)
    target = datetime.strptime(target_date_str, "%Y-%m-%d").replace(tzinfo=tz)
    delta = target - today
    days = delta.days
    if days > 0:
        return f"⏳ 距离{name}还有 {days} 天"
    elif days == 0:
        return f"🎉 今天就是{name}！"
    else:
        return f"✅ {name}已经过去 {-days} 天了"

def main():
    print("📅  === 倒计时计算器 ===\n")
    
    # 当前时间
    tz = timezone(timedelta(hours=8))
    now = datetime.now(tz)
    print(f"🕐 当前时间：{now.strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    # 几个重要日期
    events = [
        ("2026-06-07", "高考"),
        ("2026-07-01", "建党节"),
        ("2026-10-01", "国庆节"),
        ("2026-12-31", "2026年结束"),
        ("2027-01-01", "2027年元旦"),
    ]
    
    for date_str, name in events:
        print(days_until(date_str, name))
    
    print()
    
    # 自定义查询
    user_input = input("👉 输入你想查询的日期 (YYYY-MM-DD)：").strip()
    if user_input:
        print(days_until(user_input, "目标日期"))
    
if __name__ == "__main__":
    main()
