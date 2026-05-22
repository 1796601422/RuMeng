#!/usr/bin/env python3
"""
高考倒计时计算器 - 计算距离2027年高考还有多少天
"""

from datetime import datetime, date

def countdown_to_gaokao(target_year=2027):
    """计算距离指定年份6月7日高考还有多少天"""
    today = date.today()
    gaokao_date = date(target_year, 6, 7)
    
    if today > gaokao_date:
        return f"{target_year}年高考已于{gaokao_date}结束，祝你金榜题名！🎉"
    
    days_left = (gaokao_date - today).days
    hours_left = days_left * 24
    
    return f"""
📅 今日日期：{today}
🎯 目标：{target_year}年高考（{gaokao_date}）
⏳ 倒计时：还有 {days_left} 天（约 {hours_left:,} 小时）
加油！每一天都离梦想更近一步 💪
"""

if __name__ == "__main__":
    print("=== 高考倒计时计算器 ===")
    print(countdown_to_gaokao(2027))
    print("========================")
