# main_db.py
"""
NGA论坛数据爬取主程序(数据库版本)

功能：
1. 使用Selenium自动化浏览器访问NGA水区
2. 加载预先获取的登录cookies
3. 爬取帖子列表和发帖人信息
4. 将数据保存到SQLite数据库和CSV文件(可选)
"""

import time
import json
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from models import Topic, Reply, User
from db_utils import create_db_session
from selenium.webdriver.chrome.service import Service

StopWords = '停用词库.txt'
# 为每个实例分配不同端口
service1 = Service(port=6040)
service2 = Service(port=6052)
service3 = Service(port=6064)
driver = webdriver.Chrome(service=service1)
driver_user = webdriver.Chrome(service=service2)
driver_reply = webdriver.Chrome(service=service3)

driver.get("https://bbs.nga.cn/thread.php?fid=-7")
driver_user.get('https://bbs.nga.cn/nuke.php?func=ucp&uid=36587915')
driver_reply.get("https://bbs.nga.cn/thread.php?fid=-7")

driver.delete_all_cookies()
driver_user.delete_all_cookies()
driver_reply.delete_all_cookies()

# 加载cookies
with open('cookies.txt', 'r') as cookief:
    cookieslist = json.load(cookief)
    for cookie in cookieslist:
        driver.add_cookie(cookie)
        driver_user.add_cookie(cookie)
        driver_reply.add_cookie(cookie)

print('cookies加载完成')
driver.refresh()

# 初始化存储列表
topics = []
replies = []
users = {}

# 原有辅助函数保持不变
def is_ElementExist(ddriver, xpath):
    try:
        ddriver.find_element(By.XPATH, xpath)
        return True
    except:
        return False

def is_number(s):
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
    return time.strftime("%Y-%m-%d-%H-%M-%S", time.localtime())

def get_replies(session, driver_reply,driver_user, tid):
    
    driver_reply.get(f"https://bbs.nga.cn/read.php?tid={tid}")
    
    while 1:
        if  is_ElementExist(driver_reply, '//a[@title="继续访问艾泽拉斯国家地理"]'):
            driver_reply.refresh()
        reply_elements = driver_reply.find_elements(By.XPATH, '//*[@class="forumbox postbox"]')
        
        for reply in reply_elements:
            try:
                post_id = reply.find_element(By.XPATH, './/*[starts-with(@id, "postcontainer")]/a[1]').get_attribute('id')
                if post_id=='pid0Anchor':
                    post_id=tid+post_id
                poster_href = reply.find_element(By.XPATH, './/*[starts-with(@id, "postauthor")]').get_attribute('href')
                poster_id = poster_href.split('uid=')[1].split('&')[0] if 'uid=' in poster_href else ''
                
                content = reply.find_element(By.XPATH, './/*[starts-with(@id, "postcontent") '
                                                    'and string-length(translate(substring(@id, 12), "0123456789", "")) = 0]').text
                recommendvalue = 0
                if is_ElementExist(reply, './/span[contains(@class,"recommendvalue")]'):
                    recommendvalue = reply.find_element(By.XPATH, './/span[contains(@class,"recommendvalue")]').text
                
                post_time = reply.find_element(By.XPATH, './/*[starts-with(@id, "postdate")]').text
                parent_rid = None
                if is_ElementExist(reply, './/div[contains(@class, "quote")]'):
                    if is_ElementExist(reply,'.//a[contains(@title, "打开链接")]'):
                        quote_link = reply.find_element(By.XPATH,'.//a[contains(@title, "打开链接")]')
                        parent_href = quote_link.get_attribute('href')
                        parent_rid = parent_href.split('pid=')[1].split('&')[0] if 'pid=' in parent_href else None

                
                reply_obj = Reply(
                    rid=post_id,
                    tid=tid,
                    parent_rid=parent_rid,
                    content=content,
                    recommendvalue=recommendvalue,
                    post_time=post_time,
                    poster_id=poster_id,
                    sampling_time=now_time()
                )
                if session:
                    try:
                        # 使用merge()性能更高，自动处理重复记录
                        session.merge(reply_obj)
                    except Exception as e:
                        print(f"保存回复数据失败: {e}")
                if not session.query(User).filter_by(uid=poster_id).first():
                    try:
                        reply_obj.poster_id=poster_id
                        get_user(session, driver_user, poster_id)
                    except  Exception as e:
                        print(f"从网页获取用户错误: {e}")
            except Exception as e:
                print(f"错误: {e}")
        if is_ElementExist(driver_reply, '//a[@title="加载下一页"]'):
            continue_link = driver_reply.find_element(By.XPATH, '//a[@title="加载下一页"]')
            try:
                continue_link.click()
                driver_reply.refresh()
            except Exception as e:
                print(f"加载出错: {e}")
        else:
            break

