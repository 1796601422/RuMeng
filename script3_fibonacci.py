#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
脚本3：斐波那契数列生成器 + 黄金分割比展示
"""
import sys

def fibonacci(n):
    """生成斐波那契数列前n项"""
    fib = [0, 1]
    for i in range(2, n):
        fib.append(fib[i-1] + fib[i-2])
    return fib[:n]

def golden_ratio_approximation(fib_list):
    """计算黄金分割比近似值"""
    ratios = []
    for i in range(2, len(fib_list)):
        if fib_list[i-1] != 0:
            ratio = fib_list[i] / fib_list[i-1]
            ratios.append(ratio)
    return ratios

def main():
    print("🔢  === 斐波那契数列生成器 ===\n")
    
    try:
        n = int(input("请输入要生成的项数 (默认20): ") or "20")
        if n <= 0:
            print("❌ 请输入正整数！")
            return
        if n > 100:
            print("⚠️ 最多支持100项，已调整为100")
            n = 100
    except ValueError:
        print("❌ 输入无效，使用默认值20")
        n = 20
    
    fib = fibonacci(n)
    
    print(f"\n📊 前 {n} 项斐波那契数列：")
    print("-" * 60)
    for i, num in enumerate(fib, 1):
        print(f"  F({i:2d}) = {num:25,}")
    
    print(f"\n📐 黄金分割比近似值（后项/前项）：")
    print("-" * 60)
    ratios = golden_ratio_approximation(fib)
    for i, r in enumerate(ratios[-5:], max(1, len(ratios)-4)):
        print(f"  F({i+1})/F({i}) = {r:.10f}")
    
    print(f"\n✨ 黄金分割比 φ ≈ {ratios[-1]:.10f}" if ratios else "")
    print(f"   理论值 φ = 1.6180339887...")
    print(f"   误差 = {abs(ratios[-1] - 1.6180339887):.10f}" if ratios else "")

if __name__ == "__main__":
    main()
