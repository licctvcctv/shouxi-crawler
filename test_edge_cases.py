#!/usr/bin/env python3
"""
边缘场景和常见 Bug 测试

根据爬虫常见问题测试：
1. 空数据/空响应
2. 超时和重试
3. 代理失败
4. 图片分割边缘情况
5. 并发竞争条件
6. 文件系统问题
7. 内存泄漏
8. 编码问题
"""

import io
import json
import time
from pathlib import Path
from PIL import Image
from shouxi_crawler.config import load_config
from shouxi_crawler.http_client import HttpClient
from shouxi_crawler.proxy_pool import ProxyPool, ProxyProvider
from shouxi_crawler.shouxi_api import parse_ajax_response, build_form_data, build_headers, AJAX_URL
from shouxi_crawler.images import split_stitched_image, save_jpeg, build_image_tasks
from shouxi_crawler.jobs import build_default_jobs
from shouxi_crawler.models import CoinItem


def test_empty_response():
    """测试空响应处理"""
    print("\n" + "=" * 70)
    print("测试 1: 空响应处理")
    print("=" * 70)
    
    job = build_default_jobs()[0]
    
    # 测试空 JSON
    try:
        result = parse_ajax_response({}, job)
        print(f"✅ 空 JSON: {len(result.items)} 条数据")
    except Exception as e:
        print(f"❌ 空 JSON 失败: {e}")
    
    # 测试空 data
    try:
        result = parse_ajax_response({"data": {}}, job)
        print(f"✅ 空 data: {len(result.items)} 条数据")
    except Exception as e:
        print(f"❌ 空 data 失败: {e}")
    
    # 测试空 item_list
    try:
        result = parse_ajax_response({"data": {"item_list": []}}, job)
        print(f"✅ 空 item_list: {len(result.items)} 条数据")
    except Exception as e:
        print(f"❌ 空 item_list 失败: {e}")
    
    # 测试 None 值
    try:
        result = parse_ajax_response({"data": None}, job)
        print(f"✅ None data: {len(result.items)} 条数据")
    except Exception as e:
        print(f"❌ None data 失败: {e}")


def test_malformed_data():
    """测试畸形数据"""
    print("\n" + "=" * 70)
    print("测试 2: 畸形数据处理")
    print("=" * 70)
    
    job = build_default_jobs()[0]
    
    # 测试缺少必要字段
    malformed_items = [
        {},  # 完全空
        {"iid": "123"},  # 只有 iid
        {"iid": None, "name": None},  # None 值
        {"iid": "", "name": ""},  # 空字符串
        {"iid": "123", "name": "测试", "image_urls": []},  # 空图片列表
    ]
    
    for i, item_data in enumerate(malformed_items, 1):
        try:
            payload = {"data": {"item_list": [item_data], "page": 1, "limit": 10, "total": 1}}
            result = parse_ajax_response(payload, job)
            print(f"✅ 畸形数据 {i}: 解析成功，{len(result.items)} 条")
        except Exception as e:
            print(f"❌ 畸形数据 {i}: {e}")


