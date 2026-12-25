"""Build a self-contained Git history dashboard from a trusted local repository."""
import argparse
import json
from pathlib import Path
import re
import sqlite3
import subprocess

import pandas as pd

BASE = Path(__file__).resolve().parent


def git(repo, *args):
    return subprocess.check_output(
        ["git", "-C", str(repo), *args], stderr=subprocess.PIPE, timeout=180
    )


def parse_log(raw):
    """NUL terminates paths. An empty token introduces a commit header."""
    commits, files = [], []
    fields = iter(raw.split(b"\0"))
    current = None
    for token in fields:
        if not token:
            sha = next(fields, None)
            if sha is None:
                break
            if not re.fullmatch(rb"[0-9a-f]{40}|[0-9a-f]{64}", sha):
                raise ValueError("无效提交头")
            current = sha.decode()
            epoch = int(next(fields, b""))
            author = next(fields, b"").decode("utf-8", "replace") or "(unknown)"
            commits.append((current, epoch, author))
            continue
        if current is None:
            raise ValueError("文件记录缺少提交头")
        plus, minus, path = token.lstrip(b"\n").split(b"\t", 2)
        if not path:  # With -z, a rename stores the old and new path separately.
            old, path = next(fields, None), next(fields, None)
            if not old or not path:
                raise ValueError("重命名记录不完整")
        binary = plus == minus == b"-"
        files.append((current, path.decode("utf-8", "replace"),
                      0 if binary else int(plus), 0 if binary else int(minus), int(binary)))
    history = pd.DataFrame(commits, columns=["sha", "epoch", "author"])
    changes = pd.DataFrame(files, columns=["sha", "path", "added", "removed", "binary"])
    return history, changes.astype({"added": int, "removed": int, "binary": int})


def collect(repo, ref):
    if git(repo, "rev-parse", "--is-shallow-repository").strip() == b"true":
        raise ValueError("仓库为浅克隆，请先获取完整历史。")
    tip = git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()
    total = int(git(repo, "rev-list", "--count", tip))
    raw = git(repo, "log", "--no-merges", "--find-renames=50%", "--no-ext-diff",
              "--no-textconv", "--numstat", "-z", "--encoding=UTF-8",
              "--format=%x00%H%x00%ct%x00%an", tip, "--")
    history, changes = parse_log(raw)
    if len(history) != int(git(repo, "rev-list", "--no-merges", "--count", tip)):
        raise ValueError("数据校验失败，日志条数与 Git 不一致。")
    return tip, total, history, changes


def summarize(history, changes):
    if history.empty:
        raise ValueError("所选版本没有可统计的提交。")
    lines = changes.groupby("sha")[["added", "removed", "binary"]].sum()
    detail = history.join(lines, on="sha", validate="one_to_one").fillna(0)
    detail = detail.astype({"added": int, "removed": int, "binary": int})
    detail["date"] = pd.to_datetime(detail.epoch, unit="s", utc=True).dt.strftime("%Y-%m-%d")
    detail["month"] = detail.date.str[:7]
    detail = detail.sort_values(["epoch", "sha"]).reset_index(drop=True)
    monthly = detail.groupby("month").agg(
        commits=("sha", "size"), authors=("author", "nunique"),
        added=("added", "sum"), removed=("removed", "sum"), binary=("binary", "sum"))
    months = pd.period_range(detail.month.iloc[0], detail.month.iloc[-1], freq="M")
    monthly = monthly.reindex(months.astype(str), fill_value=0).rename_axis("month")
    return detail, monthly.reset_index()


def safe_csv(frame, path):
    def protect(value):
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
        return value
    frame.map(protect).to_csv(path, index=False, encoding="utf-8-sig")


def render(data, out):
    html = (BASE / "dashboard.html").read_text(encoding="utf-8")
    # Only JSON is injected. Never allow a path or author to close a script tag.
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    (out / "index.html").write_text(html.replace("/*DATA*/", payload), encoding="utf-8")


def build(repo, ref, name, out):
    tip, total, history, changes = collect(repo, ref)
    detail, monthly = summarize(history, changes)
    out.mkdir(exist_ok=True, parents=True)
    with sqlite3.connect(out / "git_history.db") as db:
        for table, frame in [("commits", detail), ("changes", changes), ("monthly", monthly)]:
            frame.to_sql(table, db, index=False, if_exists="replace")
        db.execute("CREATE UNIQUE INDEX commit_id ON commits(sha)")
        db.execute("CREATE INDEX change_id ON changes(sha)")
    db.close()
    safe_csv(monthly, out / "monthly.csv")
    safe_csv(detail.drop(columns="epoch"), out / "commits.csv")
    indexes = dict(zip(detail.sha, range(len(detail))))
    render(dict(name=name, ref=ref, tip=tip, total=total,
                months=monthly.month.tolist(),
                commits=detail[["date", "author", "added", "removed", "sha"]].values.tolist(),
                files=[[indexes[s], p] for s, p in zip(changes.sha, changes.path)]), out)
    print(f"{name} @ {tip[:12]} | {len(detail)}/{total} commits | {len(changes)} changes")
    print((out / "index.html").resolve())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="分析本地 Git 仓库并生成离线网页")
    cli.add_argument("repo", type=Path, help="完整 Git 仓库路径")
    cli.add_argument("--ref", default="HEAD", help="分支、标签或提交号")
    cli.add_argument("--name", help="网页显示名称")
    cli.add_argument("--out", type=Path, default=Path("output"))
    args = cli.parse_args()
    try:
        build(args.repo, args.ref, args.name or args.repo.resolve().name.removesuffix(".git"), args.out)
    except subprocess.CalledProcessError as exc:
        cli.error(exc.stderr.decode("utf-8", "replace").strip())
    except (OSError, subprocess.TimeoutExpired, ValueError, sqlite3.Error) as exc:
        cli.error(str(exc))
