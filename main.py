import argparse
import asyncio
import sys
import time
from datetime import datetime

from src.api import BilibiliClient
from src.db import DatabaseManager

def parse_timestamp_arg(date_str, end_of_day=False):
    """Parse YYYY-MM-DD [HH:MM] or return timestamp."""
    try:
        if len(date_str) > 10:
            # YYYY-MM-DD HH:MM
            dt = datetime.strptime(date_str, "%Y-%m-%d %H:%M")
        else:
            # YYYY-MM-DD
            dt = datetime.strptime(date_str, "%Y-%m-%d")
            if end_of_day:
                dt = dt.replace(hour=23, minute=59, second=59)
        return int(dt.timestamp())
    except ValueError:
        print(f"无效的日期格式: '{date_str}'. 请使用 'YYYY-MM-DD' 或 'YYYY-MM-DD HH:MM'")
        sys.exit(1)

def format_duration(seconds):
    """Format seconds -> HH:MM:SS"""
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    return f"{h}h {m}m {s}s"

async def cmd_login(args):
    """Handle Login Command"""
    client = BilibiliClient()
    if client.load_credential():
        print("已登录。")
        # Optional: Ask to re-login?
        return
    
    await client.login_qrcode()

async def cmd_sync(args):
    """Handle Sync Command"""
    client = BilibiliClient()
    if not client.load_credential():
        print("未登录。正在启动登录...")
        if not await client.login_qrcode():
            print("登录失败。无法同步内容。")
            return

    db = DatabaseManager()
    count = 0
    print("开始同步...")
    
    # Optional: Arg for limit
    limit = None # Sync all available or until end?
                 # Usually we stop when we hit a known record if we want incremental update.
                 # But for now, let's sync up to a reasonable limit or let it run.
                 # Bilibili history is finite (usually last 1000 items or few months).
    
    try:
        async for item in client.fetch_history(limit=limit):
            # Check for incremental sync
            # Structure of item depends on API, but we extract bvid/view_at inside db.save,
            # we should parse it here or let DB handle check.
            # To avoid parsing logic duplication, we can check AFTER database helper extracts it?
            # Or manually extract here.
            history = item.get('history', {})
            bvid = history.get('bvid')
            view_at = item.get('view_at')
            
            if bvid and view_at:
                local_view_at = db.get_last_view_at(bvid)
                if local_view_at == view_at:
                    print(f"\n[增量同步] 发现已存在记录 (BVID: {bvid}, Time: {view_at})，停止后续同步。")
                    break
            
            saved = db.save_history_item(item)
            if saved:
                count += 1
                print(f"\r已同步 {count} 条项目...", end="")
        print(f"\n同步完成。本次新增/更新 {count} 条项目。")
    except KeyboardInterrupt:
        print("\n用户停止同步。")
    except Exception as e:
        print(f"\n同步期间发生错误: {e}")
    finally:
        db.close()

def cmd_report(args):
    """Handle Report Command"""
    db = DatabaseManager()
    
    start_ts = 0
    end_ts = int(time.time())
    
    if args.start:
        start_ts = parse_timestamp_arg(args.start, end_of_day=False)
    if args.end:
        end_ts = parse_timestamp_arg(args.end, end_of_day=True)
        
    # Auto-sync check
    curr_latest = db.get_latest_view_at()
    if end_ts > curr_latest:
        print(f"注意: 请求范围结束时间 ({datetime.fromtimestamp(end_ts).strftime('%Y-%m-%d %H:%M')}) 晚于本地最新记录 ({datetime.fromtimestamp(curr_latest).strftime('%Y-%m-%d %H:%M') if curr_latest else '无记录'})")
        if args.auto_sync:
            print("触发自动同步...")
            asyncio.run(cmd_sync(args))
            print("同步完成，继续生成报告...")
            # Re-open DB as sync might have closed/modified it (though DatabaseManager handles its own connection)
            # Actually cmd_sync creates its own DatabaseManager.
            # We are in the same process, so SQLite allows concurrent reads/writes usually, but safer to rely on new data.
        else:
            print("提示: 您可以使用 --auto-sync 参数自动同步最新数据。")
            if input("是否立即同步? (y/N): ").lower().strip() == 'y':
                asyncio.run(cmd_sync(args))
                print("同步完成。")

    stats = db.get_stats(start_ts, end_ts)
    videos = db.get_videos(start_ts, end_ts, limit=50) # Top 50 recent
    
    total_count = stats[0]
    total_progress = stats[1] or 0
    total_duration = stats[2] or 0
    
    print(f"\n=== Bilibili 历史报告 ===")
    if args.start:
        print(f"起始: {args.start}")
    if args.end:
        print(f"结束:   {args.end}")
        
    print(f"\n观看视频总数: {total_count}")
    print(f"总观看时长:     {format_duration(total_progress)}")
    print(f"视频总长度:   {format_duration(total_duration)}")
    
    if total_duration > 0:
        completion_rate = (total_progress / total_duration) * 100
        print(f"平均完播率:  {completion_rate:.1f}%")
        
    print(f"\n--- 最近观看 ---")
    print(f"{'日期':<20} | {'已看':<10} | {'标题'}")
    print("-" * 60)
    for v in videos:
        # title, view_at, progress, duration, bvid
        title = v[0]
        view_dt = datetime.fromtimestamp(v[1]).strftime("%Y-%m-%d %H:%M")
        watched = format_duration(v[2])
        # Truncate title
        if len(title) > 30:
            title = title[:27] + "..."
            
        print(f"{view_dt:<20} | {watched:<10} | {title}")

    db.close()

