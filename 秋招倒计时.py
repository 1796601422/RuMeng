from datetime import datetime

# 秋招截止日期（默认2025年12月31日，你可以自己改）
target_date = datetime(2025, 12, 31)

# 今天日期
today = datetime.now()

# 计算相差天数
delta = target_date - today
days_left = delta.days

print(f"📅 今天日期：{today.strftime('%Y-%m-%d')}")
print(f"🎯 秋招截止：{target_date.strftime('%Y-%m-%d')}")
print(f"⏳ 还剩 {days_left} 天！")
print()
print("💪 郭雨乐，冲就完了！你的实习经历就是你的王牌！")
