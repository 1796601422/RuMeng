#!/usr/bin/env python3
"""
简单的倒计时脚本 - 距离2027年元旦还有多少天？
"""

from datetime import datetime

def countdown_to_new_year():
    now = datetime.now()
    new_year = datetime(2027, 1, 1)
    
    if now > new_year:
        print("🎉 2027年已经到啦！新年快乐！")
        return
    
    diff = new_year - now
    days = diff.days
    hours, remainder = divmod(diff.seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    
    print(f"📅 当前时间：{now.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"🎯 距离2027年元旦还有：")
    print(f"   {days} 天 {hours} 小时 {minutes} 分钟 {seconds} 秒")
    print(f"   （共计 {diff.total_seconds():.0f} 秒）")
    
    # 加点小彩蛋
    if days < 100:
        print("⏰ 不到100天了，抓紧时间冲！")
    elif days < 200:
        print("💪 还有小半年，加油！")
    else:
        print("🌴 时间还充裕，但别松懈哦～")

if __name__ == "__main__":
    countdown_to_new_year()
