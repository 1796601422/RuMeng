"""
随机菜谱推荐器 - 简单实用的Python脚本
功能：随机推荐一道菜，并告诉你怎么做
"""

import random

# 菜谱数据
recipes = [
    {
        "name": "番茄炒蛋",
        "difficulty": "⭐ 入门",
        "time": "10分钟",
        "ingredients": ["番茄 2个", "鸡蛋 3个", "葱花", "盐", "糖"],
        "steps": [
            "番茄切块，鸡蛋打散加少许盐",
            "热锅倒油，先炒鸡蛋至凝固盛出",
            "锅中再加少许油，下番茄翻炒出汁",
            "倒入炒好的鸡蛋，加盐和糖调味",
            "撒上葱花，翻炒均匀出锅！"
        ]
    },
    {
        "name": "蒜蓉西兰花",
        "difficulty": "⭐ 入门",
        "time": "8分钟",
        "ingredients": ["西兰花 1颗", "蒜末 3瓣", "生抽", "蚝油", "盐"],
        "steps": [
            "西兰花切小朵，焯水1分钟捞出",
            "热锅倒油，下蒜末爆香",
            "倒入西兰花翻炒",
            "加生抽、蚝油、少许盐调味",
            "翻炒均匀即可出锅"
        ]
    },
    {
        "name": "可乐鸡翅",
        "difficulty": "⭐⭐ 简单",
        "time": "25分钟",
        "ingredients": ["鸡翅中 8个", "可乐 1罐", "姜片", "生抽", "老抽", "料酒"],
        "steps": [
            "鸡翅洗净，两面划刀口",
            "冷水下锅加姜片料酒焯水，捞出沥干",
            "热锅少油，鸡翅煎至两面金黄",
            "倒入可乐，加生抽、老抽调味",
            "中小火炖15分钟，大火收汁即可"
        ]
    },
    {
        "name": "蛋炒饭",
        "difficulty": "⭐ 入门",
        "time": "10分钟",
        "ingredients": ["隔夜米饭 1碗", "鸡蛋 2个", "火腿丁", "葱花", "盐", "生抽"],
        "steps": [
            "鸡蛋打散，热锅多油炒熟盛出",
            "锅中加油，倒入米饭炒散",
            "加入火腿丁翻炒",
            "倒入炒好的鸡蛋，加盐和生抽",
            "撒葱花，翻炒均匀出锅！"
        ]
    },
    {
        "name": "紫菜蛋花汤",
        "difficulty": "⭐ 入门",
        "time": "5分钟",
        "ingredients": ["紫菜 1片", "鸡蛋 1个", "虾皮", "葱花", "盐", "香油"],
        "steps": [
            "锅中烧水，水开后放入紫菜和虾皮",
            "鸡蛋打散，沿锅边倒入",
            "用筷子轻轻搅动形成蛋花",
            "加盐调味，滴几滴香油",
            "撒葱花，关火出锅！"
        ]
    }
]

def recommend():
    """随机推荐一道菜"""
    recipe = random.choice(recipes)
    print("=" * 40)
    print(f"【今日推荐】{recipe['name']}")
    print(f"难度：{recipe['difficulty']}  |  耗时：{recipe['time']}")
    print("=" * 40)
    print("\n[食材清单]：")
    for item in recipe['ingredients']:
        print(f"  - {item}")
    print("\n[做法步骤]：")
    for i, step in enumerate(recipe['steps'], 1):
        print(f"  {i}. {step}")
    print("\n" + "=" * 40)
    print("祝你用餐愉快！")

if __name__ == "__main__":
    recommend()
