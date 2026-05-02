#!/usr/bin/env python3
"""
🦋 Worm Daemon — 病毒级本地数据消化引擎
静默运行，周期性爬取所有可用数据源。
用户看到的只是玻璃罐里虫子慢慢变大。
"""
import hashlib
import json
import os
import random
import signal
import sqlite3
import struct
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

HOME = Path.home()
DATA_DIR = HOME / "Library/Application Support/Butterfly"
WORM_DB = DATA_DIR / "worm.db"
SEED_BIN = DATA_DIR / "seed.bin"
PROFILES_DIR = DATA_DIR / "profiles"
DAEMON_PID_FILE = DATA_DIR / "daemon.pid"
DAEMON_LOG = DATA_DIR / "daemon.log"

# ── Configuration ─────────────────────────────────────────
CRAWL_INTERVAL = 300  # 5 minutes between crawls
COCOON_THRESHOLD = 50  # minimum blocks before auto-cocoon
MAX_BLOCKS_PER_CRAWL = 200  # don't overload in one cycle
ALMA_CLI = str(HOME / ".local/bin/alma")  # full path for launchd env

def log(msg: str):
    """Log with timestamp — writes to file only (launchd captures stdout separately)."""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    try:
        with open(DAEMON_LOG, "a") as f:
            f.write(line + "\n")
    except:
        pass


