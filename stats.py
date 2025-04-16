import threading
import time
from typing import Dict

class StatsCollector:
    def __init__(self):
        self.lock = threading.Lock()
        self.reset_counts()
        
    def reset_counts(self):
        with self.lock:
            self.total_topics = 0
            self.new_topics = 0
            self.total_replies = 0 
            self.new_replies = 0
            self.total_users = 0
            self.new_users = 0
            
    def increment_topics(self, is_new=True):
        with self.lock:
            self.total_topics += 1
            if is_new:
                self.new_topics += 1
                
    def increment_replies(self, is_new=True):
        with self.lock:
            self.total_replies += 1
            if is_new:
                self.new_replies += 1
                
    def increment_users(self, is_new=True):
        with self.lock:
            self.total_users += 1
            if is_new:
                self.new_users += 1
                
    def get_stats(self) -> Dict[str, int]:
        with self.lock:
            return {
                'total_topics': self.total_topics,
                'new_topics': self.new_topics,
                'total_replies': self.total_replies,
                'new_replies': self.new_replies,
                'total_users': self.total_users,
                'new_users': self.new_users
            }

class StatsDisplayThread(threading.Thread):
    def __init__(self, stats_collector: StatsCollector, interval=5):
        super().__init__()
        self.stats = stats_collector
        self.interval = interval
        self.running = True
        self.daemon = True
        
    def run(self):
        while self.running:
            stats = self.stats.get_stats()
            print(f"\r[实时统计] 主题:{stats['total_topics']}(新增{stats['new_topics']}) "
                  f"回复:{stats['total_replies']}(新增{stats['new_replies']}) "
                  f"用户:{stats['total_users']}(新增{stats['new_users']})", end='')
            time.sleep(self.interval)
            
    def stop(self):
        self.running = False
        self.join()
        print()  # 换行
