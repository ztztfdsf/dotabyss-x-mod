# -*- coding: utf-8 -*-
"""绕过 git push（代理 TLS 经常被掐断），直接用 GitHub Git Data API 提交指定文件。

用法：
    py -3 tools/gh_commit.py                       # 提交本地 HEAD 那次 commit 里改动的文件
    py -3 tools/gh_commit.py README.md docs/*.md   # 只提交指定路径（相对项目根）

行为：以远端 main 当前 tip 为 parent，把指定文件内容做成 blob → tree → commit，
再 PATCH refs/heads/main。提交信息取本地 HEAD 的 message。

Token 不入库：优先环境变量 GH_TOKEN，否则读项目根的 _gh_token.txt（.gitignore 已排除 _*）。
"""
import base64
import json
import os
import subprocess
import sys

import requests

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OWNER_REPO = 'ztztfdsf/dotabyss-x-mod'
API = f'https://api.github.com/repos/{OWNER_REPO}'
PROXY = {'http': 'http://127.0.0.1:7890', 'https': 'http://127.0.0.1:7890'}


def load_token():
    t = os.environ.get('GH_TOKEN')
    if t:
        return t.strip()
    p = os.path.join(ROOT, '_gh_token.txt')
    if os.path.isfile(p):
        return open(p, encoding='utf-8').read().strip()
    sys.exit('缺 GitHub token：设环境变量 GH_TOKEN，或在项目根建 _gh_token.txt')


H = {'Authorization': f'Bearer {load_token()}', 'Accept': 'application/vnd.github+json'}


def gh(method, path, **kw):
    import time
    for _ in range(4):
        try:
            r = requests.request(method, API + path, headers=H, proxies=PROXY, timeout=90, **kw)
            if r.status_code in (200, 201):
                return r.json()
            print('HTTP', r.status_code, r.text[:300])
            if r.status_code in (401, 403, 409, 422):
                raise SystemExit(f'API 拒绝 {method} {path}: {r.status_code}')
        except SystemExit:
            raise
        except Exception as e:
            print('retry', type(e).__name__, e)
        time.sleep(3)
    raise SystemExit('API 失败 ' + path)


def remote_tip():
    return gh('GET', '/git/ref/heads/main')['object']['sha']


def changed_files():
    out = subprocess.check_output(
        ['git', 'diff-tree', '--no-commit-id', '--name-only', '-r', 'HEAD'], cwd=ROOT, text=True)
    return [p for p in out.splitlines() if p.strip()]


def deleted_files():
    """本地 HEAD 里被删掉的路径（git rm --cached 或真删）。这些需要从远端 tree 里移除。"""
    out = subprocess.check_output(
        ['git', 'diff-tree', '--no-commit-id', '--name-only', '--diff-filter=D', '-r', 'HEAD'],
        cwd=ROOT, text=True)
    return [p for p in out.splitlines() if p.strip()]


def main():
    files = sys.argv[1:] or changed_files()
    # 删除集合与「是否显式传参」无关：`git rm --cached` 后本地文件还在，
    # 只看 isfile 会把它当成待上传内容（历史踩过：私钥被反复推回公开仓库）。
    gone = set(deleted_files())
    if not files and not gone:
        sys.exit('没有待提交文件')
    print('待提交文件', len(files), '待删除', len(gone))
    tip = remote_tip()
    base_tree = gh('GET', f'/git/commits/{tip}')['tree']['sha']
    tree = []
    for p in files:
        p = p.replace('\\', '/')
        full = os.path.join(ROOT, p)
        # 删除判断必须放在最前：`git rm --cached` 只把文件移出索引，本地文件还在，
        # 先判 isfile 会把私钥当成“要上传的内容”再推一遍（历史踩过）。
        if p in gone:
            tree.append({'path': p, 'mode': '100644', 'type': 'blob', 'sha': None})
            print(' 删除', p)
            continue
        if not os.path.isfile(full):
            print(' 跳过（不存在）', p)
            continue
        data = open(full, 'rb').read()
        blob = gh('POST', '/git/blobs',
                  json={'content': base64.b64encode(data).decode(), 'encoding': 'base64'})
        tree.append({'path': p, 'mode': '100644', 'type': 'blob', 'sha': blob['sha']})
        print(' blob', p, len(data))
    # 显式指定的路径列表里可能漏掉被删的，补上
    present = {t['path'] for t in tree}
    for p in gone:
        if p not in present:
            tree.append({'path': p, 'mode': '100644', 'type': 'blob', 'sha': None})
            print(' 删除(补)', p)
    if not tree:
        sys.exit('没有可提交内容')
    new_tree = gh('POST', '/git/trees', json={'base_tree': base_tree, 'tree': tree})
    msg = subprocess.check_output(['git', 'log', '-1', '--pretty=%B'], cwd=ROOT, text=True).strip()
    new_commit = gh('POST', '/git/commits',
                    json={'message': msg, 'tree': new_tree['sha'], 'parents': [tip]})
    gh('PATCH', '/git/refs/heads/main', json={'sha': new_commit['sha'], 'force': False})
    print('远端新提交', new_commit['sha'])
    print('本地 HEAD  ', subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip())


if __name__ == '__main__':
    main()
