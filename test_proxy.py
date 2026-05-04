#!/usr/bin/env python3
"""
代理IP提取和测试脚本
用于测试豆芽代理API的配置和连接
"""

import sys
import time
from shouxi_crawler.config import load_config
from shouxi_crawler.proxy_pool import ProxyPool, ProxyProvider


def test_proxy_fetch():
    """测试从API提取代理IP"""
    print("=" * 60)
    print("测试代理IP提取")
    print("=" * 60)
    
    # 加载配置
    config = load_config("config.toml")
    proxy_config = config.proxy
    
    print(f"\n配置信息:")
    print(f"  启用状态: {proxy_config.enabled}")
    print(f"  API端点: {proxy_config.endpoint}")
    print(f"  服务类型: {proxy_config.service}")
    print(f"  密钥: {proxy_config.authkey[:10]}..." if proxy_config.authkey else "  密钥: 未设置")
    print(f"  提取数量: {proxy_config.num}")
    print(f"  IP时效: {proxy_config.lifetime}秒 (0=默认)")
    print(f"  协议类型: {proxy_config.prot} (0=HTTP, 1=SOCKS5)")
    print(f"  返回格式: {proxy_config.format}")
    print(f"  包含详情: {proxy_config.detail}")
    
    if not proxy_config.enabled:
        print("\n⚠️  代理未启用，请在 config.toml 中设置 proxy.enabled = true")
        return False
    
    if not proxy_config.authkey:
        print("\n❌ 错误: 未设置 authkey，请在 config.toml 中配置 proxy.authkey")
        return False
    
    # 创建代理提供者
    provider = ProxyProvider(proxy_config)
    
    try:
        print("\n正在从API提取代理IP...")
        proxies = provider.fetch()
        
        print(f"\n✅ 成功提取 {len(proxies)} 个代理IP:\n")
        
        for i, proxy in enumerate(proxies, 1):
            print(f"代理 #{i}:")
            print(f"  地址: {proxy.ip}:{proxy.port}")
            if proxy.user:
                print(f"  用户名: {proxy.user}")
            if proxy.pwd:
                print(f"  密码: {proxy.pwd}")
            if proxy.deadline:
                print(f"  过期时间: {proxy.deadline}")
            print()
        
        return True
        
    except Exception as e:
        print(f"\n❌ 提取失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_proxy_pool():
    """测试代理池的轮换功能"""
    print("\n" + "=" * 60)
    print("测试代理池轮换")
    print("=" * 60)
    
    config = load_config("config.toml")
    proxy_config = config.proxy
    
    if not proxy_config.enabled:
        print("\n⚠️  代理未启用，跳过测试")
        return False
    
    try:
        # 添加延迟避免API频率限制
        time.sleep(1)
        
        pool = ProxyPool(proxy_config)
        
        print("\n正在初始化代理池...")
        pool.refresh()
        
        print(f"✅ 代理池已就绪，当前有 {len(pool._proxies)} 个代理\n")
        
        # 测试轮换
        print("测试轮换 5 次:")
        for i in range(5):
            proxy_dict = pool.requests_proxy()
            if proxy_dict:
                print(f"  轮换 #{i+1}: {proxy_dict.get('http', 'N/A')}")
            else:
                print(f"  轮换 #{i+1}: 无代理")
        
        return True
        
    except Exception as e:
        print(f"\n❌ 代理池测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_proxy_request():
    """测试通过代理发送HTTP请求"""
    print("\n" + "=" * 60)
    print("测试代理HTTP请求")
    print("=" * 60)
    
    config = load_config("config.toml")
    proxy_config = config.proxy
    
    if not proxy_config.enabled:
        print("\n⚠️  代理未启用，跳过测试")
        return False
    
    try:
        import requests
        
        # 添加延迟避免API频率限制
        time.sleep(1)
        
        pool = ProxyPool(proxy_config)
        pool.refresh()
        
        # 获取一个代理
        proxy_dict = pool.requests_proxy()
        if not proxy_dict:
            print("\n❌ 无法获取代理")
            return False
        
        print(f"\n使用代理: {proxy_dict.get('http', 'N/A')}")
        print("正在测试连接 (访问 httpbin.org)...")
        
        # 测试请求
        response = requests.get(
            "https://httpbin.org/ip",
            proxies=proxy_dict,
            timeout=10
        )
        response.raise_for_status()
        
        result = response.json()
        print(f"\n✅ 代理连接成功!")
        print(f"出口IP: {result.get('origin', 'N/A')}")
        
        return True
        
    except Exception as e:
        print(f"\n❌ 代理请求失败: {e}")
        print("这可能是因为:")
        print("  1. 代理IP尚未激活或已过期")
        print("  2. 代理服务器连接超时")
        print("  3. 目标网站无法访问")
        return False


def main():
    """运行所有测试"""
    print("\n🔧 豆芽代理配置测试工具\n")
    
    results = []
    
    # 测试1: 提取代理
    results.append(("提取代理IP", test_proxy_fetch()))
    
    # 测试2: 代理池轮换
    results.append(("代理池轮换", test_proxy_pool()))
    
    # 测试3: 实际HTTP请求
    results.append(("代理HTTP请求", test_proxy_request()))
    
    # 总结
    print("\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)
    
    for name, success in results:
        status = "✅ 通过" if success else "❌ 失败"
        print(f"{name}: {status}")
    
    all_passed = all(success for _, success in results)
    
    if all_passed:
        print("\n🎉 所有测试通过！代理配置正常工作。")
        return 0
    else:
        print("\n⚠️  部分测试失败，请检查配置和网络连接。")
        return 1


if __name__ == "__main__":
    sys.exit(main())
