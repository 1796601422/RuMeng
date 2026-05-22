"""
今日天气小助手 - 一个简单的Python脚本
功能：根据用户输入的城市，模拟显示当前天气情况
"""

import datetime
import random

def get_weather(city):
    """模拟获取城市天气"""
    weather_types = ["☀️ 晴天", "⛅ 多云", "🌧️ 小雨", "🌤️ 晴间多云", "🌫️ 雾"]
    temperatures = list(range(15, 35))
    
    weather = random.choice(weather_types)
    temp = random.choice(temperatures)
    
    return {
        "city": city,
        "weather": weather,
        "temperature": f"{temp}°C",
        "humidity": f"{random.randint(30, 80)}%",
        "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    }

def main():
    print("=" * 40)
    print("🌤️  今日天气小助手")
    print("=" * 40)
    
    city = input("请输入城市名称（如：北京、上海、南京）：").strip()
    
    if not city:
        city = "南京"
        print(f"（未输入，默认查询 {city}）")
    
    info = get_weather(city)
    
    print("\n" + "-" * 40)
    print(f"📍 城市：{info['city']}")
    print(f"🌡️  天气：{info['weather']}")
    print(f"🌡️  温度：{info['temperature']}")
    print(f"💧 湿度：{info['humidity']}")
    print(f"🕐 时间：{info['time']}")
    print("-" * 40)
    print("💡 温馨提醒：出门记得看天气，带好伞哦！")

if __name__ == "__main__":
    main()
