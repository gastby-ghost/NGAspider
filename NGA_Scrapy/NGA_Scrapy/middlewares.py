import scrapy
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.common.exceptions import WebDriverException
import time
import json
import os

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
