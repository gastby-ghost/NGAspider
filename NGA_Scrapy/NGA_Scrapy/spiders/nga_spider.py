import scrapy
from scrapy import Request
from ..items import TopicItem, ReplyItem,UserItem
from urllib.parse import urljoin
import time

class NgaSpider(scrapy.Spider):
    name = 'nga'
    allowed_domains = ['bbs.nga.cn']
    start_urls = ['https://bbs.nga.cn/thread.php?fid=-7']
    custom_settings = {
        'CONCURRENT_REQUESTS': 1,
        'DOWNLOAD_DELAY': 2,
    }

    def parse(self, response):
        # 解析主题列表页
        for page in range(1, 6):  # 爬取前5页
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
                last_reply_date=last_reply_date
            )
            yield topic_item
            
            # 请求用户信息
            yield Request(
                url=f"https://bbs.nga.cn/nuke.php?func=ucp&uid={poster_id}",
                callback=self.parse_user,
                meta={'uid': poster_id}
            )
            
            # 请求回复页
            yield Request(
                url=f"https://bbs.nga.cn/read.php?tid={tid}",
                callback=self.parse_replies,
                meta={'tid': tid}
            )

    def parse_replies(self, response):
        tid = response.meta['tid']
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
                yield Request(
                    url=f"https://bbs.nga.cn/nuke.php?func=ucp&uid={poster_id}",
                    callback=self.parse_user,
                    meta={'uid': poster_id}
                )
        
        # 处理分页
        next_page = response.xpath('//a[@title="加载下一页"]/@href').get()
        if next_page:
            yield Request(
                url=urljoin(response.url, next_page),
                callback=self.parse_replies,
                meta={'tid': tid}
            )

    def parse_user(self, response):
        uid = response.meta['uid']
        user_group = response.xpath('//label[contains(text(), "用 户 组")]/../span/span/text()').get('匿名用户')
        reg_date = response.xpath('//label[contains(text(), "注册日期")]/../span/text()').get()
        
        user_item=UserItem(
            uid=uid,
            user_group=user_group,
            reg_date= reg_date,
            prestige= '',
            history_re_num= '')
        yield user_item


    def _now_time(self):
        return time.strftime("%Y-%m-%d-%H-%M-%S", time.localtime())
