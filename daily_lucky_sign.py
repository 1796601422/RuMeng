#!/usr/bin/env python3
"""
每日幸运签 - Daily Lucky Sign
每次运行随机生成一句温暖鼓励的话 + 幸运数字 + 幸运颜色
"""

import random
import datetime

def get_lucky_sign():
    """随机生成一条幸运签"""
    quotes = [
        "今天的努力，是明天幸运的伏笔。",
        "你比自己想象的更强大，加油！",
        "机会总是留给有准备的人，你正在路上。",
        "每一步都在靠近梦想，别停下。",
        "相信自己，你值得所有的美好。",
        "保持热爱，奔赴山海。",
        "专注当下，未来自会明朗。",
        "你的坚持，终将闪闪发光。",
        "温柔且坚定，努力且从容。",
        "今天的你，比昨天更接近目标！",
    ]
    
    colors = ["红色", "蓝色", "绿色", "黄色", "紫色", 
              "橙色", "粉色", "青色", "金色", "银色"]
    
    sign = random.choice(quotes)
    lucky_num = random.randint(1, 99)
    lucky_color = random.choice(colors)
    
    return sign, lucky_num, lucky_color

def main():
    today = datetime.datetime.now().strftime("%Y年%m月%d日")
    sign, lucky_num, lucky_color = get_lucky_sign()
    
    print("=" * 40)
    print(f"  [日历] {today} 每日幸运签")
    print("=" * 40)
    print()
    print(f"  {sign}")
    print()
    print(f"  [骰子] 幸运数字：{lucky_num}")
    print(f"  [调色板] 幸运颜色：{lucky_color}")
    print()
    print("=" * 40)
    print("  愿你今天一切顺利！")

if __name__ == "__main__":
    main()