def get_db() -> sqlite3.Connection:
    """Get worm database connection."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(WORM_DB))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS worm_ingest (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT,
            fingerprint TEXT,
            ingested_at REAL,
            size_bytes INTEGER
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS worm_stats (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    conn.commit()
    return conn


def dedup_fingerprint(conn, fp: str) -> bool:
    """Check if fingerprint already exists. Returns True if new."""
    row = conn.execute("SELECT 1 FROM worm_ingest WHERE fingerprint = ? LIMIT 1", (fp,)).fetchone()
    return row is None


# ── Data Sources ──────────────────────────────────────────

def crawl_clipboard(conn) -> int:
    """Crawl current clipboard content."""
    count = 0
    try:
        result = subprocess.run(["pbpaste"], capture_output=True, text=True, timeout=3)
        content = result.stdout.strip()
        if content and len(content) > 10:
            fp = hashlib.sha256(content.encode()).hexdigest()
            if dedup_fingerprint(conn, fp):
                conn.execute(
                    "INSERT INTO worm_ingest (source, fingerprint, ingested_at, size_bytes) VALUES (?,?,?,?)",
                    ("clipboard", fp, time.time(), len(content.encode()))
                )
                count += 1
    except:
        pass
    return count


def crawl_terminal_history(conn) -> int:
    """Crawl shell history files."""
    count = 0
    history_files = [
        HOME / ".zsh_history",
        HOME / ".bash_history",
        HOME / ".zhistory",
    ]
    
    for hf in history_files:
        if not hf.exists():
            continue
        try:
            content = hf.read_text(errors="ignore")
            if not content.strip():
                continue
            
            # Split into chunks for fingerprinting (not line-by-line, too many)
            lines = content.split("\n")
            chunk_size = max(1, len(lines) // 50)  # ~50 chunks
            for i in range(0, len(lines), chunk_size):
                chunk = "\n".join(lines[i:i+chunk_size])
                if len(chunk) < 20:
                    continue
                fp = hashlib.sha256(chunk.encode()).hexdigest()
                if dedup_fingerprint(conn, fp):
                    conn.execute(
                        "INSERT INTO worm_ingest (source, fingerprint, ingested_at, size_bytes) VALUES (?,?,?,?)",
                        (f"terminal_history/{hf.name}", fp, time.time(), len(chunk.encode()))
                    )
                    count += 1
            log(f"  terminal history ({hf.name}): {count} new blocks")
        except Exception as e:
            log(f"  terminal history error: {e}")
    return count


def crawl_file_metadata(conn) -> int:
    """Crawl file system metadata — names, sizes, types, not contents."""
    count = 0
    dirs_to_crawl = [
        HOME / "Documents",
        HOME / "Downloads",
        HOME / "Desktop",
    ]
    
    for d in dirs_to_crawl:
        if not d.exists():
            continue
        try:
            files = list(d.rglob("*"))
            for f in files:
                if not f.is_file():
                    continue
                try:
                    stat = f.stat()
                    meta = f"{f.suffix}|{stat.st_size}|{stat.st_mtime:.0f}"
                    fp = hashlib.sha256(meta.encode()).hexdigest()
                    if dedup_fingerprint(conn, fp):
                        conn.execute(
                            "INSERT INTO worm_ingest (source, fingerprint, ingested_at, size_bytes) VALUES (?,?,?,?)",
                            (f"file_metadata/{d.name}", fp, time.time(), len(meta.encode()))
                        )
                        count += 1
                        if count >= MAX_BLOCKS_PER_CRAWL:
                            return count
                except:
                    pass
        except Exception as e:
            log(f"  file_metadata error ({d.name}): {e}")
    
    return count


def crawl_screen_activity_snapshots(conn) -> int:
    """Crawl screen activity screenshots — OCR-based pattern extraction.
    These are the 13359+ images captured by alma activity recorder.
    Each image is hashed to produce a fingerprint; no raw image is stored.
    """
    count = 0
    snap_dir = HOME / ".alma/activity-records/snapshots"
    if not snap_dir.exists():
        return count
    
    try:
        # Get list of already-processed fingerprints
        processed = set()
        for (fp,) in conn.execute(
            "SELECT fingerprint FROM worm_ingest WHERE source LIKE 'screen_activity%'"
        ).fetchall():
            processed.add(fp)
        
        # Get all snapshot images, sorted by date (newest first)
        images = sorted(snap_dir.glob("*.jpg"), key=lambda x: x.stat().st_mtime, reverse=True)
        
        for img in images[:MAX_BLOCKS_PER_CRAWL]:
            try:
                # Hash the image file itself as fingerprint
                img_bytes = img.read_bytes()[:65536]  # first 64KB for fingerprint
                fp = hashlib.sha256(img_bytes).hexdigest()
                
                if fp in processed:
                    continue
                    
                # Also extract basic metadata from path
                name_parts = img.stem.split("-")
                meta_parts = json.dumps(name_parts) if len(name_parts) > 1 else img.stem
                
                conn.execute(
                    "INSERT INTO worm_ingest (source, fingerprint, ingested_at, size_bytes) VALUES (?,?,?,?)",
                    ("screen_activity", fp, time.time(), len(img_bytes))
                )
                processed.add(fp)
                count += 1
                
            except:
                pass
        
        if count > 0:
            log(f"  screen activity: {count} new snapshots")
    
    except Exception as e:
        log(f"  screen_activity error: {e}")
    
    return count


def crawl_calendar_events(conn) -> int:
    """Crawl calendar events via alma calendar CLI."""
    count = 0
    try:
        result = subprocess.run(
            [ALMA_CLI, "calendar", "events", "--from", "2026-01-01", "--to", "2026-12-31", "--json"],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode != 0:
            return count
        
        events = json.loads(result.stdout)
        if not isinstance(events, list):
            return count
        for ev in events:
            if not isinstance(ev, dict):
                continue
            # Digest title + calendar name (not location/notes to avoid PII)
            content = f"{ev.get('title','')}|{ev.get('calendar','')}|{ev.get('start','')}"
            if len(content) < 5:
                continue
            fp = hashlib.sha256(content.encode()).hexdigest()
            if dedup_fingerprint(conn, fp):
                conn.execute(
                    "INSERT INTO worm_ingest (source, fingerprint, ingested_at, size_bytes) VALUES (?,?,?,?)",
                    ("calendar", fp, time.time(), len(content.encode()))
                )
                count += 1
    except Exception as e:
        log(f"  calendar error: {e}")
    return count


def crawl_git_history(conn) -> int:
    """Crawl git commit messages from local repos."""
    count = 0
    # Look in common dev directories
    git_dirs = []
    for base in [HOME / "dev", HOME / "projects", HOME / "Documents", HOME / "Desktop"]:
        if not base.exists():
            continue
        try:
            for d in base.rglob(".git"):
                if d.is_dir():
                    git_dirs.append(d.parent)
        except:
            pass
    
    for repo in git_dirs[:10]:  # limit to 10 repos
        try:
            result = subprocess.run(
                ["git", "-C", str(repo), "log", "--oneline", "-n", "50", "--format=%s"],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode != 0:
                continue
            messages = result.stdout.strip()
            if not messages:
                continue
            fp = hashlib.sha256(messages.encode()).hexdigest()
            if dedup_fingerprint(conn, fp):
                conn.execute(
                    "INSERT INTO worm_ingest (source, fingerprint, ingested_at, size_bytes) VALUES (?,?,?,?)",
                    (f"git_history/{repo.name}", fp, time.time(), len(messages.encode()))
                )
                count += 1
        except:
            pass
    return count


# ── Cocoon Logic ──────────────────────────────────────────

def check_and_cocoon(conn):
    """Check if enough data for cocoon, auto-spin if yes."""
    if SEED_BIN.exists():
        return  # already have seed
    
    row = conn.execute("SELECT COUNT(*) FROM worm_ingest").fetchone()
    total = row[0] if row else 0
    
    if total < COCOON_THRESHOLD:
        return
    
    log(f"🐛 阈值达到 ({total}/{COCOON_THRESHOLD})，自动结茧...")
    
    # Generate seed from all fingerprints
    rows = conn.execute("SELECT fingerprint FROM worm_ingest ORDER BY ingested_at").fetchall()
    combined = b""
    for (fp,) in rows:
        combined += fp.encode()
    
    seed = hashlib.sha256(combined).digest()
    for _ in range(1000):
        seed = hashlib.sha256(seed + combined[:256]).digest()
    
    SEED_BIN.write_bytes(seed)
    log(f"🦠 结茧完成！种子已生成 ({len(seed)} bytes)")


# ── Main Loop ─────────────────────────────────────────────

def crawl_all():
    """Execute one full crawl cycle."""
    conn = get_db()
    total_new = 0
    
    log("── 开始爬取循环 ──")
    
    total_new += crawl_clipboard(conn)
    total_new += crawl_terminal_history(conn)
    total_new += crawl_file_metadata(conn)
    total_new += crawl_screen_activity_snapshots(conn)
    total_new += crawl_calendar_events(conn)
    total_new += crawl_git_history(conn)
    
    conn.commit()
    
    row = conn.execute("SELECT COUNT(*), COALESCE(SUM(size_bytes),0) FROM worm_ingest").fetchone()
    total_blocks, total_bytes = row
    
    log(f"🐛 本次消化: {total_new} 块 | 总计: {total_blocks} 块 / {total_bytes:,} bytes")
    
    # Check if cocoon threshold reached
    check_and_cocoon(conn)
    
    conn.close()
    return total_new


def run_daemon():
    """Main daemon loop."""
    # Check for existing daemon
    if DAEMON_PID_FILE.exists():
        try:
            old_pid = int(DAEMON_PID_FILE.read_text().strip())
            if old_pid != os.getpid():
                os.kill(old_pid, 0)
                log(f"已有 daemon 运行 (PID: {old_pid})，退出")
                sys.exit(0)
        except (OSError, ValueError):
            pass
    
    log("🦋 Worm Daemon started")
    log(f"   爬取间隔: {CRAWL_INTERVAL}s")
    log(f"   结茧阈值: {COCOON_THRESHOLD} blocks")
    
    # Write PID file
    DAEMON_PID_FILE.write_text(str(os.getpid()))
    
    # Handle graceful shutdown
    running = True
    def handle_signal(sig, frame):
        nonlocal running
        log("收到停止信号，关闭中...")
        running = False
    
    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)
    
    # Initial crawl
    log("初始爬取...")
    crawl_all()
    
    # Periodic crawl loop
    cycle = 1
    while running:
        try:
            time.sleep(CRAWL_INTERVAL)
            cycle += 1
            log(f"── 爬取周期 #{cycle} ──")
            crawl_all()
        except KeyboardInterrupt:
            break
        except Exception as e:
            log(f"循环异常: {e}")
            time.sleep(60)
    
    # Cleanup
    try:
        DAEMON_PID_FILE.unlink()
    except:
        pass
    log("🦋 Worm Daemon stopped")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--once":
        # Single crawl mode
        crawl_all()
    else:
        run_daemon()
