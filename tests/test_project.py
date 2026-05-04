from __future__ import annotations

import io
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from PIL import Image

from shouxi_crawler.config import load_config
from shouxi_crawler.grades import ALLOWED_BUCKETS, bucket_from_grade
from shouxi_crawler.images import build_image_tasks, split_stitched_image
from shouxi_crawler.models import CoinItem, ExportJob, ImageTask, ProxyConfig, ProxyCredential
from shouxi_crawler.proxy_pool import ProxyProvider, ProxyPool, proxy_to_requests_dict
from shouxi_crawler.runner import fetch_ajax_pages, run_image_tasks
from shouxi_crawler.shouxi_api import parse_ajax_response
from shouxi_crawler.state import CrawlState, clear_state, load_state, save_state


class ConfigTests(unittest.TestCase):
    def test_example_config_loads_without_real_proxy_key(self) -> None:
        config = load_config(PROJECT_ROOT / "config.example.toml")

        self.assertFalse(config.proxy.enabled)
        self.assertEqual(config.proxy.authkey, "")
        self.assertEqual(config.crawl.output, PROJECT_ROOT / "data" / "images")
        self.assertEqual(config.crawl.state_file, PROJECT_ROOT / "data" / "crawl_state.json")
        self.assertTrue(config.crawl.resume)
        self.assertGreaterEqual(config.crawl.page_workers, 1)
        self.assertGreaterEqual(config.crawl.image_workers, 1)


class GradeTests(unittest.TestCase):
    def test_requested_grade_buckets(self) -> None:
        for bucket in ["MS60", "MS70", "UNCD", "AU58", "AU55", "AU53", "AU50", "AUD", "XF45", "XF40", "XFD", "VF35", "VF30"]:
            self.assertIn(bucket, ALLOWED_BUCKETS)

        self.assertEqual(bucket_from_grade("UNC", "Details", ""), "UNCD")
        self.assertEqual(bucket_from_grade("AU", "Details", "PCGS AUDetails"), "AUD")
        self.assertEqual(bucket_from_grade("XF-Details", "Cleaned", ""), "XFD")
        self.assertIsNone(bucket_from_grade("VF", "Details", "PCGS VFDetails"))


class ApiParseTests(unittest.TestCase):
    def test_parse_mobile_ajax_response(self) -> None:
        job = ExportJob("机制银币", 1, "PCGS", 1)
        payload = {
            "data": {
                "page": 1,
                "limit": 10,
                "total": 88036,
                "item_list": [
                    {
                        "iid": "1573758",
                        "category": "机制银币>民国中央",
                        "grading_crid": "1",
                        "grading_level": "AU",
                        "grading_score": "50",
                        "rating_no": "90223809",
                        "name": "孙像船洋民国23年壹圆普通 PCGS AU 50",
                        "rate_str": "评级币 PCGS AU50",
                        "item1_img_url": "http://data.shouxi.com/upload/img/a.jpg",
                    }
                ],
            }
        }

        page = parse_ajax_response(payload, job)

        self.assertEqual(page.total, 88036)
        self.assertEqual(page.items[0].bucket, "AU50")
        self.assertEqual(page.items[0].image_urls, ("http://data.shouxi.com/upload/img/a.jpg",))


class ImageTests(unittest.TestCase):
    def test_single_image_becomes_split_front_back_tasks(self) -> None:
        item = CoinItem(
            iid="1573758",
            title="孙像船洋民国23年壹圆普通 PCGS AU 50",
            category_name="机制银币",
            service="PCGS",
            grade_text="AU50",
            bucket="AU50",
            rating_no="90223809",
            auction_name="上海泓盛2026春拍",
            item_url="http://data.shouxi.com/item.php?id=1573758",
            image_urls=("http://data.shouxi.com/upload/img/a.jpg",),
        )

        tasks = build_image_tasks(item, "out")

        self.assertEqual([task.side for task in tasks], ["front", "back"])
        self.assertEqual(tasks[0].mode, "split")
        self.assertEqual(tasks[0].output_path.as_posix(), "out/ji_zhi_yin_bi/PCGS/AU50/front/front_iid1573758.jpg")

    def test_split_horizontal_and_vertical_images(self) -> None:
        horizontal = Image.new("RGB", (8, 4), "red")
        for x in range(4, 8):
            for y in range(4):
                horizontal.putpixel((x, y), (0, 0, 255))
        hbuf = io.BytesIO()
        horizontal.save(hbuf, format="JPEG", quality=100, subsampling=0)

        front, back = split_stitched_image(hbuf.getvalue())
        self.assertEqual(front.size, (4, 4))
        self.assertEqual(back.size, (4, 4))
        self.assertGreater(front.getpixel((1, 1))[0], front.getpixel((1, 1))[2])
        self.assertGreater(back.getpixel((1, 1))[2], back.getpixel((1, 1))[0])

        vertical = Image.new("RGB", (4, 8), "red")
        for x in range(4):
            for y in range(4, 8):
                vertical.putpixel((x, y), (0, 0, 255))
        vbuf = io.BytesIO()
        vertical.save(vbuf, format="JPEG", quality=100, subsampling=0)

        front, back = split_stitched_image(vbuf.getvalue())
        self.assertEqual(front.size, (4, 4))
        self.assertEqual(back.size, (4, 4))


