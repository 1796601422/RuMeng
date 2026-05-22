#!/usr/bin/env python3
"""
简易计算器脚本 - 支持加减乘除运算
"""

def calculator():
    print("🧮 简易计算器")
    print("支持的运算: +, -, *, /")
    
    try:
        num1 = float(input("请输入第一个数字: "))
        op = input("请输入运算符 (+, -, *, /): ").strip()
        num2 = float(input("请输入第二个数字: "))
        
        if op == '+':
            result = num1 + num2
        elif op == '-':
            result = num1 - num2
        elif op == '*':
            result = num1 * num2
        elif op == '/':
            if num2 == 0:
                print("❌ 错误：除数不能为0")
                return
            result = num1 / num2
        else:
            print("❌ 错误：不支持的运算符")
            return
        
        print(f"✅ 结果: {num1} {op} {num2} = {result}")
    
    except ValueError:
        print("❌ 错误：请输入有效的数字")

if __name__ == "__main__":
    calculator()
