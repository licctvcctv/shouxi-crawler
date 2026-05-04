from __future__ import annotations

import io
import re
from pathlib import Path

from PIL import Image

from .jobs import CATEGORY_SLUGS
from .models import CoinItem, ImageTask


SAFE_PATH_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')  # 只移除 Windows/Unix 非法字符


def safe_segment(value: str, fallback: str = "unknown") -> str:
    r"""
    将字符串转换为安全的文件名/路径段
    
    - 保留中文、日文、韩文等 Unicode 字符
    - 移除文件系统非法字符: < > : " / \ | ? * 和控制字符
    - 将多个空格合并为一个下划线
    - 将路径分隔符 / 替换为 -
    """
    text = str(value or "").strip()
    if not text:
        return fallback
    
    # 替换路径分隔符
    text = text.replace("/", "-").replace("\\", "-")
    
    # 移除非法字符
    text = SAFE_PATH_RE.sub("_", text)
    
    # 合并多个空格为单个下划线
    text = re.sub(r"\s+", "_", text)
    
    # 移除首尾的特殊字符
    text = text.strip("._-")
    
    return text or fallback


def category_slug(category_name: str) -> str:
    return CATEGORY_SLUGS.get(category_name, safe_segment(category_name, "unknown_category"))


def build_image_tasks(item: CoinItem, output_dir: str | Path) -> tuple[ImageTask, ...]:
    if not item.bucket or not item.image_urls:
        return tuple()
    base_dir = Path(output_dir) / category_slug(item.category_name) / item.service / item.bucket
    iid = safe_segment(item.iid, "unknown")
    if len(item.image_urls) >= 2:
        return (
            ImageTask(item, "front", "direct", item.image_urls[0], base_dir / "front" / f"front_iid{iid}.jpg"),
            ImageTask(item, "back", "direct", item.image_urls[1], base_dir / "back" / f"back_iid{iid}.jpg"),
        )
    source_url = item.image_urls[0]
    return (
        ImageTask(item, "front", "split", source_url, base_dir / "front" / f"front_iid{iid}.jpg"),
        ImageTask(item, "back", "split", source_url, base_dir / "back" / f"back_iid{iid}.jpg"),
    )


def split_stitched_image(image_bytes: bytes) -> tuple[Image.Image, Image.Image]:
    """
    分割拼接图片为正反面
    
    规则：始终从长边中间切割
    - 横图（宽>高）：从中间竖切，左边=正面，右边=反面
    - 竖图（高>宽）：从中间横切，上边=正面，下边=反面
    - 正方形：从中间竖切
    """
    with Image.open(io.BytesIO(image_bytes)) as image:
        rgb = image.convert("RGB")
    width, height = rgb.size
    
    # 始终从长边切割
    if width >= height:
        # 横图或正方形：竖切（左右分割）
        mid = width // 2
        front_box = (0, 0, mid, height)
        back_box = (mid, 0, width, height)
    else:
        # 竖图：横切（上下分割）
        mid = height // 2
        front_box = (0, 0, width, mid)
        back_box = (0, mid, width, height)
    
    return rgb.crop(front_box), rgb.crop(back_box)


def save_jpeg(image: Image.Image, path: Path, *, overwrite: bool) -> str:
    if path.exists() and not overwrite:
        return "exists"
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="JPEG", quality=95)
    return "saved"


def save_bytes(data: bytes, path: Path, *, overwrite: bool) -> str:
    if path.exists() and not overwrite:
        return "exists"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return "saved"
