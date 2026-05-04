from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Iterable

from .images import build_image_tasks, save_bytes, save_jpeg, split_stitched_image
from .index import CsvIndex
from .jobs import build_default_jobs, filter_jobs
from .models import AppConfig, ExportJob, ImageTask, TaskResult
from .shouxi_api import AJAX_URL, build_form_data, build_headers, parse_ajax_response
from .state import CrawlState, clear_state, load_state, save_state


DEFAULT_INDEX_NAME = "index.csv"


def fetch_ajax_pages(
    http_client,
    job: ExportJob,
    page_numbers: Iterable[int],
    *,
    timeout: float,
    page_workers: int = 1,
) -> list[tuple[int, dict]]:
    page_list = list(page_numbers)
    if not page_list:
        return []
    page_workers = max(1, int(page_workers or 1))
    if page_workers == 1 or len(page_list) == 1:
        return [
            (page_no, http_client.post_json(AJAX_URL, data=build_form_data(job, page_no), headers=build_headers()))
            for page_no in page_list
        ]

    def fetch_one(page_no: int) -> tuple[int, dict]:
        return page_no, http_client.post_json(AJAX_URL, data=build_form_data(job, page_no), headers=build_headers())

    indexed_results: list[tuple[int, tuple[int, dict]]] = []
    with ThreadPoolExecutor(max_workers=page_workers) as executor:
        futures = {executor.submit(fetch_one, page_no): index for index, page_no in enumerate(page_list)}
        for future in as_completed(futures):
            indexed_results.append((futures[future], future.result()))
    return [result for _, result in sorted(indexed_results, key=lambda item: item[0])]


def group_image_tasks(tasks: Iterable[ImageTask]) -> list[list[tuple[int, ImageTask]]]:
    direct_groups: list[list[tuple[int, ImageTask]]] = []
    split_groups: dict[str, list[tuple[int, ImageTask]]] = {}
    for index, task in enumerate(tasks):
        if task.mode == "split":
            split_groups.setdefault(task.source_url, []).append((index, task))
        else:
            direct_groups.append([(index, task)])
    groups = direct_groups + list(split_groups.values())
    groups.sort(key=lambda group: group[0][0])
    return groups


def run_image_task_group(http_client, indexed_tasks: list[tuple[int, ImageTask]], *, overwrite: bool) -> list[tuple[int, TaskResult]]:
    try:
        first_task = indexed_tasks[0][1]
        if first_task.mode == "direct":
            index, task = indexed_tasks[0]
            data = http_client.get_bytes(task.source_url)
            status = save_bytes(data, task.output_path, overwrite=overwrite)
            return [(index, TaskResult(task.item, task.side, task.mode, task.source_url, task.output_path, status))]

        data = http_client.get_bytes(first_task.source_url)
        front, back = split_stitched_image(data)
        try:
            results: list[tuple[int, TaskResult]] = []
            for index, task in indexed_tasks:
                image = front if task.side == "front" else back
                status = save_jpeg(image, task.output_path, overwrite=overwrite)
                results.append((index, TaskResult(task.item, task.side, task.mode, task.source_url, task.output_path, status)))
            return results
        finally:
            front.close()
            back.close()
    except Exception as exc:
        return [
            (index, TaskResult(task.item, task.side, task.mode, task.source_url, task.output_path, "error", str(exc)))
            for index, task in indexed_tasks
        ]


def run_image_tasks(
    http_client,
    tasks: Iterable[ImageTask],
    *,
    overwrite: bool,
    dry_run: bool,
    image_workers: int = 1,
) -> list[TaskResult]:
    task_list = list(tasks)
    if dry_run:
        return [TaskResult(task.item, task.side, task.mode, task.source_url, task.output_path, "dry-run") for task in task_list]
    groups = group_image_tasks(task_list)
    if not groups:
        return []

    image_workers = max(1, int(image_workers or 1))
    indexed_results: list[tuple[int, TaskResult]] = []
    if image_workers == 1 or len(groups) == 1:
        for group in groups:
            indexed_results.extend(run_image_task_group(http_client, group, overwrite=overwrite))
    else:
        with ThreadPoolExecutor(max_workers=image_workers) as executor:
            futures = [executor.submit(run_image_task_group, http_client, group, overwrite=overwrite) for group in groups]
            for future in as_completed(futures):
                indexed_results.extend(future.result())
    return [result for _, result in sorted(indexed_results, key=lambda item: item[0])]