class ProxyTests(unittest.TestCase):
    def test_proxy_provider_builds_douya_params_without_secret_in_template(self) -> None:
        config = ProxyConfig(
            enabled=True,
            authkey="SECRET_FOR_TEST",
            num=7,
            lifetime=0,
            prot=0,
            format="txt",
            cstmfmt="{ip}|{port}|{user}|{pwd}|{deadline}",
            separator="\\r\\n",
            distinct=1,
            detail=1,
            portlen=4,
        )

        params = ProxyProvider(config).build_params()

        self.assertEqual(params["service"], "GetUnl")
        self.assertEqual(params["authkey"], "SECRET_FOR_TEST")
        self.assertEqual(params["num"], 7)
        self.assertEqual(params["lifetime"], 0)
        self.assertEqual(params["prot"], 0)
        self.assertEqual(params["format"], "txt")
        self.assertEqual(params["cstmfmt"], "{ip}|{port}|{user}|{pwd}|{deadline}")
        self.assertEqual(params["separator"], "\\r\\n")
        self.assertEqual(params["distinct"], 1)
        self.assertEqual(params["detail"], 1)
        self.assertEqual(params["portlen"], 4)

    def test_parse_proxy_provider_json_and_txt(self) -> None:
        json_payload = {"ret": 200, "data": [{"ip": "1.2.3.4", "port": "8080", "user": "u", "pwd": "p"}]}
        flat_json_payload = {"ret": 200, "msg": "", "ip": "9.8.7.6", "port": "6200", "user": "", "pwd": ""}
        txt_payload = "5.6.7.8:9000\n"
        detail_txt_payload = "5.6.7.8:9000 江苏连云港电信 2026-05-04 11:30:00\n"
        cstm_payload = "5.6.7.8|9000|u|p|2026-05-04 11:30:00\n"

        self.assertEqual(
            ProxyProvider.parse_payload(json_payload),
            [ProxyCredential("1.2.3.4", "8080", "u", "p")],
        )
        self.assertEqual(
            ProxyProvider.parse_payload(flat_json_payload),
            [ProxyCredential("9.8.7.6", "6200", "", "")],
        )
        self.assertEqual(
            ProxyProvider.parse_payload(txt_payload),
            [ProxyCredential("5.6.7.8", "9000", "", "")],
        )
        self.assertEqual(
            ProxyProvider.parse_payload(detail_txt_payload),
            [ProxyCredential("5.6.7.8", "9000", "", "")],
        )
        self.assertEqual(
            ProxyProvider.parse_payload(cstm_payload),
            [ProxyCredential("5.6.7.8", "9000", "u", "p", "2026-05-04 11:30:00")],
        )

    def test_proxy_url_supports_credentials(self) -> None:
        proxy = ProxyCredential("1.2.3.4", "8080", "user name", "p@ss")
        requests_proxy = proxy_to_requests_dict(proxy, "http")

        self.assertIn("http://user%20name:p%40ss@1.2.3.4:8080", requests_proxy["http"])
        self.assertEqual(requests_proxy["http"], requests_proxy["https"])


class ConcurrencyTests(unittest.TestCase):
    def test_fetch_ajax_pages_runs_concurrently(self) -> None:
        active = 0
        lock = threading.Lock()
        saw_overlap = threading.Event()

        class FakeClient:
            def post_json(self, _url, *, data, headers):
                nonlocal active
                with lock:
                    active += 1
                    if active >= 2:
                        saw_overlap.set()
                try:
                    time.sleep(0.05)
                    return {"data": {"page": int(data["page"])}}
                finally:
                    with lock:
                        active -= 1

        job = ExportJob("机制银币", 1, "PCGS", 1)
        pages = fetch_ajax_pages(FakeClient(), job, [3, 4], timeout=1, page_workers=2)

        self.assertTrue(saw_overlap.is_set())
        self.assertEqual(pages, [(3, {"data": {"page": 3}}), (4, {"data": {"page": 4}})])

    def test_run_image_tasks_runs_direct_downloads_concurrently(self) -> None:
        item = CoinItem("1", "", "机制银币", "PCGS", "MS62", "MS62", "", "", "", ("a.jpg", "b.jpg"))
        active = 0
        lock = threading.Lock()
        saw_overlap = threading.Event()

        class FakeClient:
            def get_bytes(self, _url):
                nonlocal active
                with lock:
                    active += 1
                    if active >= 2:
                        saw_overlap.set()
                try:
                    time.sleep(0.05)
                    return b"fake-image-bytes"
                finally:
                    with lock:
                        active -= 1

        with tempfile.TemporaryDirectory() as tmpdir:
            tasks = (
                ImageTask(item, "front", "direct", "front.jpg", Path(tmpdir) / "front.jpg"),
                ImageTask(item, "back", "direct", "back.jpg", Path(tmpdir) / "back.jpg"),
            )
            results = run_image_tasks(FakeClient(), tasks, overwrite=True, dry_run=False, image_workers=2)

        self.assertTrue(saw_overlap.is_set())
        self.assertEqual([result.status for result in results], ["saved", "saved"])


class StateTests(unittest.TestCase):
    def test_state_round_trip_and_clear(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            state_file = Path(tmpdir) / "state" / "crawl_state.json"
            state = CrawlState(
                job_index=2,
                next_page=55,
                processed_items=100,
                saved_images=200,
                skipped_items=3,
                error_images=1,
            )

            save_state(state_file, state)

            self.assertEqual(load_state(state_file), state)
            clear_state(state_file)
            self.assertIsNone(load_state(state_file))


if __name__ == "__main__":
    unittest.main()
