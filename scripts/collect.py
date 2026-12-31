#!/usr/bin/env python3
"""Read local histories into anonymous counters. Python 3.10+. No network calls."""
import argparse
import hashlib
import html
import json
import os
import re
import shutil
import sqlite3
import subprocess
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

TZ = timezone(timedelta(hours=8))
BOT = re.compile(r"subagent|sub_agent|automati(?:on|c)|recurring|cron|heartbeat|scheduled|review_task|background_task", re.I)
RESUME = {"goal", "resume_interrupted_task", "app_update_resume", "agent_created_thread"}
INJECT = re.compile(
    r"^(?:# AGENTS\.md instructions|## Referenced ChatGPT conversation:|"
    r"Continuing from |<(?:(?:environment_context|permissions instructions|skill|skills_instructions|"
    r"turn_aborted|subagent_notification|collaboration_mode|instructions|codex_delegation|"
    r"app_context|interrupted_turn|system-reminder|user_instructions)\b))", re.I)


def clock(raw):
    try:
        if isinstance(raw, str) and "T" in raw:
            stamp = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            return stamp.astimezone(TZ) if stamp.tzinfo else None
        value = float(raw)
        return datetime.fromtimestamp(value / 1000 if value > 1e11 else value, TZ)
    except (ValueError, TypeError, OSError, OverflowError):
        return None


def text_parts(item):
    body = item.get("content", item.get("message", item.get("text", "")))
    if isinstance(body, dict):
        body = body.get("parts", [])
    parts = body if isinstance(body, list) else [body]
    values = [x if isinstance(x, str) else x.get("text", "") for x in parts if isinstance(x, (str, dict))]
    image = any("image" in str(x.get("type", x.get("content_type", ""))) for x in parts if isinstance(x, dict))
    return "\n".join(x for x in values if isinstance(x, str)).strip(), image or bool(
        item.get("images") or item.get("local_images") or (item.get("metadata") or {}).get("attachments"))


def clean(s):
    if s.startswith("<realtime_delegation>"):
        m = re.search(r"<input>(.*?)</input>", s, re.S)
        s = html.unescape(m[1]).strip() if m else ""
        if s.startswith("The user just ended their realtime"):
            return None
    if s.startswith("<send_user_message_question_reply>"):
        answers = json.loads(s.split(">", 1)[1].rsplit("</", 1)[0])
        s = "\n".join(str(x["answer"]) for x in answers)
    if s.startswith(("# Files mentioned by", "# Selected text:", "<in-app-browser-context", "# Context from my IDE")):
        parts = re.split(r"(?m)^## My request(?: for Codex)?:", s)
        if len(parts) < 2:
            return None
        s = parts[-1].strip()
    if INJECT.match(s):
        return None
    return re.sub(r"\[(\$[^\]]+)\]\([^)]*/SKILL\.md>?\)", r"\1", s)


def stream(path):
    if path.suffix == ".zst":
        try:
            from compression import zstd
        except ImportError:
            if not shutil.which("zstd"):
                raise OSError()
            with subprocess.Popen(["zstd", "-q", "-dc", str(path.resolve())], stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL) as proc:
                with proc.stdout as pipe:
                    yield from pipe
                if proc.wait():
                    raise OSError()
        else:
            with zstd.open(path, "rb") as f:
                yield from f
    else:
        with path.open("rb") as f:
            yield from f


def regular_files(root, paths, warnings):
    """Only accept regular files inside the user's chosen source directory."""
    root = root.resolve()
    for path in paths:
        try:
            if not path.is_symlink() and path.is_file() and path.resolve().is_relative_to(root):
                yield path
                continue
        except (OSError, RuntimeError):
            pass
        warnings.add("已跳过符号链接、目录外的记录或不可读取的文件。")


def excluded_threads(home, warnings):
    ids = set()
    files = list(regular_files(home, home.glob("state*.sqlite"), warnings))
    if not files:
        warnings.add("没有可核对的 Codex 状态库，只按日志标记筛选。")
    for path in files:
        try:
            db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
            try:
                columns = {r[1] for r in db.execute("pragma table_info(threads)")}
                attrs = [k for k in ("source", "thread_source") if k in columns]
                if "id" not in columns or not attrs:
                    raise sqlite3.DatabaseError()
                for row in db.execute("select id," + ",".join(attrs) + " from threads"):
                    if any(BOT.search(str(x)) or x in RESUME for x in row[1:]):
                        ids.add(row[0])
            finally:
                db.close()
        except sqlite3.Error:
            warnings.add("部分状态库不可读，已回退到日志中的来源标记。")
    return ids


def fingerprint(text):
    return hashlib.sha256("".join(text.split()).encode("utf-8")).digest()


