#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
随机名言/鸡汤生成器
每天给自己一句正能量 ✨
"""

import random
import datetime

# 名人名言库
QUOTES = [
    ("生活就像一盒巧克力，你永远不知道下一颗是什么味道。", "阿甘正传"),
    ("世上只有一种英雄主义，就是在认清生活真相之后依然热爱生活。", "罗曼·罗兰"),
    ("种一棵树最好的时间是十年前，其次是现在。", "佚名"),
    ("不要为打翻的牛奶哭泣。", "英国谚语"),
    ("千里之行，始于足下。", "老子"),
    ("失败是成功之母。", "中国谚语"),
    ("天行健，君子以自强不息。", "《周易》"),
    ("不积跬步，无以至千里；不积小流，无以成江海。", "荀子"),
    ("路漫漫其修远兮，吾将上下而求索。", "屈原"),
    ("人生如逆旅，我亦是行人。", "苏轼"),
    ("长风破浪会有时，直挂云帆济沧海。", "李白"),
    ("天生我材必有用，千金散尽还复来。", "李白"),
    ("山重水复疑无路，柳暗花明又一村。", "陆游"),
    ("宝剑锋从磨砺出，梅花香自苦寒来。", "《警世贤文》"),
    ("Stay hungry, stay foolish.", "Steve Jobs"),
    ("The only way to do great work is to love what you do.", "Steve Jobs"),
    ("In the middle of difficulty lies opportunity.", "Albert Einstein"),
    ("It does not matter how slowly you go as long as you do not stop.", "Confucius"),
    ("Believe you can and you're halfway there.", "Theodore Roosevelt"),
    ("The future belongs to those who believe in the beauty of their dreams.", "Eleanor Roosevelt"),
]

def get_random_quote():
    """随机返回一条名言"""
    quote, author = random.choice(QUOTES)
    return f"「{quote}」 —— {author}"

def get_quote_by_keyword(keyword):
    """根据关键词筛选名言（简单匹配）"""
    results = []
    for quote, author in QUOTES:
        if keyword.lower() in quote.lower() or keyword.lower() in author.lower():
            results.append((quote, author))
    return results

def main():
    print("=" * 50)
    print("🌟 随机名言/鸡汤生成器 🌟")
    print(f"📅 {datetime.datetime.now().strftime('%Y年%m月%d日 %H:%M')}")
    print("=" * 50)
    
    print("\n🎲 今日随机名言：")
    print(f"\n   {get_random_quote()}")
    
    print("\n" + "=" * 50)
    print("💡 使用方式：")
    print("   运行本脚本 -> 随机获取一条名言")
    print("   或导入模块后调用 get_random_quote()")
    print("=" * 50)

if __name__ == "__main__":
    main()
