#!/usr/bin/env python3
"""
天气查询脚本 - 使用 wttr.in 命令行天气服务查询城市天气
无需 API Key，纯命令行获取
"""

import urllib.request
import urllib.parse
import json

def get_weather(city):
    """通过 wttr.in 获取城市天气"""
    try:
        encoded_city = urllib.parse.quote(city)
        url = f"https://wttr.in/{encoded_city}?format=j1"
        
        req = urllib.request.Request(url, headers={"User-Agent": "curl/7.68.0"})
        with urllib.request.urlopen(req, timeout=10) as response:
            data = json.loads(response.read().decode("utf-8"))
        
        current = data["current_condition"][0]
        location = data["nearest_area"][0]
        
        city_name = location["areaName"][0]["value"]
        country = location["country"][0]["value"]
        temp = current["temp_C"]
        feels_like = current["FeelsLikeC"]
        humidity = current["humidity"]
        desc = current["weatherDesc"][0]["value"]
        wind_speed = current["windspeedKmph"]
        
        print(f"\n🌤️  {city_name}, {country}")
        print(f"{'='*30}")
        print(f"🌡️  温度: {temp}°C (体感 {feels_like}°C)")
        print(f"☁️  天气: {desc}")
        print(f"💧 湿度: {humidity}%")
        print(f"💨 风速: {wind_speed} km/h")
        
    except urllib.error.URLError:
        print("❌ 错误：无法连接到天气服务，请检查网络")
    except Exception as e:
        print(f"❌ 错误：{e}")

def main():
    print("🌤️  命令行天气查询工具")
    print("输入城市名称查询天气，输入 'exit' 退出\n")
    
    while True:
        city = input("请输入城市名: ").strip()
        if city.lower() in ('exit', 'quit', 'q'):
            print("👋 再见！")
            break
        if city:
            get_weather(city)
            print()

if __name__ == "__main__":
    main()
