#!/usr/bin/env python3
"""
今日运势生成器 - 简单有趣的运势签
"""
import random
import time

def get_fortune():
    """随机生成一条运势签"""
    fortunes = [
        ("🌟 大吉", "今天你会收到一个好消息，可能是offer、红包，或者外卖多送了一双筷子。"),
        ("👍 上签", "适合主动出击，去问一下那个你一直想问的问题吧！"),
        ("😌 中平", "今天宜摸鱼，忌焦虑。世界不会因为你休息半天就崩塌。"),
        ("🌧️ 小凶", "小心手机没电、耳机缠线、咖啡洒在白色T恤上。"),
        ("🎯 吉", "你今天的第六感特别准，相信直觉做决定！"),
        ("😂 笑签", "今天你会因为某个沙雕视频笑出声，记得分享给朋友。"),
        ("💡 开运", "适合学点新东西，哪怕只是学会了一个快捷键。"),
        ("🍀 大吉", "今天运气爆棚！买彩票可能不中，但转角会遇到好事。"),
        ("😴 困签", "今天容易犯困，建议午休20分钟，效率翻倍。"),
        ("🚀 超吉", "你离目标又近了一步，别停下来！"),
    ]
    return random.choice(fortunes)

def main():
    print("=" * 40)
    print("  🔮 今日运势生成器 🔮")
    print("=" * 40)
    
    name = input("\n👤 请输入你的名字：").strip()
    if not name:
        name = "神秘人"
    
    now = time.localtime()
    date_str = time.strftime("%Y年%m月%d日", now)
    
    level, msg = get_fortune()
    
    print(f"\n📅 {date_str}")
    print(f"👤 {name} 的今日运势：")
    print(f"\n  {level}")
    print(f"  ─{'─' * 30}")
    print(f"  {msg}")
    print(f"  ─{'─' * 30}")
    print("\n💬 温馨提示：运势仅供参考，开心最重要～")
    print("=" * 40)

if __name__ == "__main__":
    main()
