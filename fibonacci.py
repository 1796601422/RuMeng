#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
一个简单的斐波那契数列生成器
用户输入一个数字n，输出前n个斐波那契数列
"""

def fibonacci(n):
    """生成前n个斐波那契数"""
    if n <= 0:
        return []
    elif n == 1:
        return [0]
    
    fib_list = [0, 1]
    for i in range(2, n):
        fib_list.append(fib_list[-1] + fib_list[-2])
    return fib_list

def main():
    print("=" * 40)
    print("  斐波那契数列生成器")
    print("=" * 40)
    
    try:
        n = int(input("请输入要生成的斐波那契数列个数: "))
        if n <= 0:
            print("请输入一个正整数！")
            return
        
        result = fibonacci(n)
        print(f"\n前 {n} 个斐波那契数列为:")
        print(result)
        print(f"\n第 {n} 个数为: {result[-1]}")
        
    except ValueError:
        print("输入无效，请输入一个整数！")

if __name__ == "__main__":
    main()
