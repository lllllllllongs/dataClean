"""工具函数"""
import re
import hashlib


def url_to_id(url: str) -> str:
    return hashlib.md5(url.encode()).hexdigest()[:12]


def sanitize_filename(name: str, max_len: int = 80) -> str:
    name = re.sub(r'[<>:"/\\|?*]', '_', name)
    return name.strip('. ')[:max_len]


def detect_platform(url: str) -> str:
    mapping = {
        'bilibili.com': 'bilibili', 'b23.tv': 'bilibili',
        'youtube.com': 'youtube', 'youtu.be': 'youtube',
        'douyin.com': 'douyin', 'tiktok.com': 'tiktok',
        'xiaohongshu.com': 'xiaohongshu', 'xhslink.com': 'xiaohongshu',
        'kuaishou.com': 'kuaishou', 'weibo.com': 'weibo',
    }
    for key, val in mapping.items():
        if key in url.lower():
            return val
    return 'unknown'