def cmd_analyze(args):
    """Handle Analyze Command"""
    db = DatabaseManager()
    
    start_ts = 0
    end_ts = int(time.time())
    
    if args.start:
        start_ts = parse_timestamp_arg(args.start, end_of_day=False)
    if args.end:
        end_ts = parse_timestamp_arg(args.end, end_of_day=True)

    # Auto-sync check
    curr_latest = db.get_latest_view_at()
    if end_ts > curr_latest:
        print(f"注意: 请求范围结束时间 ({datetime.fromtimestamp(end_ts).strftime('%Y-%m-%d %H:%M')}) 晚于本地最新记录 ({datetime.fromtimestamp(curr_latest).strftime('%Y-%m-%d %H:%M') if curr_latest else '无记录'})")
        if args.auto_sync:
            print("触发自动同步...")
            asyncio.run(cmd_sync(args))
             # Re-open DB connection not needed as we query again below
        else:
             print("提示: 您可以使用 --auto-sync 参数自动同步最新数据。")
             if input("是否立即同步? (y/N): ").lower().strip() == 'y':
                asyncio.run(cmd_sync(args))

    print(f"\n=== 兴趣分析报告 ===")
    if args.start:
        print(f"起始: {args.start}")
    if args.end:
        print(f"结束:   {args.end}")

    # Add Basic Stats
    stats = db.get_detailed_stats(start_ts, end_ts)
    print(f"\n--- 基础统计 ---")
    print(f"总观看数:   {stats['total_count']}")
    print(f"总时长:     {format_duration(stats['total_watch_time'])}")
    print(f"跳过 (<30s): {stats['skipped']}")
    print(f"短看 (30s-3m): {stats['short_watched']}")
    print(f"长看 (>3m):    {stats['long_watched']}")
    print(f"已完成:     {stats['completed']}")
    
    data = db.get_interest_stats(start_ts, end_ts, limit=50) # Get more candidates for filtering
    top_authors = data['top_authors']
    sig_videos = data['significant_videos']
    
    # Author Stats
    print(f"\n--- 热门 UP 主 (观看 > 1) ---")
    print(f"{'UP 主':<20} | {'视频数':<6} | {'时长':<10} | {'完播率'}")
    print("-" * 60)
    
    shown_authors = 0
    for author in top_authors:
        name = author[0] or "未知"
        count = author[1]
        w_time = author[2] or 0
        total_dur = author[3] or 0
        
        # Filter: Only authors with > 1 video
        if count <= 1:
            continue
            
        # Completion Rate
        avg_comp = 0
        if total_dur > 0:
            avg_comp = (w_time / total_dur) * 100
        
        if len(name) > 18:
            name = name[:15] + "..."
            
        print(f"{name:<20} | {count:<6} | {format_duration(w_time):<10} | {avg_comp:.1f}%")
        shown_authors += 1
        if shown_authors >= 20:
            break

    if shown_authors == 0:
        print("(在此期间未发现观看 > 1 的 UP 主)")

    # Significant Videos (For Agent Analysis)
    print(f"\n--- 重点观看视频 (用于分析) ---")
    print(f"{'时长':<10} | {'标题'}")
    print("-" * 60)
    
    for v in sig_videos:
        title = v[0]
        progress = v[1]
        
        # Filter: Ignore very short views (< 30s) unless it's the whole video?
        # Actually the 'Agent' needs to see everything significant.
        # Let's just print top 30.
        
        if len(title) > 50:
            title = title[:47] + "..."
            
        print(f"{format_duration(progress):<10} | {title}")

    db.close()

def main():
    parser = argparse.ArgumentParser(description="Bilibili History Analysis Tool")
    subparsers = parser.add_subparsers(dest="command", help="Commands")
    
    # Login
    subparsers.add_parser("login", help="Login via QR Code")
    
    # Sync
    subparsers.add_parser("sync", help="Sync history from Bilibili")
    
    # Report
    opt_parser = subparsers.add_parser("report", help="Generate analysis report")
    opt_parser.add_argument("--start", help="Start date YYYY-MM-DD")
    opt_parser.add_argument("--end", help="End date YYYY-MM-DD")
    opt_parser.add_argument("--auto-sync", action="store_true", help="Auto sync if data is outdated")

    # Analyze
    anl_parser = subparsers.add_parser("analyze", help="Analyze interests (Authors, Keywords)")
    anl_parser.add_argument("--start", help="Start date YYYY-MM-DD")
    anl_parser.add_argument("--end", help="End date YYYY-MM-DD")
    anl_parser.add_argument("--auto-sync", action="store_true", help="Auto sync if data is outdated")
    
    args = parser.parse_args()
    
    if args.command == "login":
        asyncio.run(cmd_login(args))
    elif args.command == "sync":
        asyncio.run(cmd_sync(args))
    elif args.command == "report":
        cmd_report(args)
    elif args.command == "analyze":
        cmd_analyze(args)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
