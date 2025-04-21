# middlewares.py
import scrapy
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.common.exceptions import WebDriverException
import time
import json
import os
from playwright.sync_api import sync_playwright
from scrapy.exceptions import NotConfigured

'''
class SeleniumMiddleware:
    def __init__(self):
        self.driver = None
        self.cookies_loaded = False
        self.logger = None  # 初始化logger变量

    def process_request(self, request, spider):
        # 从spider获取logger
        if not self.logger:
            self.logger = spider.logger
            
        if not self.driver:
            self.logger.debug("初始化浏览器驱动...")
            self._init_drivers(spider)  # 传递spider对象
            self._load_cookies(spider)  # 传递spider对象
        
        if 'nga.cn' in request.url:
            driver = self._select_driver(request)
            try:
                self.logger.debug(f"正在访问URL: {request.url}")
                driver.get(request.url)
                time.sleep(2)  # 等待页面加载
                self.logger.debug(f"页面加载完成，当前URL: {driver.current_url}")
                
                # 处理可能的弹窗
                try:
                    alert = driver.switch_to.alert
                    alert_text = alert.text
                    alert.accept()
                    self.logger.debug(f"已处理弹窗: {alert_text}")
                    time.sleep(1)
                except:
                    self.logger.debug("未检测到弹窗")
                    pass
                
                # 返回包含页面源代码的响应
                self.logger.debug("返回HTML响应")
                return scrapy.http.HtmlResponse(
                    url=driver.current_url,
                    body=driver.page_source.encode('utf-8'),
                    encoding='utf-8',
                    request=request
                )
            except WebDriverException as e:
                spider.logger.error(f"Selenium请求处理失败: {str(e)}")
                return None

    def _init_drivers(self, spider):
        service1 = Service()
        
        try:
            self.driver = webdriver.Chrome(service=service1)
            self.driver.get("https://bbs.nga.cn/thread.php?fid=-7")
            self.logger.debug(f"成功初始化Chrome浏览器，窗口大小: {self.driver.get_window_size()}")
        except Exception as e:
            self.logger.error(f"浏览器初始化失败: {str(e)}")
            raise

    def _load_cookies(self, spider):
        cookiesfile='C:/Users/19810/Desktop/NGAspider/cookies.txt'
        if not os.path.exists(cookiesfile):
            self.logger.error("cookies.txt未找到，请先运行get_cookies.py")
            raise FileNotFoundError("cookies.txt not found. Please run get_cookies.py first.")
            
        try:
            with open(cookiesfile, 'r') as f:
                cookies = json.load(f)
            
            self.logger.info(f"从{cookiesfile}加载了{len(cookies)}个cookies")
            
            if self.driver:
                self.driver.delete_all_cookies()
                for cookie in cookies:
                    self.driver.add_cookie(cookie)
                self.driver.refresh()
                self.logger.debug("Cookies设置完成")
            
            self.cookies_loaded = True
            self.logger.info("Cookies加载完成")
        except Exception as e:
            self.logger.error(f"加载cookies失败: {str(e)}")
            raise

    def _select_driver(self, request):
        return self.driver

    def close_spider(self, spider):
        for driver in [self.driver, self.user_driver, self.reply_driver]:
            try:
                if driver:
                    driver.quit()
            except:
                pass

'''

