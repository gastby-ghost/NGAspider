BOT_NAME = 'NGA_Scrapy'

SPIDER_MODULES = ['NGA_Scrapy.spiders']
NEWSPIDER_MODULE = 'NGA_Scrapy.spiders'

# 启用 Selenium 中间件
DOWNLOADER_MIDDLEWARES = {
    'NGA_Scrapy.middlewares.SeleniumMiddleware': 543,
}

# 配置管道
ITEM_PIPELINES = {
    'NGA_Scrapy.pipelines.NgaPipeline': 300,
}

# 遵守 robots.txt 规则
ROBOTSTXT_OBEY = False

# 配置日志
LOG_LEVEL = 'INFO'

# 日志配置
LOG_LEVEL = 'DEBUG'
LOG_FILE = 'nga_spider.log'
LOG_FILE_MAX_BYTES = 10 * 1024 * 1024  # 10MB
LOG_FILE_BACKUP_COUNT = 5
LOG_FORMAT = '%(asctime)s [%(name)s] %(levelname)s: %(message)s'
LOG_DATEFORMAT = '%Y-%m-%d %H:%M:%S'

custom_settings = {
    'CONCURRENT_REQUESTS': 1,
    'DOWNLOAD_DELAY': 1,
    'LOG_LEVEL': LOG_LEVEL,
    'LOG_FILE': LOG_FILE,
    'LOG_FORMAT': LOG_FORMAT,
    'LOG_DATEFORMAT': LOG_DATEFORMAT,
    'LOG_FILE_MAX_BYTES': LOG_FILE_MAX_BYTES,
    'LOG_FILE_BACKUP_COUNT': LOG_FILE_BACKUP_COUNT,
}