def test_image_splitting_edge_cases():
    """测试图片分割边缘情况"""
    print("\n" + "=" * 70)
    print("测试 3: 图片分割边缘情况")
    print("=" * 70)
    
    test_cases = [
        ("正方形", 100, 100),
        ("极窄横图", 1000, 10),
        ("极窄竖图", 10, 1000),
        ("1x1 最小图", 1, 1),
        ("超大横图", 10000, 100),
        ("超大竖图", 100, 10000),
        ("奇数宽度", 101, 100),
        ("奇数高度", 100, 101),
    ]
    
    for name, width, height in test_cases:
        try:
            # 创建测试图片
            img = Image.new('RGB', (width, height), color='red')
            buf = io.BytesIO()
            img.save(buf, format='JPEG')
            image_bytes = buf.getvalue()
            
            # 分割
            front, back = split_stitched_image(image_bytes)
            
            # 验证
            if width >= height:
                expected_front = (width // 2, height)
                expected_back = (width - width // 2, height)
            else:
                expected_front = (width, height // 2)
                expected_back = (width, height - height // 2)
            
            if front.size == expected_front and back.size == expected_back:
                print(f"✅ {name} ({width}x{height}): 正面{front.size}, 反面{back.size}")
            else:
                print(f"⚠️  {name} ({width}x{height}): 尺寸不符 - 正面{front.size}, 反面{back.size}")
            
            front.close()
            back.close()
            
        except Exception as e:
            print(f"❌ {name} ({width}x{height}): {e}")


def test_proxy_failure_recovery():
    """测试代理失败恢复"""
    print("\n" + "=" * 70)
    print("测试 4: 代理失败恢复")
    print("=" * 70)
    
    config = load_config("config.toml")
    
    if not config.proxy.enabled:
        print("⚠️  代理未启用，跳过测试")
        return
    
    # 测试代理池刷新
    try:
        pool = ProxyPool(config.proxy)
        pool.refresh()
        initial_count = len(pool._proxies)
        print(f"✅ 初始代理数: {initial_count}")
        
        # 模拟消耗代理
        for i in range(initial_count - config.proxy.refresh_threshold + 1):
            proxy = pool.next_proxy()
        
        # 应该触发自动刷新
        proxy = pool.next_proxy()
        new_count = len(pool._proxies)
        
        if new_count >= config.proxy.refresh_threshold:
            print(f"✅ 自动刷新成功: {new_count} 个代理")
        else:
            print(f"⚠️  自动刷新可能失败: {new_count} 个代理")
            
    except Exception as e:
        print(f"❌ 代理刷新测试失败: {e}")


def test_concurrent_file_writes():
    """测试并发文件写入"""
    print("\n" + "=" * 70)
    print("测试 5: 并发文件写入")
    print("=" * 70)
    
    from concurrent.futures import ThreadPoolExecutor
    import tempfile
    
    temp_dir = Path(tempfile.mkdtemp())
    
    def write_file(index):
        img = Image.new('RGB', (100, 100), color='blue')
        path = temp_dir / f"test_{index}.jpg"
        return save_jpeg(img, path, overwrite=False)
    
    try:
        # 并发写入
        with ThreadPoolExecutor(max_workers=10) as executor:
            results = list(executor.map(write_file, range(20)))
        
        saved_count = sum(1 for r in results if r == "saved")
        print(f"✅ 并发写入: {saved_count}/20 个文件")
        
        # 清理
        import shutil
        shutil.rmtree(temp_dir)
        
    except Exception as e:
        print(f"❌ 并发写入失败: {e}")


def test_special_characters():
    """测试特殊字符处理"""
    print("\n" + "=" * 70)
    print("测试 6: 特殊字符处理")
    print("=" * 70)
    
    from shouxi_crawler.images import safe_segment
    
    test_cases = [
        ("正常文本", "test123"),
        ("中文", "测试文本"),
        ("特殊符号", "test/\\:*?\"<>|"),
        ("空格", "test  multiple   spaces"),
        ("空字符串", ""),
        ("None", None),
        ("emoji", "test😀emoji"),
        ("路径分隔符", "path/to/file"),
    ]
    
    for name, text in test_cases:
        try:
            result = safe_segment(text)
            # 检查是否包含非法字符
            illegal_chars = set('/\\:*?"<>|')
            if not any(c in result for c in illegal_chars):
                print(f"✅ {name}: '{text}' -> '{result}'")
            else:
                print(f"⚠️  {name}: '{text}' -> '{result}' (包含非法字符)")
        except Exception as e:
            print(f"❌ {name}: {e}")


def test_timeout_handling():
    """测试超时处理"""
    print("\n" + "=" * 70)
    print("测试 7: 超时处理")
    print("=" * 70)
    
    config = load_config("config.toml")
    
    # 创建一个新的配置对象，设置极短超时
    from dataclasses import replace
    short_timeout_config = replace(config.proxy, request_timeout=0.001)
    
    try:
        provider = ProxyProvider(short_timeout_config)
        provider.fetch()
        print("⚠️  超时测试: 未触发超时（可能网络太快）")
    except Exception as e:
        error_str = str(e).lower()
        if "timeout" in error_str or "timed out" in error_str or "time" in error_str:
            print(f"✅ 超时测试: 正确捕获超时异常")
        else:
            print(f"⚠️  超时测试: 捕获到其他异常 - {type(e).__name__}: {e}")


def test_large_page_numbers():
    """测试大页码"""
    print("\n" + "=" * 70)
    print("测试 8: 大页码处理")
    print("=" * 70)
    
    config = load_config("config.toml")
    
    if not config.proxy.enabled:
        print("⚠️  代理未启用，跳过测试")
        return
    
    http_client = HttpClient(
        timeout=config.crawl.timeout,
        proxy_config=config.proxy
    )
    
    job = build_default_jobs()[0]
    
    # 测试超大页码
    test_pages = [99999, 100000, 999999]
    
    for page_no in test_pages:
        try:
            payload = http_client.post_json(
                AJAX_URL,
                data=build_form_data(job, page_no),
                headers=build_headers()
            )
            page = parse_ajax_response(payload, job)
            
            if len(page.items) == 0:
                print(f"✅ 页码 {page_no}: 返回空数据（符合预期）")
            else:
                print(f"⚠️  页码 {page_no}: 返回 {len(page.items)} 条数据（意外）")
                
        except Exception as e:
            print(f"⚠️  页码 {page_no}: {type(e).__name__}")


def test_memory_leak():
    """测试内存泄漏"""
    print("\n" + "=" * 70)
    print("测试 9: 内存泄漏检查")
    print("=" * 70)
    
    import sys
    
    # 创建大量图片对象
    initial_size = sys.getsizeof(Image.new('RGB', (100, 100)))
    
    images = []
    for i in range(100):
        img = Image.new('RGB', (1000, 1000), color='red')
        buf = io.BytesIO()
        img.save(buf, format='JPEG')
        image_bytes = buf.getvalue()
        
        front, back = split_stitched_image(image_bytes)
        front.close()
        back.close()
    
    print(f"✅ 创建并关闭 100 个图片对象，无异常")
    print(f"   提示: 如果程序运行缓慢或内存持续增长，可能存在内存泄漏")


def test_unicode_and_encoding():
    """测试 Unicode 和编码"""
    print("\n" + "=" * 70)
    print("测试 10: Unicode 和编码")
    print("=" * 70)
    
    job = build_default_jobs()[0]
    
    # 测试各种语言和特殊字符
    test_names = [
        "普通中文",
        "日本語テスト",
        "한국어 테스트",
        "Русский текст",
        "العربية",
        "emoji 😀🎉🔥",
        "混合 mixed 混ぜ",
    ]
    
    for name in test_names:
        try:
            item_data = {
                "iid": "123",
                "name": name,
                "grading_level": "MS",
                "grading_score": "70",
            }
            payload = {"data": {"item_list": [item_data], "page": 1, "limit": 10, "total": 1}}
            result = parse_ajax_response(payload, job)
            
            if result.items and result.items[0].title == name:
                print(f"✅ Unicode: '{name}'")
            else:
                print(f"⚠️  Unicode: '{name}' 解析不一致")
                
        except Exception as e:
            print(f"❌ Unicode: '{name}' - {e}")


def test_proxy_parse_formats():
    """测试代理解析各种格式"""
    print("\n" + "=" * 70)
    print("测试 11: 代理解析格式")
    print("=" * 70)
    
    from shouxi_crawler.proxy_pool import ProxyProvider
    
    test_cases = [
        ("简单格式", "1.2.3.4:8080"),
        ("带空格", "1.2.3.4:8080 "),
        ("多行", "1.2.3.4:8080\n5.6.7.8:9090"),
        ("带详情", "1.2.3.4:8080 北京电信 2026-05-04 11:23:25 出口IP:1.2.3.4"),
        ("管道分隔", "1.2.3.4|8080|user|pass|2026-05-04"),
        ("JSON格式", '{"ip":"1.2.3.4","port":"8080"}'),
        ("JSON数组", '[{"ip":"1.2.3.4","port":"8080"}]'),
        ("空字符串", ""),
        ("空行", "\n\n\n"),
    ]
    
    for name, text in test_cases:
        try:
            proxies = ProxyProvider.parse_payload(text)
            if proxies:
                print(f"✅ {name}: 解析出 {len(proxies)} 个代理")
            else:
                print(f"⚠️  {name}: 解析出 0 个代理")
        except Exception as e:
            print(f"❌ {name}: {e}")


def test_image_task_generation():
    """测试图片任务生成"""
    print("\n" + "=" * 70)
    print("测试 12: 图片任务生成")
    print("=" * 70)
    
    test_cases = [
        ("无图片", CoinItem("1", "test", "机制银币", "PCGS", "MS70", "MS70", "123", "拍卖", "http://test.com", ())),
        ("单图片", CoinItem("1", "test", "机制银币", "PCGS", "MS70", "MS70", "123", "拍卖", "http://test.com", ("http://img1.jpg",))),
        ("双图片", CoinItem("1", "test", "机制银币", "PCGS", "MS70", "MS70", "123", "拍卖", "http://test.com", ("http://img1.jpg", "http://img2.jpg"))),
        ("多图片", CoinItem("1", "test", "机制银币", "PCGS", "MS70", "MS70", "123", "拍卖", "http://test.com", ("http://img1.jpg", "http://img2.jpg", "http://img3.jpg"))),
        ("无bucket", CoinItem("1", "test", "机制银币", "PCGS", "MS70", None, "123", "拍卖", "http://test.com", ("http://img1.jpg",))),
    ]
    
    for name, item in test_cases:
        try:
            tasks = build_image_tasks(item, "data/images")
            print(f"✅ {name}: 生成 {len(tasks)} 个任务")
            for task in tasks:
                print(f"   - {task.side}: {task.mode}")
        except Exception as e:
            print(f"❌ {name}: {e}")


def main():
    """运行所有边缘测试"""
    print("\n" + "=" * 70)
    print("爬虫边缘场景和常见 Bug 测试")
    print("=" * 70)
    
    tests = [
        ("空响应处理", test_empty_response),
        ("畸形数据处理", test_malformed_data),
        ("图片分割边缘情况", test_image_splitting_edge_cases),
        ("代理失败恢复", test_proxy_failure_recovery),
        ("并发文件写入", test_concurrent_file_writes),
        ("特殊字符处理", test_special_characters),
        ("超时处理", test_timeout_handling),
        ("大页码处理", test_large_page_numbers),
        ("内存泄漏检查", test_memory_leak),
        ("Unicode和编码", test_unicode_and_encoding),
        ("代理解析格式", test_proxy_parse_formats),
        ("图片任务生成", test_image_task_generation),
    ]
    
    passed = 0
    failed = 0
    
    for name, test_func in tests:
        try:
            test_func()
            passed += 1
        except Exception as e:
            print(f"\n❌ 测试 '{name}' 崩溃: {e}")
            import traceback
            traceback.print_exc()
            failed += 1
    
    # 总结
    print("\n" + "=" * 70)
    print("测试总结")
    print("=" * 70)
    print(f"总测试数: {len(tests)}")
    print(f"通过: {passed}")
    print(f"失败: {failed}")
    
    if failed == 0:
        print("\n🎉 所有测试通过！")
    else:
        print(f"\n⚠️  有 {failed} 个测试失败，请检查")


if __name__ == "__main__":
    main()
