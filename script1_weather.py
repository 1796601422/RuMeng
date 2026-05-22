#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
脚本1：天气小助手 - 模拟查询城市天气
"""
import random

def get_weather(city):
    """模拟获取城市天气信息"""
    weather_types = ["☀️ 晴天", "⛅ 多云", "🌧️ 小雨", "🌩️ 雷阵雨", "🌤️ 晴转多云"]
    temps = random.randint(18, 35)
    weather = random.choice(weather_types)
    humidity = random.randint(40, 85)
    wind = random.randint(1, 5)
    return {
        "city": city,
        "weather": weather,
        "temp": temps,
        "humidity": humidity,
        "wind": f"{wind}级"
    }

def main():
    cities = ["北京", "上海", "南京", "合肥", "深圳"]
    print("🌤️  === 城市天气预报小助手 ===\n")
    for city in cities:
        data = get_weather(city)
        print(f"📍 {data['city']}")
        print(f"   天气：{data['weather']}")
        print(f"   温度：{data['temp']}°C")
        print(f"   湿度：{data['humidity']}%")
        print(f"   风力：{data['wind']}")
        print()

if __name__ == "__main__":
    main()
