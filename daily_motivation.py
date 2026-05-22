#!/usr/bin/env python3
"""
每日励志语 - 随机输出一句励志名言
"""
import random

quotes = [
    "你的潜力是无限的，勇敢去尝试吧！",
    "每一天都是一个新的开始。",
    "不要等待机会，而要创造机会。",
    "坚持就是胜利，成功就在不远处。",
    "相信自己，你比想象中更强大。",
    "学习永无止境，进步就在每一天。",
    "行动是治愈恐惧的良药。",
    "失败是成功之母，每一次跌倒都是成长。",
]

def get_random_quote():
    """返回随机一句励志语"""
    return random.choice(quotes)

if __name__ == "__main__":
    print("=" * 40)
    print("🌟 今日励志语 🌟")
    print("=" * 40)
    print(get_random_quote())
    print("=" * 40)
