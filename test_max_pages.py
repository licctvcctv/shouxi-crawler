#!/usr/bin/env python3
"""
测试最大页数附近的访问
"""

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from shouxi_crawler.config import load_config
from shouxi_crawler.http_client import HttpClient
from shouxi_crawler.shouxi_api import AJAX_URL, build_form_data, build_headers, parse_ajax_response
from shouxi_crawler.jobs import build_default_jobs


def test_page(page_no: int, job, http_client):
    """测试单个页面"""
    try:
        start = time.time()
        payload = http_client.post_json(
            AJAX_URL,
            data=build_form_data(job, page_no),
            headers=build_headers()
        )
        elapsed = time.time() - start
        page = parse_ajax_response(payload, job)
        return (page_no, True, len(page.items), page.total, elapsed, None)
    except Exception as e:
        return (page_no, False, 0, 0, 0, str(e)[:100])


def main():
    print("\n" + "=" * 70)
    print("测试最大页数访问")
    print("=" * 70)
    
    config = load_config("config.toml")
    
    if not config.proxy.enabled:
        print("\n⚠️  代理未启用")
        return
    
    http_client = HttpClient(
        timeout=config.crawl.timeout,
        proxy_config=config.proxy
    )
    
    jobs = build_default_jobs()
    job = jobs[0]
    
    print(f"\n任务: {job.category_name} - {job.service_name}")
    print(f"代理配置: {config.proxy.num} 个代理, {config.proxy.max_retries} 次重试")
    print(f"并发线程: {config.crawl.page_workers}")
    
    # 先获取第1页，确定总数
    print("\n获取第1页以确定总数...")
    payload = http_client.post_json(
        AJAX_URL,
        data=build_form_data(job, 1),
        headers=build_headers()
    )
    page = parse_ajax_response(payload, job)
    
    total_items = page.total
    items_per_page = page.limit
    max_page = (total_items + items_per_page - 1) // items_per_page
    
    print(f"\n数据统计:")
    print(f"  总条目数: {total_items:,}")
    print(f"  每页条数: {items_per_page}")
    print(f"  理论最大页: {max_page:,}")
    
    # 测试最大页附近的页面
    test_pages = [
        1,                    # 第一页
        100,                  # 前面
        1000,                 # 中间
        max_page - 100,       # 接近最后
        max_page - 50,
        max_page - 10,
        max_page - 5,
        max_page - 1,
        max_page,             # 最后一页
        max_page + 1,         # 超出范围
    ]
    
    # 去重并排序
    test_pages = sorted(set(p for p in test_pages if p > 0))
    
    print(f"\n测试页面: {test_pages}")
    print("\n开始并行测试...\n")
    
    start_time = time.time()
    results = []
    
    with ThreadPoolExecutor(max_workers=config.crawl.page_workers) as executor:
        futures = {
            executor.submit(test_page, page_no, job, http_client): page_no
            for page_no in test_pages
        }
        
        for future in as_completed(futures):
            page_no, success, items, total, elapsed, error = future.result()
            results.append((page_no, success, items, total, elapsed, error))
            
            if success:
                status = "✅" if items > 0 else "⚠️ "
                print(f"{status} 页面 {page_no:>5}: {items:>2} 条数据 | {elapsed:.2f}s")
            else:
                print(f"❌ 页面 {page_no:>5}: 失败 - {error}")
    
    total_time = time.time() - start_time
    
    # 统计
    results.sort(key=lambda x: x[0])
    success_count = sum(1 for r in results if r[1])
    has_data_count = sum(1 for r in results if r[1] and r[2] > 0)
    
    print("\n" + "=" * 70)
    print("测试结果")
    print("=" * 70)
    print(f"测试页数: {len(test_pages)}")
    print(f"成功访问: {success_count}/{len(test_pages)} ({success_count*100/len(test_pages):.1f}%)")
    print(f"有数据: {has_data_count}/{len(test_pages)}")
    print(f"总耗时: {total_time:.2f}s")
    
    # 找出最后一个有数据的页面
    last_valid = max((r[0] for r in results if r[1] and r[2] > 0), default=0)
    first_empty = min((r[0] for r in results if r[1] and r[2] == 0), default=0)
    
    print(f"\n页面范围:")
    print(f"  最后有数据的页: {last_valid:,}")
    print(f"  第一个空页: {first_empty:,}" if first_empty > 0 else "  第一个空页: 未发现")
    
    if last_valid >= max_page:
        print(f"  ✅ 成功访问到理论最大页 ({max_page:,})")
    elif last_valid >= max_page - 10:
        print(f"  ✅ 接近理论最大页 (差 {max_page - last_valid} 页)")
    else:
        print(f"  ⚠️  距离理论最大页还有 {max_page - last_valid:,} 页")
    
    # 显示详细结果
    print(f"\n详细结果:")
    print(f"{'页码':<8} {'状态':<6} {'数据条数':<10} {'耗时':<10} {'说明'}")
    print("-" * 70)
    for page_no, success, items, total, elapsed, error in results:
        if success:
            status = "成功"
            data = f"{items} 条"
            time_str = f"{elapsed:.2f}s"
            note = ""
            if items == 0:
                note = "（空页）"
            elif page_no == max_page:
                note = "（最后一页）"
            elif page_no > max_page:
                note = "（超出范围）"
            print(f"{page_no:<8} {status:<6} {data:<10} {time_str:<10} {note}")
        else:
            status = "失败"
            error_short = error[:40] + "..." if len(error) > 40 else error
            print(f"{page_no:<8} {status:<6} -          -          {error_short}")
    
    # 代理使用建议
    fail_count = len(test_pages) - success_count
    if fail_count > 0:
        print(f"\n💡 建议:")
        print(f"  - 有 {fail_count} 个页面访问失败")
        print(f"  - 当前代理数: {config.proxy.num}, 重试次数: {config.proxy.max_retries}")
        if fail_count > 2:
            print(f"  - 建议增加代理数量到 30-50 个")
            print(f"  - 建议增加重试次数到 5-10 次")


if __name__ == "__main__":
    main()
