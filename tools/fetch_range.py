#!/usr/bin/env python3
"""分块并行 + 断点续传的大文件下载器（给官方 APK 这种单连接被掐的源用）。

用法:
    py -3 tools/fetch_range.py <url> <输出文件> [--chunk 4M] [--jobs 12] [--proxy http://127.0.0.1:7890]

行为:
  - 先 HEAD 拿 Content-Length，必须 >0
  - 按 chunk 切块，每块写成 <输出>.parts/<index> 独立文件（已存在且大小对就跳过 → 支持断点续传）
  - ThreadPoolExecutor 并发拉 Range，单块失败重试 5 次，逐次退避
  - 全部完成后按序拼接，校验总字节数 == Content-Length
"""
import argparse
import os
import shutil
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

_lock = threading.Lock()


def human(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f}{u}"
        n /= 1024
    return f"{n:.1f}TB"


def parse_size(s):
    s = s.strip().upper()
    mult = 1
    for suffix, m in (("K", 1024), ("M", 1024**2), ("G", 1024**3)):
        if s.endswith(suffix):
            mult = m
            s = s[:-1]
            break
    return int(float(s) * mult)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("output")
    ap.add_argument("--chunk", default="4M")
    ap.add_argument("--jobs", type=int, default=12)
    ap.add_argument("--proxy", default="http://127.0.0.1:7890")
    ap.add_argument("--retries", type=int, default=8)
    ap.add_argument("--timeout", type=int, default=300)
    args = ap.parse_args()

    proxies = {"http": args.proxy, "https": args.proxy} if args.proxy else None
    chunk = parse_size(args.chunk)

    head = requests.head(args.url, proxies=proxies, timeout=60, allow_redirects=True)
    total = int(head.headers.get("Content-Length") or 0)
    if total <= 0:
        sys.exit(f"HEAD 没拿到 Content-Length: {head.status_code} {head.headers}")
    accept = head.headers.get("Accept-Ranges", "")
    print(f"总大小 {total} ({human(total)})  Accept-Ranges={accept}  chunk={human(chunk)}  jobs={args.jobs}")

    parts_dir = args.output + ".parts"
    os.makedirs(parts_dir, exist_ok=True)
    ranges = []
    off = 0
    idx = 0
    while off < total:
        end = min(off + chunk, total) - 1
        ranges.append((idx, off, end))
        off = end + 1
        idx += 1
    print(f"切 {len(ranges)} 块")

    def path_of(i):
        return os.path.join(parts_dir, f"{i:05d}")

    done = 0
    done_bytes = 0
    t0 = time.time()

    def fetch(item):
        i, start, end = item
        p = path_of(i)
        want = end - start + 1
        if os.path.exists(p) and os.path.getsize(p) == want:
            return i, want, True
        for attempt in range(args.retries):
            try:
                r = requests.get(
                    args.url,
                    headers={"Range": f"bytes={start}-{end}"},
                    proxies=proxies,
                    timeout=(args.timeout, args.timeout),
                    stream=True,
                )
                if r.status_code not in (200, 206):
                    raise RuntimeError(f"HTTP {r.status_code}")
                buf = bytearray()
                for c in r.iter_content(131072):
                    buf += c
                if len(buf) != want:
                    raise RuntimeError(f"short {len(buf)}/{want}")
                with open(p, "wb") as f:
                    f.write(buf)
                return i, want, True
            except Exception as e:  # noqa: BLE001
                last_err = f"{type(e).__name__}: {str(e)[:120]}"
                if attempt == args.retries - 1:
                    with _lock:
                        errors[i] = last_err
                    return i, 0, False
                time.sleep(min(2.0 * (attempt + 1), 8.0))
        return i, 0, False

    failed = []
    errors = {}
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:
        futs = [ex.submit(fetch, item) for item in ranges]
        for fut in as_completed(futs):
            i, n, ok = fut.result()
            with _lock:
                done += 1
                if ok:
                    done_bytes += n
                else:
                    failed.append(i)
                dt = time.time() - t0
                rate = done_bytes / dt if dt > 0 else 0
                print(
                    f"\r{done}/{len(ranges)} 块  {human(done_bytes)}/{human(total)}  {rate/1048576:.2f}MB/s",
                    end="",
                    flush=True,
                )
    print()
    if failed:
        for i in failed[:5]:
            print(f"  块 {i}: {errors.get(i)}")
        sys.exit(f"{len(failed)} 块失败: {failed[:20]}  —— 重跑本命令会跳过已完成块继续")

    out_tmp = args.output + ".merging"
    with open(out_tmp, "wb") as out:
        for i, _, _ in ranges:
            with open(path_of(i), "rb") as f:
                shutil.copyfileobj(f, out, 1024 * 1024)
    got = os.path.getsize(out_tmp)
    if got != total:
        sys.exit(f"拼接后 {got} != {total}")
    os.replace(out_tmp, args.output)
    shutil.rmtree(parts_dir, ignore_errors=True)
    print(f"OK {args.output} {got} ({human(got)})  耗时 {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
