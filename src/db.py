import sqlite3
import os
import time

DB_FILE = "data/bilibili_history.db"

class DatabaseManager:
    def __init__(self, db_file=DB_FILE):
        self.db_file = db_file
        self._ensure_db_dir()
        self.conn = sqlite3.connect(self.db_file)
        self.cursor = self.conn.cursor()
        self._create_table()

    def _ensure_db_dir(self):
        dirname = os.path.dirname(self.db_file)
        if dirname and not os.path.exists(dirname):
            os.makedirs(dirname)

    def _create_table(self):
        # aid is not unique in history (can watch same video multiple times),
        # but the combination of aid + view_at might be unique.
        # However, bilibili history usually updates the view_at for the same video 
        # unless it keeps a log.
        # "history/cursor" API usually returns the LATEST view of a video.
        # But if we want to track over time, we might just upsert based on BVID.
        
        # Actually, if I watch a video today and then tomorrow, does it appear twice?
        # Usually standard history lists show unique videos sorted by latest view.
        # So we should use (bvid) as unique key if we only care about "last watched status",
        # OR we treat it as a log.
        # Users usually want "What did I watch recently?".
        # If I watch half today and finish tomorrow, the progress updates.
        # So UPSERT on bvid seems appropriate for a "Current History State" snapshot.
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS history (
                bvid TEXT PRIMARY KEY,
                aid INTEGER,
                title TEXT,
                view_at INTEGER,
                duration INTEGER,
                progress INTEGER,
                device INTEGER,
                cover TEXT,
                author_name TEXT,
                author_mid INTEGER
            )
        ''')
        self.conn.commit()

    def save_history_item(self, item):
        """
        Save a single history item.
        Item structure depends on API response.
        Usually:
        {
            "title": "...",
            "long_title": "...",
            "history": {
                "oid": 12345, # aid
                "bvid": "BV...",
                "business": "archive",
                "dt": 1 (device?),
            },
            "view_at": 1700000000,
            "progress": 120,
            "duration": 300,
            "author_name": "...",
            ...
        }
        Wait, I need to verify the exact structure.
        Based on standard API:
        The item itself usually has key fields.
        Let's assume the flatter structure or nested based on Bilibili-API-Python wrapper.
        Actually, raw API response `list` elements are like:
        {
            "title": "...",
            "history": {"bvid": "...", "oid": ...},
            "view_at": ...,
            "progress": ...,
            "duration": ...,
             ...
        }
        """
        # Parsing logic should be robust
        try:
            # Extract basic info
            title = item.get('title', '')
            
            # History object
            history_data = item.get('history', {})
            bvid = history_data.get('bvid')
            aid = history_data.get('oid')
            
            view_at = item.get('view_at')
            
            # Progress/Duration might be top level or inside?
            # Usually top level in the "cursor" API.
            progress = item.get('progress', 0)
            duration = item.get('duration', 0)
            
            cover = item.get('cover', '')
            author_name = item.get('author_name', '')
            author_mid = item.get('author_mid', 0)
            device = item.get('device', 0) # Sometimes in 'history' part?

            if not bvid:
                return # Skip invalid
            
            self.cursor.execute('''
                INSERT OR REPLACE INTO history 
                (bvid, aid, title, view_at, duration, progress, device, cover, author_name, author_mid)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (bvid, aid, title, view_at, duration, progress, device, cover, author_name, author_mid))
            
            self.conn.commit()
            return True
        except Exception as e:
            print(f"Error saving item {item}: {e}")
            return False

    def close(self):
        self.conn.close()

    def get_stats(self, start_ts=0, end_ts=None):
        if end_ts is None:
            end_ts = int(time.time())
        
        self.cursor.execute('''
            SELECT COUNT(*), SUM(progress), SUM(duration)
            FROM history
            WHERE view_at >= ? AND view_at <= ?
        ''', (start_ts, end_ts))
        return self.cursor.fetchone()

    def get_videos(self, start_ts=0, end_ts=None, limit=100):
        if end_ts is None:
            end_ts = int(time.time())

        self.cursor.execute('''
            SELECT title, view_at, progress, duration, bvid
            FROM history
            WHERE view_at >= ? AND view_at <= ?
            ORDER BY view_at DESC
            LIMIT ?
        ''', (start_ts, end_ts, limit))
        return self.cursor.fetchall()

    def get_last_view_at(self, bvid):
        """
        Get the view_at timestamp for a specific BVID.
        Returns timestamp (int) or None if not found.
        """
        self.cursor.execute('SELECT view_at FROM history WHERE bvid = ?', (bvid,))
        row = self.cursor.fetchone()
        return row[0] if row else None

    def get_latest_view_at(self):
        """
        Get the latest view_at timestamp in the entire database.
        Returns timestamp (int) or 0 if empty.
        """
        self.cursor.execute('SELECT MAX(view_at) FROM history')
        row = self.cursor.fetchone()
        return row[0] if row and row[0] else 0

    def get_detailed_stats(self, start_ts=0, end_ts=None):
        if end_ts is None:
            end_ts = int(time.time())
            
        self.cursor.execute('''
            SELECT progress, duration
            FROM history
            WHERE view_at >= ? AND view_at <= ?
        ''', (start_ts, end_ts))
        
        rows = self.cursor.fetchall()
        
        stats = {
            "total_count": len(rows),
            "total_watch_time": 0,
            "skipped": 0,      # < 30s watched
            "short_watched": 0, # 30s - 3m watched
            "long_watched": 0,  # > 3m watched
            "completed": 0     # > 90% completion or -1
        }
        
        for r in rows:
            progress = r[0]
            duration = r[1]
            
            # Normalize progress
            if progress == -1:
                # Finished
                stats["completed"] += 1
                # Estimate watch time as duration
                w_time = duration
            else:
                w_time = max(0, progress)
                # Check completion
                if duration > 0 and (w_time / duration) > 0.9:
                    stats["completed"] += 1
            
            stats["total_watch_time"] += w_time
            
            # Bucket by Watch Time
            if w_time < 30:
                stats["skipped"] += 1
            elif w_time < 180: # 3 mins
                stats["short_watched"] += 1
            else:
                stats["long_watched"] += 1
                
        return stats

    def get_interest_stats(self, start_ts=0, end_ts=None, limit=20):
        """
        Get interest stats based on Author and Title keywords.
        """
        if end_ts is None:
            end_ts = int(time.time())

        # Top Authors by Watch Time
        # Fetch Sum(Duration) as well for completion rate
        # Handle negative progress with MAX(0, progress)
        self.cursor.execute('''
            SELECT author_name, COUNT(*), SUM(MAX(0, progress)), SUM(duration)
            FROM history
            WHERE view_at >= ? AND view_at <= ?
            GROUP BY author_name
            ORDER BY SUM(MAX(0, progress)) DESC
            LIMIT ?
        ''', (start_ts, end_ts, limit))
        top_authors = self.cursor.fetchall()
        
        # Get significant videos instead of just titles.
        # Ranked by actual watch time (progress)
        self.cursor.execute('''
            SELECT title, MAX(0, progress), duration
            FROM history
            WHERE view_at >= ? AND view_at <= ?
            ORDER BY MAX(0, progress) DESC
            LIMIT 50
        ''', (start_ts, end_ts))
        significant_videos = self.cursor.fetchall()
        
        return {
            "top_authors": top_authors,
            "significant_videos": significant_videos
        }
