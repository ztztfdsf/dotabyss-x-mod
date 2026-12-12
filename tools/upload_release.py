import requests, os, sys, time, json

sys.stdout.reconfigure(encoding='utf-8')

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(REPO, 'build')


def load_token():
    """Token 不入库：优先环境变量 GH_TOKEN，否则读项目根的 _gh_token.txt（.gitignore 已排除 _*）。"""
    t = os.environ.get('GH_TOKEN')
    if t:
        return t.strip()
    p = os.path.join(REPO, '_gh_token.txt')
    if os.path.isfile(p):
        return open(p, encoding='utf-8').read().strip()
    sys.exit('缺 GitHub token：设环境变量 GH_TOKEN，或在项目根建 _gh_token.txt')


T = load_token()
P = {'http': 'http://127.0.0.1:7890', 'https': 'http://127.0.0.1:7890'}
H = {"Authorization": "Bearer " + T, "Accept": "application/vnd.github+json"}

# 用法：py -3 tools/upload_release.py <apk路径> <release_id> [asset名]
APK = sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "release", "dotabyss-1.19.1-mod-v26-zh_V2.apk")
RID = int(sys.argv[2]) if len(sys.argv) > 2 else 0
NAME = sys.argv[3] if len(sys.argv) > 3 else os.path.basename(APK)
if not RID:
    sys.exit("用法: py -3 tools/upload_release.py <apk> <release_id> [asset名]")
size = os.path.getsize(APK)
print("size", size, flush=True)


class Prog:
    def __init__(self, f, total):
        self.f = f
        self.total = total
        self.done = 0
        self.t0 = time.time()

    def read(self, n=-1):
        b = self.f.read(n)
        self.done += len(b)
        el = time.time() - self.t0
        if el > 0 and int(el) % 1 == 0:
            pass
        return b

    def __len__(self):
        return self.total


url = f"https://uploads.github.com/repos/ztztfdsf/dotabyss-x-mod/releases/{RID}/assets?name={NAME}"
with open(APK, "rb") as f:
    pr = Prog(f, size)
    r = requests.post(url, data=pr,
                      headers={"Authorization": "Bearer " + T,
                               "Content-Type": "application/octet-stream",
                               "Content-Length": str(size)},
                      proxies=P, timeout=(20, 2400))
print("status", r.status_code, flush=True)
print(r.text[:400], flush=True)
if r.status_code != 201:
    # 发布链路最后一跳，失败必须硬报：否则 `py ... && 下一步` 会把空 Release 当成功发出去
    sys.exit(f"上传失败 {r.status_code}: {r.text[:400]}")
d = r.json()
print("ASSET_OK", d['id'], d['name'], d['state'], d['size'], d.get('digest'))
if d['size'] != size:
    sys.exit(f"远端 size {d['size']} != 本地 {size}")