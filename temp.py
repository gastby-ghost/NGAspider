import scrapy
from scrapy import Request
from ..items import TopicItem, ReplyItem, UserItem
from urllib.parse import urljoin, parse_qs
import time
from datetime import datetime
from sqlalchemy.orm import scoped_session
from sqlalchemy.exc import SQLAlchemyError
from ..models import Base  # 确保导入Base
import psutil
import os

class NgaSpider(scrapy.Spider):
    name = 'nga'
    allowed_domains = ['bbs.nga.cn']
    start_urls = ['https://bbs.nga.cn/thread.php?fid=-7']
    
    def __init__(self, *args, **kwargs):
        super(NgaSpider, self).__init__(*args, **kwargs)
        self.topic_last_reply_cache = {}
        self.db_session = None
        self.db_url = kwargs.get('db_url')
        self.process = psutil.Process(os.getpid())
    
    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        spider = super(NgaSpider, cls).from_crawler(crawler, *args, **kwargs)
        spider._init_db()
        return spider
    
    def _init_db(self):
        from ..utils.db_utils import create_db_session
        try:
            session_factory = create_db_session(self.db_url)
            self.db_session = scoped_session(lambda: session_factory)
            self.logger.info("数据库连接初始化成功")
        except Exception as e:
            self.logger.error(f"数据库初始化失败: {e}")
            raise
    
    def close(self, reason):
        if self.db_session:
            try:
                self.db_session.remove()
                self.logger.info("数据库会话已关闭")
            except Exception as e:
                self.logger.error(f"关闭数据库会话时出错: {e}")
        super().close(reason)
    
    def parse(self, response):
        for page in range(1, 11):  # 爬取前10页主题列表
            yield Request(
                url=f"https://bbs.nga.cn/thread.php?fid=-7&page={page}",
                callback=self.parse_topic_list
            )

    def parse_topic_list(self, response):
        for row in response.xpath('//*[contains(@class, "topicrow")]'):
            topic_link = row.xpath('.//a[contains(@class, "topic")]/@href').get()
            if not topic_link or 'tid=' not in topic_link:
                continue
            
            tid = topic_link.split('tid=')[1].split('&')[0]
            title = row.xpath('.//a[contains(@class, "topic")]/text()').get()
            if title == '帖子发布或回复时间超过限制':
                continue
            
            db_last_reply = self.get_last_reply_from_db(tid)
            self.topic_last_reply_cache[tid] = db_last_reply
            
            if db_last_reply and not self.is_newer(
                row.xpath('.//a[contains(@class, "replydate")]/@title').get(),
                db_last_reply
            ):
                continue
            
            # 生成主题和用户信息
            yield TopicItem(
                tid=tid,
                title=title,
                poster_id=row.xpath('.//*[@class="author"]/@title').re_first(r'用户ID (\d+)'),
                post_time=row.xpath('.//span[contains(@class, "postdate")]/@title').get(),
                re_num=row.xpath('.//*[@class="replies"]/text()').get(),
                sampling_time=self._now_time(),
                last_reply_date=row.xpath('.//a[contains(@class, "replydate")]/@title').get(),
                partition=row.xpath('.//td[@class="c2"]/span[@class="titleadd2"]/a[@class="silver"]/text()').get() or '水区'
            )
            
            # 生成回复页请求（从最后一页开始）
            yield Request(
                url=f"https://bbs.nga.cn/read.php?tid={tid}&page=999",
                callback=self.parse_replies,
                meta={'tid': tid, 'db_last_reply': db_last_reply}
            )

    def parse_replies(self, response):
        meta = response.meta
        tid = meta['tid']
        db_last_reply = meta['db_last_reply']

        # 首次请求时解析最后一页
        if 'last_page' not in meta:
            last_page_link = response.xpath('//a[contains(@class, "invert") and @title="最后页"]/@href').get()
            if last_page_link:
                last_page = int(parse_qs(last_page_link.split('?')[1]).get('page', [1])[0])
            else:
                page_links = [int(p.split('=')[-1]) for p in response.xpath('//a[contains(@href, "page=")]/@href').re(r'page=\d+')]
                last_page = max(page_links) if page_links else 1
            
            meta['last_page'] = last_page
            meta['current_page'] = last_page
        
        current_page = meta['current_page']
        replies = response.xpath('//*[@class="forumbox postbox"]')
        
        # 获取本页最后回复时间
        last_reply_time = None
        reply_times = [r.xpath('.//*[starts-with(@id, "postdate")]/text()').get() for r in replies]
        if reply_times:
            last_reply_time = reply_times[-1]
            if db_last_reply and not self.is_newer(last_reply_time, db_last_reply):
                self.logger.info(f"终止爬取主题 {tid}，最后回复时间 {last_reply_time} <= 数据库记录 {db_last_reply}")
                return
        
        # 处理本页回复
        for reply in replies:
            post_time = reply.xpath('.//*[starts-with(@id, "postdate")]/text()').get()
            if db_last_reply and post_time and not self.is_newer(post_time, db_last_reply):
                continue
            
            yield ReplyItem(
                rid=reply.xpath('.//*[starts-with(@id, "postcontainer")]/a[1]/@id').get() or f"{tid}_pid0Anchor",
                tid=tid,
                parent_rid=(
                    (quote.split('pid=')[1].split('&')[0] 
                    if (quote := reply.xpath('.//a[contains(@title, "打开链接")]/@href').get()) 
                    and 'pid=' in quote else None
                ),
                content=reply.xpath('.//*[starts-with(@id, "postcontent")]/text()').get(),
                recommendvalue=reply.xpath('.//span[contains(@class,"recommendvalue")]/text()').get('0'),
                post_time=post_time,
                poster_id=(
                    poster.split('uid=')[1].split('&')[0] 
                    if (poster := reply.xpath('.//*[starts-with(@id, "postauthor")]/@href').get()) 
                    else ''
                ),
                sampling_time=self._now_time()
            )
        
        # 请求前一页
        if current_page > 1:
            meta['current_page'] = current_page - 1
            yield Request(
                url=f"https://bbs.nga.cn/read.php?tid={tid}&page={meta['current_page']}",
                callback=self.parse_replies,
                meta=meta
            )

    # 其他辅助方法保持不变
    def get_last_reply_from_db(self, tid):
        from ..models import Topic
        try:
            return self.db_session.query(Topic.last_reply_date).filter_by(tid=tid).scalar()
        except Exception as e:
            self.logger.error(f"数据库查询失败: {e}")
            return None

    def is_newer(self, time1, time2):
        try:
            return self._parse_nga_time(time1) > self._parse_nga_time(time2)
        except:
            return True

    def _parse_nga_time(self, time_str):
        for fmt in ['%Y-%m-%d %H:%M:%S', '%y-%m-%d %H:%M:%S', '%H:%M:%S']:
            try:
                return datetime.strptime(time_str, fmt)
            except ValueError:
                continue
        return datetime.min

    def _now_time(self):
        return time.strftime("%Y-%m-%d-%H-%M-%S", time.localtime())