def get_user(session, driver_user, uid):
    user_history_re_num = ''
    user_prestige = ''
    user_group = '匿名用户'
    user_reg_date = ''
    driver_user.get('https://bbs.nga.cn/nuke.php?func=ucp&uid=' + uid)
    if is_ElementExist(driver_user, '//label[contains(text(), "用 户 组")]/../span/span'):
        user_group = driver_user.find_element(By.XPATH, '//label[contains(text(), "用 户 组")]/../span/span').text
    if is_ElementExist(driver_user, '//label[contains(text(), "注册日期")]/../span'):
        user_reg_date = driver_user.find_element(By.XPATH,
            '//label[contains(text(), "注册日期")]/../span').text

    user_obj = User(
        uid=uid,
        user_group=user_group,
        reg_date=user_reg_date,
        prestige=user_prestige,
        history_re_num=user_history_re_num
    )
    if session:
        try:
            session.add(user_obj)
        except Exception as e:
            print(f"保存用户数据失败: {e}")
    return user_obj

# 主爬取逻辑
def main(save_to_csv=True):
    """主爬取函数
    Args:
        save_to_csv: 是否保存到CSV
    """
    
    session = create_db_session()
    if not session:
        print("警告: 无法连接到数据库，仅保存到CSV")
        save_to_csv = True

    page=1
    try:
        while 1:  # 爬取前10页
            driver.get(f"https://bbs.nga.cn/thread.php?fid=-7&page={page}")
            if not is_ElementExist(driver, '//a[@title="继续访问艾泽拉斯国家地理"]'):
                row_list = driver.find_elements(By.XPATH, '//*[@class="row1 topicrow"]')
                row_list.extend(driver.find_elements(By.XPATH, '//*[@class="row2 topicrow"]'))

                page=page+1
                for row in row_list:
                    try:
                        link = str(row.find_element(By.XPATH, './/a[contains(@class, "topic")]').get_attribute('href'))
                        # 使用 split('tid=') 和 split('&') 的组合来确保提取正确的 tid
                        tid = link.split('tid=')[1].split('&')[0]

                        title = row.find_element(By.XPATH, './/a[contains(@class, "topic")]').text
                        if title == '帖子发布或回复时间超过限制':
                            continue
              
                        poster_id = str(row.find_element(By.CLASS_NAME, 'author').get_attribute('title')).split("用户ID ")[1]
                        post_time = row.find_element(
                            By.XPATH, 
                            './/span[contains(@class, "silver") and contains(@class, "postdate")]'
                        ).get_attribute("title")
                        re_num = row.find_element(By.CLASS_NAME, 'replies').text
                        
                        last_reply_date=row.find_element(
                            By.XPATH, 
                            './/a[contains(@class, "replydate")]'
                        ).get_attribute("title")

                        partition = '水区'
                        if is_ElementExist(row, './td[@class="c2"]/span[@class="titleadd2"]/a[@class="silver"]'):
                            partition = row.find_element(By.XPATH,
                                './td[@class="c2"]/span[@class="titleadd2"]/a[@class="silver"]').text
                        
                        # 先保存用户
                        if not session.query(User).filter_by(uid=poster_id).first():
                            user_obj=get_user(session, driver_user, poster_id)

                        # 再保存主题
                        # 检查主题是否已存在
                        existing_topic = session.query(Topic).filter_by(tid=tid).first()
                        if existing_topic:
                            # 如果主题已存在且最后回复时间未更新，则跳过
                            if existing_topic.last_reply_date and last_reply_date >= existing_topic.last_reply_date :
                                # 最后保存回复，确保外键关系
                                existing_topic.last_reply_date = last_reply_date
                                session.add(existing_topic)  # 显式标记对象为dirty
                                get_replies(session,driver_reply,driver_user,existing_topic)
                                session.commit()
                            # 否则使用现有对象继续处理
                            topic_obj = existing_topic
                        else:
                            topic_obj = Topic(
                                tid=tid,
                                title=title,
                                poster_id=poster_id,
                                post_time=post_time,
                                re_num=re_num,
                                sampling_time=now_time(),
                                last_reply_date=last_reply_date  # 初始化为None
                            )
                            if session:
                                try:
                                    # 对于主题也使用merge()提高性能
                                    session.add(topic_obj)
                                except Exception as e:
                                    print(f"保存主题数据失败: {e}")
                            get_replies(session,driver_reply,driver_user,tid)
                            session.commit()
                    except Exception as e:
                        print(f"问题: {e}")
                        continue
            else:
                driver.refresh()
            if page>5:
                break
    except Exception as e:
        print(f"问题: {e}")  
    finally:
        try:
            if session:
                session.close()
        except Exception as e:
            print(f"关闭资源时出错: {e}")
        finally:
            try:
                driver.quit()
            except:
                pass
            try:
                driver_user.quit()
            except:
                pass
            try:
                driver_reply.quit()
            except:
                pass
            print("浏览器已关闭，爬取任务完成")

if __name__ == '__main__':
    main(save_to_csv=True)  # 设置为False可仅保存到数据库
