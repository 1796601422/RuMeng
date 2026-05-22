"""
每日运势生成器 - 一个简单的Python脚本
随机生成今日运势，包含幸运数字、幸运颜色和每日建议
"""
import random
import datetime

def get_daily_fortune(name):
    """根据名字生成今日运势"""
    # 幸运数字：基于名字长度和日期生成
    seed = len(name) + datetime.date.today().day
    random.seed(seed)
    
    lucky_number = random.randint(1, 99)
    lucky_color = random.choice(["红色", "蓝色", "绿色", "金色", "紫色", "白色", "黑色"])
    
    fortunes = [
        "今天适合尝试新事物，勇敢迈出第一步！",
        "保持耐心，好事情正在来的路上。",
        "多和朋友交流，会有意想不到的收获。",
        "今天的你充满能量，适合处理重要任务。",
        "放慢脚步，享受生活中的小确幸。",
        "相信自己的直觉，它会带你走向正确方向。"
    ]
    daily_advice = random.choice(fortunes)
    
    return {
        "日期": datetime.date.today().strftime("%Y-%m-%d"),
        "幸运数字": lucky_number,
        "幸运颜色": lucky_color,
        "每日建议": daily_advice
    }

if __name__ == "__main__":
    name = input("请输入你的名字：") or "小可爱"
    fortune = get_daily_fortune(name)
    print(f"\n✨ {name} 的今日运势 ✨")
    print(f"📅 日期：{fortune['日期']}")
    print(f"🔢 幸运数字：{fortune['幸运数字']}")
    print(f"🎨 幸运颜色：{fortune['幸运颜色']}")
    print(f"💡 每日建议：{fortune['每日建议']}")
    print("=" * 30)