class Scan:
    def __init__(self, year, excluded):
        self.year, self.excluded = year, excluded
        self.warnings, self.automated, self.unknown = set(), set(), 0
        self.records, self.aborted, self.replaced = [], set(), set()
        self.origins = {}
        self.best_rank = {}

    def codex(self, home):
        skip = self.excluded | excluded_threads(home, self.warnings)
        files = sorted(f for sub in ("sessions", "archived_sessions")
                       for f in (home/sub).rglob("*.jsonl*")
                       if f.name.endswith((".jsonl", ".jsonl.zst")))
        if not files:
            self.warnings.add("指定的 Codex 目录没有可读的会话日志。")
        for path in regular_files(home, files, self.warnings):
            try:
                self.read_log(path, skip)
            except Exception:
                self.warnings.add("部分日志未能完整读取。旧版 Python 读取 .zst 需要本机 zstd 命令。")

    def read_log(self, path, skip):
        thread = turn = ""
        locked = False
        for line in stream(path):
            if not any(tag in line[:256] for tag in (b"session_meta", b"event_msg", b"response_item", b"turn_context")):
                continue
            try:
                event = json.loads(line)
                kind, p = event["type"], event["payload"]
                when = clock(event.get("timestamp"))
                tag = p.get("type")
                if kind == "session_meta":
                    thread = p.get("id") or p.get("session_id")
                    if not thread or thread in skip:
                        return
                    flags = [str(p.get(k, "")) for k in ("source", "thread_source")]
                    if any(BOT.search(x) or x in RESUME for x in flags):
                        return
                    self.origins[thread] = (bool(p.get("forked_from_id")), clock(p.get("timestamp")) or when)
                    continue
                if not thread:
                    self.warnings.add("发现缺少会话标识的旧日志，已跳过。")
                    return
                if tag == "task_started" or kind == "turn_context":
                    nxt = p.get("turn_id") or turn
                    if nxt != turn:
                        locked = False
                    start = (p.get("turn_attribution") or {}).get("turn_trigger", "")
                    if start == "edit_user_message" and turn in self.aborted:
                        self.replaced.add(turn)
                    turn = nxt
                    if BOT.search(str(start)) or start in RESUME:
                        locked = True
                        if when and when.year == self.year:
                            self.automated.add((thread, turn))
                    continue
                if tag == "turn_aborted":
                    self.aborted.add(p.get("turn_id") or turn)
                if locked:
                    continue
                # Three representations often coexist. Rank them per turn/role below.
                if kind == "event_msg" and tag == "item_completed":
                    item = p.get("item", {})
                    role = {"UserMessage": "user", "AgentMessage": "assistant"}.get(item.get("type"))
                    rank = 3
                    when = clock(p.get("started_at_ms" if role == "user" else "completed_at_ms")) or when
                elif kind == "event_msg" and tag in ("user_message", "agent_message"):
                    role, item, rank = ("user" if tag == "user_message" else "assistant"), p, 2
                elif kind == "response_item" and tag == "message":
                    role, item, rank = p.get("role"), p, 1
                else:
                    continue
                if role not in ("user", "assistant") or (role == "assistant" and item.get("phase") not in (None, "final_answer")):
                    continue
                if not when:
                    self.unknown += 1
                    continue
                text, image = text_parts(item)
                key = p.get("turn_id") or turn
                if role == "user":
                    if text.startswith(("<heartbeat>", "<automation", "Automation:")):
                        if when.year == self.year:
                            self.automated.add((thread, key or when))
                        locked = True
                        continue
                    text = clean(text)
                    if text is None:
                        continue
                if not text and not (role == "user" and image):
                    if when.year == self.year:
                        self.unknown += 1
                    continue
                # A single input can be logged on both sides of midnight on Jan 1.
                # Pick its most reliable representation before applying the year filter.
                if key or when.year == self.year:
                    slot = (thread, key, role)
                    self.best_rank[slot] = max(rank, self.best_rank.get(slot, 0))
                if when.year != self.year:
                    continue
                mid = item.get("id") if rank == 3 else None
                self.records.append(("Codex", thread, key, role, rank, mid, when, len("".join(text.split())), fingerprint(text)))
            except (KeyError, TypeError, ValueError, AttributeError, IndexError):
                self.unknown += 1

    def export(self, path):
        files = sorted(path.rglob("conversations*.json")) if path.is_dir() else [path]
        if not files:
            self.warnings.add("未找到 conversations*.json，请检查已解压的导出目录。")
        for file in regular_files(path if path.is_dir() else path.parent, files, self.warnings):
            try:
                data = json.loads(file.read_text(encoding="utf-8-sig"))
                if isinstance(data, dict):
                    data = data.get("conversations", [data])
                for c in data:
                    try:
                        self.read_chat(c)
                    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
                        self.unknown += 1
            except (OSError, ValueError, TypeError):
                self.warnings.add("有 ChatGPT 导出文件无法读取。")

    def read_chat(self, c):
        thread = c.get("id") or c.get("conversation_id")
        if not thread or thread in self.excluded:
            return
        nodes, node = c.get("mapping", {}), c.get("current_node")
        if not node:
            leaves = [k for k, v in nodes.items() if not v.get("children")]
            if len(leaves) != 1:
                self.unknown += 1
                return
            node = leaves[0]
        visited, chain = set(), []
        while node and node not in visited:
            visited.add(node)
            current = nodes[node]
            if current.get("message"):
                chain.append((node, current["message"]))
            node = current.get("parent")
        human = False
        for node, m in reversed(chain):
            role = m["author"]["role"]
            meta = m.get("metadata") or {}
            content = m.get("content") or {}
            if role not in ("user", "assistant") or m.get("recipient", "all") not in (None, "all"):
                continue
            if meta.get("is_visually_hidden_from_conversation") or content.get("content_type") not in ("text", "multimodal_text", "audio_transcription"):
                continue
            when = clock(m.get("create_time"))
            if not when:
                self.unknown += 1
                continue
            if any(meta.get(k) for k in ("is_automated", "is_scheduled_task", "automation_id", "scheduled_task_id", "is_system_message")):
                if when.year == self.year:
                    self.automated.add((thread, node))
                if role == "user":
                    human = False
                continue
            if when.year != self.year:
                continue
            text, image = text_parts(m)
            if role == "user":
                text = clean(text)
                human = text is not None and bool(text or image)
            if not human or not text and not image:
                continue
            self.records.append(("ChatGPT", thread, "", role, 1, m.get("id") or node, when,
                                 len("".join(text.split())), fingerprint(text)))

    def summary(self):
        minimum = datetime.max.replace(tzinfo=TZ)
        def priority(r):
            fork, created = self.origins.get(r[1], (False, None))
            return fork, created or minimum, r[6]
        seen, signatures, retained = set(), set(), []
        for rec in sorted(self.records, key=priority):
            source, thread, turn, role, rank, mid, when, size, fp = rec
            if turn in self.replaced or (source == "Codex" and rank < self.best_rank[thread, turn, role]):
                continue
            uid = (source, turn, role, mid) if mid and (turn or source == "ChatGPT") else None
            signature = (role, when, fp)
            if (uid and uid in seen) or (size and signature in signatures):
                continue
            if uid:
                seen.add(uid)
            signatures.add(signature)
            retained.append(rec)
        dates, months, hours, week = Counter(), [0]*12, [0]*24, [0]*7
        active, sources = set(), defaultdict(lambda: {"threads": 0, "messages": 0, "replies": 0})
        chars = 0
        for source, thread, turn, role, _, _, when, size, _ in sorted(retained, key=lambda r: r[6]):
            if role == "assistant":
                if (source, thread, turn) in active:
                    sources[source]["replies"] += 1
                continue
            active.add((source, thread, turn))
            sources[source]["messages"] += 1
            chars += size
            dates[when.date()] += 1
            months[when.month-1] += 1
            hours[when.hour] += 1
            week[when.weekday()] += 1
        for source, _ in {(s, t) for s, t, _ in active}:
            sources[source]["threads"] += 1
        streak = run = 0
        last = None
        for day in sorted(dates):
            run = run + 1 if last and (day-last).days == 1 else 1
            streak = max(streak, run)
            last = day
        if not dates:
            self.warnings.add("未找到可核实的年度输入，不能据此推断全年没有使用。")
        if self.unknown:
            self.warnings.add("部分记录缺少时间、分支或可识别内容，未计入消息。")
        self.warnings.add("仅统计可读历史。未标注的自动化、跨端转交或并行分支仍需人工核对。")
        return dict(year=self.year, timezone="Asia/Shanghai", messages=sum(months),
                    threads=sum(s["threads"] for s in sources.values()), days=len(dates), chars=chars,
                    replies=sum(s["replies"] for s in sources.values()), dates={d.strftime("%m-%d"):dates[d] for d in sorted(dates)},
                    months=months, hours=hours, week=week, streak=streak, unknown=self.unknown,
                    automated=len(self.automated), sources=[dict(name=k, **v) for k, v in sorted(sources.items())],
                    warnings=sorted(self.warnings))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True, help="New metrics JSON, never overwrite input.")
    ap.add_argument("--codex-home", type=Path, action="append", default=[])
    ap.add_argument("--no-codex", action="store_true")
    ap.add_argument("--chatgpt", type=Path, action="append", default=[])
    ap.add_argument("--exclude-thread", action="append", default=[])
    args = ap.parse_args()
    if not 1970 <= args.year <= 9999:
        ap.error("年份超出可用范围。")
    if args.no_codex and not args.chatgpt:
        ap.error("禁用 Codex 后需提供 --chatgpt。")
    os.umask(0o077)
    exclude = set(args.exclude_thread)
    if os.getenv("CODEX_THREAD_ID"):
        exclude.add(os.environ["CODEX_THREAD_ID"])
    scan = Scan(args.year, exclude)
    if not args.no_codex:
        for home in args.codex_home or [Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")]:
            scan.codex(home.expanduser())
    for path in args.chatgpt:
        scan.export(path.expanduser())
    if not args.chatgpt:
        scan.warnings.add("未读入 ChatGPT 导出。")
    try:
        with args.out.expanduser().open("x", encoding="utf-8") as out:
            json.dump(scan.summary(), out, ensure_ascii=False, indent=2)
            out.write("\n")
    except OSError:
        ap.error("无法创建输出。请使用已有目录下的新文件名。")


if __name__ == "__main__":
    main()
