"""
NGA论坛数据爬取主程序

功能：
1. 使用Selenium自动化浏览器访问NGA水区
2. 加载预先获取的登录cookies
3. 爬取帖子列表和发帖人信息
4. 将数据保存为CSV文件

依赖：
- Selenium WebDriver
- Chrome浏览器和对应chromedriver
- pandas数据处理库
"""

import time
import json
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from items import Topic

# 停用词文件路径(未使用)
StopWords = '停用词库.txt'

# 初始化两个浏览器实例：
# driver - 用于爬取帖子列表
# driver_user - 用于查询用户信息
driver = webdriver.Chrome()
driver_user = webdriver.Chrome()

# 访问初始页面
driver.get("https://bbs.nga.cn/thread.php?fid=-7")  # NGA水区
driver_user.get('https://bbs.nga.cn/nuke.php?func=ucp&uid=36587915')  # 用户信息页面

# 清除可能存在的旧cookies
driver.delete_all_cookies()
driver_user.delete_all_cookies()


def is_ElementExist(ddriver, xpath):
    """检查页面元素是否存在
    
    参数:
        ddriver: WebDriver实例
        xpath: 要查找元素的XPath表达式
        
    返回:
        bool: 元素是否存在
    """
    try:
        ddriver.find_element(By.XPATH, xpath)
        return True
    except:
        return False


def is_number(s):
    """检查字符串是否为数字(支持整数、浮点和Unicode数字)
    
    参数:
        s: 要检查的字符串
        
    返回:
        bool: 是否为数字
    """
    try:
        float(s)
        return True
    except ValueError:
        pass

    try:
        import unicodedata
        unicodedata.numeric(s)
        return True
    except (TypeError, ValueError):
        pass
    return False


def now_time():
    """获取当前格式化时间字符串
    
    返回:
        str: 格式为YYYY-MM-DD-HH-MM-SS的时间字符串
    """
    return time.strftime("%Y-%m-%d-%H-%M-%S", time.localtime())


# 加载预先保存的cookies
with open('cookies.txt', 'r') as cookief:
    cookieslist = json.load(cookief)
    for cookie in cookieslist:
        driver.add_cookie(cookie)  # 为主浏览器添加cookie
        driver_user.add_cookie(cookie)  # 为用户信息查询浏览器添加cookie

print('cookies加载完成')

# 刷新页面使cookies生效
driver.refresh()

# 初始化存储爬取结果的列表
content = []
time.sleep(1)  # 等待页面加载
# 主爬取循环 - 爬取5页帖子
for i in range(5):
    # 检查是否需要跳过安全提示页面
    if not is_ElementExist(driver, '//a[@title="继续访问艾泽拉斯国家地理"]'):
        # 获取当前页所有帖子行(row1和row2交替样式),row1表示当前话题区，因此没有标识，row2表示子区，有标识
        row_list = driver.find_elements(By.XPATH, '/    ')
        row_list.extend(driver.find_elements(By.XPATH, '//*[@class="row2 topicrow"]'))
        
        # 处理每个帖子
        for row in row_list:
            try:
                # 提取帖子基本信息
                link = str(row.find_element(By.CLASS_NAME, 'replies').get_attribute('href'))
                tid = link[32:]  # 从URL中提取帖子ID
                title = row.find_element(By.CLASS_NAME, 'topic').text
                if title == '帖子发布或回复时间超过限制':
                    continue  # 跳过无效帖子
                
                # 提取发帖人信息
                poster_id = str(row.find_element(By.CLASS_NAME, 'author').get_attribute('title'))[5:]
                post_time = str(row.find_element(By.CLASS_NAME, 'silver.postdate').get_attribute('title'))
                poster_name = row.find_element(By.CLASS_NAME, 'author').text
                re_num = row.find_element(By.CLASS_NAME, 'replies').text  # 回复数
                
                # 确定分区(默认为水区)
                partition = '水区'
                if is_ElementExist(row, './td[@class="c2"]/span[@class="titleadd2"]/a[@class="silver"]'):
                    partition = row.find_element(By.XPATH,
                        './td[@class="c2"]/span[@class="titleadd2"]/a[@class="silver"]').text
                
                sampling_time = now_time()  # 记录爬取时间

                # 初始化用户详细信息变量
                user_history_re_num = ''
                user_prestige = ''
                user_group = ''
                user_reg_date = ''
                
                # 如果发帖人ID是数字(有效用户ID)，查询用户详细信息
                if is_number(poster_id):
                    driver_user.get('https://bbs.nga.cn/nuke.php?func=ucp&uid=' + poster_id)
                    user_group = driver_user.find_element(By.XPATH, '//label[contains(text(), "用 户 组")]/../span/span').text
                    if is_ElementExist(driver_user, '//label[contains(text(), "注册日期")]/../span'):
                        user_reg_date = driver_user.find_element(By.XPATH,
                        '//label[contains(text(), "注册日期")]/../span').text  
                    if is_ElementExist(driver_user, '//label[contains(text(), "威望")]/../span'):
                        user_prestige = (driver_user.find_element(By.XPATH,
                            '//label[contains(text(), "威望")]/../span').text)[2:]
                    if is_ElementExist(driver_user, '//label[contains(text(), "发帖数")]/../span'):
                        user_history_re_num = (driver_user.find_element(By.XPATH,
                            '//label[contains(text(), "发帖数")]/../span').text)[2:]
                    
  
                    

                # 构建帖子数据字典
                item = {
                    'tid': tid,  # 帖子ID
                    'title': title,  # 帖子标题
                    'reply_num': re_num,  # 回复数量
                    'partition': partition,  # 分区名称
                    'post_time': post_time,  # 发帖时间
                    'poster_id': poster_id,  # 发帖人ID
                    'poster_name': poster_name,  # 发帖人昵称
                    'poster_history_re_num': user_history_re_num,  # 发帖人历史发帖数
                    'poster_prestige': user_prestige,  # 发帖人威望值
                    'poster_group': user_group,  # 发帖人用户组
                    'poster_reg_date': user_reg_date,  # 发帖人注册日期
                    'sampling_time': sampling_time  # 数据采集时间
                }
                print(item)  # 打印当前帖子信息
                content.append(item)  # 添加到结果列表
            except:
                continue
        continue_link = driver.find_element(By.XPATH, '//a[@title="加载下一页"]')
        continue_link.click()
        driver.refresh()

    else:
        time.sleep(3)
        skip_link = driver.find_element(By.XPATH, '//a[@title="继续访问艾泽拉斯国家地理"]')
        skip_link.click()

# 将爬取结果转换为pandas DataFrame
data = pd.DataFrame(content)

# 保存数据到CSV文件，文件名包含当前时间戳
csv_filename = "ngaData" + str(now_time()) + ".csv"
data.to_csv(csv_filename, index=False, sep=',')
print(f"数据已保存到 {csv_filename}")

# 等待5秒确保所有操作完成
time.sleep(5)

# 关闭浏览器实例
driver.quit()  # 关闭主浏览器
driver_user.quit()  # 关闭用户信息查询浏览器
print("浏览器已关闭，爬取任务完成")
