"""
NGA爬虫定时任务运行器 - 添加信号处理确保资源释放
"""
from apscheduler.schedulers.blocking import BlockingScheduler
from datetime import datetime
import logging
import signal
import sys
from main_db import main  # 导入原有主函数

def run_scheduled_job():
    """定时执行的任务"""
    try:
        logging.info("Starting scheduled NGA crawl job")
        main()  # 不再需要统计线程参数
        logging.info("Job completed successfully")
    except Exception as e:
        logging.error(f"Job failed: {str(e)}")

def stop_scheduler():
    """停止调度器和相关资源"""
    logging.info("Stopping scheduler and resources")
    try:
        scheduler.shutdown(wait=False)  # 立即关闭调度器
    except Exception as e:
        logging.error(f"Error shutting down scheduler: {e}")

def signal_handler(sig, frame):
    """处理Ctrl+C信号"""
    logging.info(f"Received signal {sig}, shutting down...")
    stop_scheduler()
    sys.exit(0)

if __name__ == "__main__":
    # 注册信号处理
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # 配置日志
    logging.basicConfig(
        filename='nga_schedule.log',
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    # 创建调度器
    scheduler = BlockingScheduler()
    
    # 添加定时任务
    scheduler.add_job(
        run_scheduled_job,
        'interval',
        minutes=15,
        next_run_time=datetime.now()
    )
    
    logging.info("Scheduler started - Press Ctrl+C to exit")
    try:
        scheduler.start()
    except Exception as e:
        logging.error(f"Scheduler error: {e}")
    finally:
        stop_scheduler()  # 确保异常时也执行清理
