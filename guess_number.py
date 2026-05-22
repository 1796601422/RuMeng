"""
猜数字游戏 - 简单可运行的Python脚本
功能：系统随机生成1-100之间的数字，用户输入猜测，系统给出提示，直到猜中为止。
"""

import random

def guess_number_game():
    """猜数字游戏主函数"""
    target = random.randint(1, 100)
    attempts = 0
    
    print("🎯 猜数字游戏开始！")
    print("我已经想好了一个1到100之间的数字，你来猜猜看吧！")
    
    while True:
        try:
            guess = input("请输入你的猜测（1-100）：")
            guess = int(guess)
            
            if guess < 1 or guess > 100:
                print("请输入1到100之间的数字！")
                continue
                
            attempts += 1
            
            if guess < target:
                print("⬆️ 猜小了，再大一点！")
            elif guess > target:
                print("⬇️ 猜大了，再小一点！")
            else:
                print(f"🎉 恭喜你猜对了！就是 {target}！")
                print(f"你一共猜了 {attempts} 次！")
                break
                
        except ValueError:
            print("请输入有效的数字！")

if __name__ == "__main__":
    guess_number_game()