def crawl(config: AppConfig, http_client) -> int:
    crawl_config = config.crawl
    output_dir = Path(crawl_config.output)
    index_path = output_dir / DEFAULT_INDEX_NAME
    state_file = Path(crawl_config.state_file)
    jobs = filter_jobs(build_default_jobs(), set(crawl_config.categories), set(crawl_config.services))
    resume_state = load_state(state_file) if crawl_config.resume else None
    if not crawl_config.resume:
        clear_state(state_file)

    start_job_index = resume_state.job_index if resume_state else 0
    processed_items = resume_state.processed_items if resume_state else 0
    saved_images = resume_state.saved_images if resume_state else 0
    skipped_items = resume_state.skipped_items if resume_state else 0
    error_images = resume_state.error_images if resume_state else 0

    logging.info("任务数: %s", len(jobs))
    logging.info("分页线程数: %s", max(1, crawl_config.page_workers))
    logging.info("图片线程数: %s", max(1, crawl_config.image_workers))
    logging.info("代理池: %s", "启用" if config.proxy.enabled else "关闭")
    logging.info("断点续爬: %s", "启用" if crawl_config.resume else "关闭")
    if resume_state:
        logging.info("续爬位置: job_index=%s next_page=%s", resume_state.job_index, resume_state.next_page)

    def record_state(job_index: int, next_page: int) -> None:
        if not crawl_config.resume:
            return
        save_state(
            state_file,
            CrawlState(
                job_index=job_index,
                next_page=next_page,
                processed_items=processed_items,
                saved_images=saved_images,
                skipped_items=skipped_items,
                error_images=error_images,
            ),
        )

    with CsvIndex(index_path) as index:
        for job_index, job in enumerate(jobs):
            if job_index < start_job_index:
                continue
            if crawl_config.limit_items and processed_items >= crawl_config.limit_items:
                break
            page_no = (
                max(crawl_config.start_page, resume_state.next_page)
                if resume_state and job_index == start_job_index
                else crawl_config.start_page
            )
            pages_done = max(0, page_no - crawl_config.start_page)
            reached_job_end = False
            logging.info("开始 %s %s", job.category_name, job.service_name)
            while True:
                if crawl_config.max_pages and pages_done >= crawl_config.max_pages:
                    break
                if crawl_config.limit_items and processed_items >= crawl_config.limit_items:
                    break
                if reached_job_end:
                    break

                remaining_pages = crawl_config.max_pages - pages_done if crawl_config.max_pages else crawl_config.page_workers
                batch_size = max(1, min(max(1, crawl_config.page_workers), remaining_pages))
                batch_pages = list(range(page_no, page_no + batch_size))
                fetched_pages = fetch_ajax_pages(http_client, job, batch_pages, timeout=crawl_config.timeout, page_workers=crawl_config.page_workers)

                for fetched_page_no, payload in fetched_pages:
                    if crawl_config.limit_items and processed_items >= crawl_config.limit_items:
                        break
                    page = parse_ajax_response(payload, job, include_vf_details=crawl_config.include_vf_details)
                    pages_done += 1
                    logging.info("%s %s 第 %s 页: %s 条 / total=%s", job.category_name, job.service_name, fetched_page_no, len(page.items), page.total)
                    if not page.items:
                        reached_job_end = True
                        break

                    page_tasks: list[ImageTask] = []
                    for item in page.items:
                        if crawl_config.limit_items and processed_items >= crawl_config.limit_items:
                            break
                        if not item.bucket:
                            skipped_items += 1
                            continue
                        tasks = build_image_tasks(item, output_dir)
                        if not tasks:
                            skipped_items += 1
                            continue
                        page_tasks.extend(tasks)
                        processed_items += 1

                    results = run_image_tasks(
                        http_client,
                        page_tasks,
                        overwrite=crawl_config.overwrite,
                        dry_run=crawl_config.dry_run,
                        image_workers=crawl_config.image_workers,
                    )
                    for result in results:
                        index.write(result)
                        if result.status in {"saved", "dry-run", "exists"}:
                            saved_images += 1
                        if result.status == "error":
                            error_images += 1

                    record_state(job_index, fetched_page_no + 1)

                    if page.limit <= 0 or fetched_page_no * page.limit >= page.total:
                        reached_job_end = True
                        break

                page_no += len(fetched_pages)
                if crawl_config.delay > 0:
                    time.sleep(crawl_config.delay)

            record_state(job_index + 1, crawl_config.start_page)

    clear_state(state_file)

    logging.info("完成: processed=%s images=%s skipped=%s image_errors=%s index=%s", processed_items, saved_images, skipped_items, error_images, index_path)
    return 1 if error_images else 0
