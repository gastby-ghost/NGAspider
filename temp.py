# middlewares.py（新增/修改部分）
from twisted.internet import reactor, defer
from twisted.internet.threads import deferToThread
import random
import asyncio
from scrapy.exceptions import NotConfigured

class PlaywrightPoolMiddleware:
    _browser_pool = []      # 浏览器实例池
    _context_pool = []      # 上下文池
    _max_browsers = 4       # 最大浏览器实例数
    _request_queue = []     # 请求等待队列

    def __init__(self, crawler):
        self.crawler = crawler
        self._init_playwright()

    @classmethod
    def from_crawler(cls, crawler):
        if not crawler.settings.getbool('PLAYWRIGHT_POOL_ENABLED', True):
            raise NotConfigured
        return cls(crawler)

    def _init_playwright(self):
        """初始化Playwright主实例"""
        from playwright.async_api import async_playwright
        self.playwright = async_playwright().start()
        reactor.addSystemEventTrigger('after', 'shutdown', self._close_pool)

    async def _create_browser_instance(self):
        """创建单个浏览器实例"""
        browser = await self.playwright.chromium.launch(
            headless=True,
            args=['--disable-images', '--single-process']
        )
        context = await browser.new_context(
            user_agent='Mozilla/5.0...',
            ignore_https_errors=True
        )
        return browser, context

    def process_request(self, request, spider):
        """核心请求处理方法"""
        d = defer.Deferred()
        self._request_queue.append( (request, d) )
        self._dispatch_requests()
        return d

    def _dispatch_requests(self):
        """分发请求到可用浏览器"""
        while len(self._request_queue) > 0 and len(self._context_pool) > 0:
            context = self._context_pool.pop()
            request, deferred = self._request_queue.pop(0)
            
            # 使用线程池处理异步操作
            deferred = deferToThread(
                self._async_process_request,
                context, 
                request, 
                deferred
            )
            deferred.addCallback(self._release_context, context)

    async def _async_process_request(self, context, request, deferred):
        """实际处理请求的异步方法"""
        try:
            page = await context.new_page()
            await page.goto(request.url, wait_until="domcontentloaded")
            content = await page.content()
            await page.close()
            return HtmlResponse(
                url=page.url,
                body=content.encode('utf-8'),
                request=request
            )
        except Exception as e:
            spider.logger.error(f"Render error: {str(e)}")
            return None

    def _release_context(self, _, context):
        """释放上下文回池"""
        self._context_pool.append(context)
        self._dispatch_requests()

    def _close_pool(self):
        """关闭所有浏览器实例"""
        for browser, _ in self._browser_pool:
            asyncio.run(browser.close())