class PlaywrightMiddleware:
    def __init__(self):
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self.logger = None
        self.cookies_loaded = False

    @classmethod
    def from_crawler(cls, crawler):
        if not crawler.settings.getbool('PLAYWRIGHT_ENABLED', True):
            raise NotConfigured('Playwright middleware not enabled')
        return cls()

    def process_request(self, request, spider):
        # 初始化logger
        if not self.logger:
            self.logger = spider.logger
            
        # 初始化Playwright
        if not self.playwright:
            self._init_playwright(spider)
            
        # 只处理nga.cn的请求
        if 'nga.cn' in request.url:
            try:
                self.logger.debug(f"正在访问URL: {request.url}")
                
                # 使用更智能的导航代替直接goto
                self.page.goto(request.url, wait_until="domcontentloaded")
                self.logger.debug(f"页面加载完成，当前URL: {self.page.url}")
                
                # 处理可能的弹窗
                self._handle_alert()
                
                # 确保页面完全加载
                self.page.wait_for_load_state("networkidle", timeout=5000)
                
                self.logger.debug("返回HTML响应")
                return scrapy.http.HtmlResponse(
                    url=self.page.url,
                    body=self.page.content().encode('utf-8'),
                    encoding='utf-8',
                    request=request
                )
            except Exception as e:
                spider.logger.error(f"Playwright请求处理失败: {str(e)}")
                # 发生错误时尝试重新初始化
                self._reinit_playwright(spider)
                return None

    def _init_playwright(self, spider):
        try:
            self.logger.debug("初始化Playwright...")
            self.playwright = sync_playwright().start()
            
            # 配置浏览器选项
            self.browser = self.playwright.chromium.launch(
                headless=True,
                args=[
                    '--disable-gpu',
                    '--no-sandbox',
                    '--disable-dev-shm-usage',
                    '--disable-extensions',
                    '--disable-infobars',
                    '--disable-notifications',
                ]
            )
            
            # 创建上下文，禁用图片加载提升性能
            self.context = self.browser.new_context(
                viewport={'width': 1920, 'height': 1080},
                java_script_enabled=True,
                ignore_https_errors=True,
                # 禁用图片加载
                permissions=[],
                extra_http_headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
                }
            )
            
            self.page = self.context.new_page()
            
            # 加载cookies
            self._load_cookies(spider)
            
            # 初始导航到首页
            self.page.goto("https://bbs.nga.cn/thread.php?fid=-7", wait_until="domcontentloaded")
            self.logger.debug("Playwright初始化完成")
            
        except Exception as e:
            self.logger.error(f"Playwright初始化失败: {str(e)}")
            self._close_playwright()
            raise

    def _reinit_playwright(self, spider):
        """重新初始化Playwright"""
        self.logger.warning("尝试重新初始化Playwright...")
        self._close_playwright()
        self._init_playwright(spider)

    def _load_cookies(self, spider):
        cookiesfile = 'C:/Users/19810/Desktop/NGAspider/cookies.txt'
        if not os.path.exists(cookiesfile):
            self.logger.error("cookies.txt未找到，请先运行get_cookies.py")
            raise FileNotFoundError("cookies.txt not found. Please run get_cookies.py first.")
            
        try:
            with open(cookiesfile, 'r') as f:
                cookies = json.load(f)
            
            # 转换cookie格式为Playwright需要的格式
            playwright_cookies = []
            for cookie in cookies:
                playwright_cookies.append({
                    'name': cookie['name'],
                    'value': cookie['value'],
                    'domain': cookie.get('domain', '.nga.cn'),
                    'path': cookie.get('path', '/'),
                    'expires': cookie.get('expiry', int(time.time()) + 3600),
                    'httpOnly': cookie.get('httpOnly', False),
                    'secure': cookie.get('secure', False),
                    'sameSite': 'Lax'
                })
            
            self.context.add_cookies(playwright_cookies)
            self.logger.info(f"从{cookiesfile}加载了{len(cookies)}个cookies")
            
            # 刷新页面使cookie生效
            self.page.reload(wait_until="domcontentloaded")
            self.cookies_loaded = True
            self.logger.info("Cookies加载完成")
            
        except Exception as e:
            self.logger.error(f"加载cookies失败: {str(e)}")
            raise

    def _handle_alert(self):
        """处理可能的弹窗"""
        try:
            def handle_dialog(dialog):
                self.logger.debug(f"已处理弹窗: {dialog.message}")
                dialog.accept()
            
            self.page.on('dialog', handle_dialog)
            # 不需要主动触发 alert
        except Exception as e:
            self.logger.debug(f"弹窗处理异常: {str(e)}")


    def _close_playwright(self):
        """安全关闭Playwright资源"""
        try:
            if self.page and not self.page.is_closed():
                self.page.close()
        except:
            pass
        
        try:
            if self.context:
                self.context.close()
        except:
            pass
        
        try:
            if self.browser:
                self.browser.close()
        except:
            pass
        
        try:
            if self.playwright:
                self.playwright.stop()
        except:
            pass

    def close_spider(self, spider):
        self._close_playwright()
