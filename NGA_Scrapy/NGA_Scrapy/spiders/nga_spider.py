# nga_spider.py
import scrapy
from scrapy import Request
from ..items import TopicItem, ReplyItem, UserItem
from urllib.parse import urljoin
import time
from datetime import datetime
from sqlalchemy.orm import scoped_session
from sqlalchemy.exc import SQLAlchemyError
from ..models import Base  # 确保导入Base

class NgaSpider(scrapy.Spider):
    name = 'nga'
    allowed_domains = ['bbs.nga.cn']
    start_urls = ['https://bbs.nga.cn/thread.php?fid=-7']
    
    def __init__(self, *args, **kwargs):
        super(NgaSpider, self).__init__(*args, **kwargs)
        # 缓存主题的最新回复时间，减少数据库查询
        self.topic_last_reply_cache = {}
        # 数据库相关属性
        self.db_session = None
        self.db_url = kwargs.get('db_url')  # 允许从命令行传入db_url
    
    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        spider = super(NgaSpider, cls).from_crawler(crawler, *args, **kwargs)
        # 初始化数据库连接
        spider._init_db()
        return spider
    
    def _init_db(self):
        """初始化数据库连接"""
        from ..utils.db_utils import create_db_session
        try:
            # 使用scoped_session包装，确保线程安全
            session_factory = create_db_session(self.db_url)
            if session_factory is None:
                raise RuntimeError("无法创建数据库会话工厂")
            
            self.db_session = scoped_session(lambda: session_factory)
            self.logger.info("数据库连接初始化成功")
        except Exception as e:
            self.logger.error(f"数据库初始化失败: {e}")
            raise
    
    def close(self, reason):
        """爬虫关闭时清理资源"""
        if hasattr(self, 'db_session') and self.db_session:
            try:
                self.db_session.remove()
                self.logger.info("数据库会话已关闭")
            except Exception as e:
                self.logger.error(f"关闭数据库会话时出错: {e}")
        super().close(reason)
    
    def parse(self, response):
        # 解析主题列表页
        for page in range(1, 11):  # 爬取前5页
            yield Request(
                url=f"https://bbs.nga.cn/thread.php?fid=-7&page={page}",
                callback=self.parse_topic_list
            )

    def parse_topic_list(self, response):
        # 解析主题列表
        rows = response.xpath('//*[contains(@class, "topicrow")]')
        for row in rows:
            topic_link = row.xpath('.//a[contains(@class, "topic")]/@href').get()
            if not topic_link or 'tid=' not in topic_link:
                continue
                
            tid = topic_link.split('tid=')[1].split('&')[0]
            title = row.xpath('.//a[contains(@class, "topic")]/text()').get()
            if title == '帖子发布或回复时间超过限制':
                continue
                
            poster_id = row.xpath('.//*[@class="author"]/@title').re_first(r'用户ID (\d+)')
            post_time = row.xpath('.//span[contains(@class, "postdate")]/@title').get()
            re_num = row.xpath('.//*[@class="replies"]/text()').get()
            last_reply_date = row.xpath('.//a[contains(@class, "replydate")]/@title').get()
            
            # 获取数据库中该主题的最后回复时间
            db_last_reply = self.get_last_reply_from_db(tid)
            self.topic_last_reply_cache[tid] = db_last_reply  # 存入缓存
            
            # 只有当网页时间比数据库时间新时才处理
            if db_last_reply and not self.is_newer(last_reply_date, db_last_reply):
                self.logger.info(f"主题 {tid} 没有新回复 (数据库:{db_last_reply} >= 网页:{last_reply_date})")
                continue
                
            partition = '水区'
            partition_el = row.xpath('.//td[@class="c2"]/span[@class="titleadd2"]/a[@class="silver"]/text()')
            if partition_el:
                partition = partition_el.get()
                
            topic_item = TopicItem(
                tid=tid,
                title=title,
                poster_id=poster_id,
                post_time=post_time,
                re_num=re_num,
                sampling_time=self._now_time(),
                last_reply_date=last_reply_date,
                partition=partition
            )
            yield topic_item
            
            #self.logger.info(f"准备获取主题 {tid} 所有对应用户")
            # 请求用户信息 
            if poster_id:
                user_item=UserItem(
                        uid=poster_id,
                        user_group='',
                        reg_date='',
                        prestige='',
                        history_re_num='')
                yield user_item
            '''
            yield Request(
                url=f"https://bbs.nga.cn/nuke.php?func=ucp&uid={poster_id}",
                callback=self.parse_user,
                meta={'uid': poster_id},
                dont_filter=False
            )'''

            # 请求回复页
            yield Request(
                url=f"https://bbs.nga.cn/read.php?tid={tid}",
                callback=self.parse_replies,
                meta={'tid': tid, 'db_last_reply': db_last_reply}
            )

            #self.logger.info(f"已获取主题 {tid} 所有对应数据")

    def get_last_reply_from_db(self, tid):
        """从数据库获取主题的最后回复时间"""
        if not hasattr(self, 'db_session') or not self.db_session:
            self.logger.error("数据库会话未初始化")
            return None
            
        try:
            from ..models import Topic  # 局部导入避免循环引用
            topic = self.db_session.query(Topic).filter_by(tid=tid).first()
            return topic.last_reply_date if topic else None
        except SQLAlchemyError as e:
            self.logger.error(f"查询数据库出错: {e}")
            return None
        except Exception as e:
            self.logger.error(f"获取最后回复时间时发生意外错误: {e}")
            return None

    # 其他方法保持不变...
    def parse_replies(self, response):
        tid = response.meta['tid']
        db_last_reply = response.meta.get('db_last_reply')
        replies = response.xpath('//*[@class="forumbox postbox"]')
        
        for reply in replies:
            post_id = reply.xpath('.//*[starts-with(@id, "postcontainer")]/a[1]/@id').get()
            if post_id == 'pid0Anchor':
                post_id = tid + post_id
                
            poster_href = reply.xpath('.//*[starts-with(@id, "postauthor")]/@href').get()
            poster_id = poster_href.split('uid=')[1].split('&')[0] if poster_href and 'uid=' in poster_href else ''
            
            content = reply.xpath('.//*[starts-with(@id, "postcontent") '
                                 'and string-length(translate(substring(@id, 12), "0123456789", "")) = 0]/text()').get()
            
            recommendvalue = reply.xpath('.//span[contains(@class,"recommendvalue")]/text()').get('0')
            post_time = reply.xpath('.//*[starts-with(@id, "postdate")]/text()').get()
            
            # 如果设置了数据库最后回复时间，且当前回复时间不新于数据库记录，则跳过
            if db_last_reply and not self.is_newer(post_time, db_last_reply):
                self.logger.debug(f"跳过回复 {post_id}，回复时间 {post_time} 不新于数据库记录 {db_last_reply}")
                continue
            
            parent_rid = None
            if reply.xpath('.//div[contains(@class, "quote")]'):
                quote_link = reply.xpath('.//a[contains(@title, "打开链接")]/@href').get()
                if quote_link and 'pid=' in quote_link:
                    parent_rid = quote_link.split('pid=')[1].split('&')[0]
            
            reply_item = ReplyItem(
                rid=post_id,
                tid=tid,
                parent_rid=parent_rid,
                content=content,
                recommendvalue=recommendvalue,
                post_time=post_time,
                poster_id=poster_id,
                sampling_time=self._now_time()
            )
            yield reply_item
            
            # 请求用户信息
            if poster_id:
                user_item=UserItem(
                    uid=poster_id,
                    user_group='',
                    reg_date='',
                    prestige='',
                    history_re_num='')
                yield user_item
                '''
                yield Request(
                    url=f"https://bbs.nga.cn/nuke.php?func=ucp&uid={poster_id}",
                    callback=self.parse_user,
                    meta={'uid': poster_id},
                    dont_filter=False
                )'''
        
        # 处理分页
        next_page = response.xpath('//a[@title="加载下一页"]/@href').get()
        if next_page:
            yield Request(
                url=urljoin(response.url, next_page),
                callback=self.parse_replies,
                meta={'tid': tid, 'db_last_reply': db_last_reply}
            )

    # 其他方法保持不变...
    def parse_user(self, response):
        uid = response.meta['uid']
        user_group = response.xpath('//label[contains(text(), "用 户 组")]/../span/span/text()').get('匿名用户')
        reg_date = response.xpath('//label[contains(text(), "注册日期")]/../span/text()').get()
        
        user_item=UserItem(
            uid=uid,
            user_group=user_group,
            reg_date=reg_date,
            prestige='',
            history_re_num='')
        yield user_item

    def is_newer(self, time1, time2):
        """比较两个时间字符串，判断time1是否比time2新"""
        try:
            # 处理NGA的时间格式可能不一致的情况
            dt1 = self._parse_nga_time(time1)
            dt2 = self._parse_nga_time(time2)
            self.logger.debug(f"时间比较:  time1: {dt1}, time2: {dt2}，结果：{dt1 >= dt2}")
            return dt1 >= dt2
        except Exception as e:
            self.logger.error(f"时间比较错误: {e}, web_time: {time1}, db_time: {time2}")
            return True  # 如果解析失败，默认处理为新回复

    def _parse_nga_time(self, time_str):
        """解析NGA的各种时间格式"""
        if not time_str:
            return datetime.min
        
        # 尝试常见格式（按优先级排序）
        formats = [
            '%Y-%m-%d %H:%M:%S',  # 标准格式 2025-04-19 17:00:00
            '%y-%m-%d %H:%M:%S',  # 简写年份 25-04-19 17:00:00
            '%d-%m-%y %H:%M:%S',  # 日-月-年 19-04-25 17:00:00
            '%Y-%m-%d %H:%M',     # 缺少秒
            '%y-%m-%d %H:%M',     # 简写年份缺少秒
            '%d-%m-%y %H:%M',     # 日-月-年缺少秒
            '%m-%d %H:%M',        # 缺少年和秒
            '%H:%M:%S',           # 只有时间
            '%H:%M'               # 只有小时和分钟
        ]
        
        for fmt in formats:
            try:
                return datetime.strptime(time_str, fmt)
            except ValueError:
                continue
        
        # 如果都不匹配，返回最小时间
        self.logger.warning(f"无法解析的时间格式: {time_str}")
        return datetime.min


    def _now_time(self):
        return time.strftime("%Y-%m-%d-%H-%M-%S", time.localtime())
