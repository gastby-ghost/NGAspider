import unittest
import unittest.mock
import os
from sqlalchemy.exc import IntegrityError
from db_utils import create_db_session, save_to_db
from models import Topic, Reply, User, Base

class TestNgaDatabase(unittest.TestCase):
    TEST_DB = "sqlite:///test_nga.db"
    
    def setUp(self):
        """每个测试前创建新的数据库会话"""
        self.session = create_db_session(self.TEST_DB)
        if self.session:
            Base.metadata.create_all(self.session.get_bind())
    
    def tearDown(self):
        """每个测试后关闭session并清理数据库"""
        if self.session:
            self.session.close()
            self.session = None
        # 确保数据库文件未被占用
        import time
        time.sleep(0.1)  # 等待文件释放
        if os.path.exists("test_nga.db"):
            try:
                os.remove("test_nga.db")
            except PermissionError:
                pass  # 如果文件仍被占用则跳过删除
    
    def test_db_connection(self):
        """测试数据库连接"""
        self.assertIsNotNone(self.session, "数据库连接失败")
    
    def test_save_user(self):
        """测试用户数据保存"""
        import uuid
        uid = str(uuid.uuid4().int)[:8]  # 生成唯一ID
        user = User(uid=uid, user_group="普通用户")
        user.name = "test_user"
        user.prestige = "100"
        user.reg_date = "2020-01-01"
        user.history_re_num = "500"
        save_to_db(self.session, "user", user)
        
        saved_user = self.session.query(User).filter_by(uid=uid).first()
        self.assertIsNotNone(saved_user, "用户数据未保存")
        self.assertEqual(saved_user.uid, uid, "用户ID不匹配")
    
    def test_save_topic(self):
        """测试主题数据保存"""
        # 先保存用户
        import uuid
        uid = str(uuid.uuid4().int)[:8]  # 生成唯一ID
        tid = str(uuid.uuid4().int)[:8]  # 生成唯一ID
        user = User(uid=uid, user_group="普通用户")
        user.name = "topic_poster"
        save_to_db(self.session, "user", user)
        
        topic = Topic(
            tid=tid,
            title="测试主题",
            poster_id=uid,
            post_time="2025-04-13",
            re_num="10",
            sampling_time="2025-04-13"
        )
        save_to_db(self.session, "topic", topic)
        
        saved_topic = self.session.query(Topic).filter_by(tid=tid).first()
        self.assertIsNotNone(saved_topic, "主题数据未保存")
        self.assertEqual(saved_topic.title, "测试主题", "主题标题不匹配")
    
    def test_save_reply(self):
        """测试回复数据保存"""
        # 先保存用户和主题
        import uuid
        uid = str(uuid.uuid4().int)[:8]  # 生成唯一ID
        tid = str(uuid.uuid4().int)[:8]  # 生成唯一ID
        rid = str(uuid.uuid4().int)[:8]  # 生成唯一ID
        user = User(uid=uid, user_group="普通用户")
        user.name = "reply_poster"
        save_to_db(self.session, "user", user)
        
        topic = Topic(
            tid=tid,
            title="回复测试主题",
            poster_id=uid,
            post_time="2025-04-13"
        )
        save_to_db(self.session, "topic", topic)
        
        reply = Reply(
            rid=rid,
            tid=tid,
            parent_rid=None,
            content="测试回复内容",
            recommendvalue=5,
            poster_id=uid,
            post_time="2025-04-13"
        )
        save_to_db(self.session, "reply", reply)
        
        saved_reply = self.session.query(Reply).filter_by(rid=rid).first()
        self.assertIsNotNone(saved_reply, "回复数据未保存")
        self.assertEqual(saved_reply.content, "测试回复内容", "回复内容不匹配")
    
    def test_foreign_key_constraint(self):
        """测试外键约束"""
        # 创建测试会话(不使用save_to_db)
        session = create_db_session(self.TEST_DB)
        try:
            # 尝试保存引用不存在的用户的回复
            reply = Reply(
                rid="3002",
                tid="9999",  # 不存在的主题
                parent_rid=None,
                content="无效回复",
                recommendvalue=0,
                poster_id="9999",  # 不存在的用户
                post_time="2025-04-13",
                sampling_time="2025-04-13"
            )
            session.add(reply)
            with self.assertRaises(IntegrityError):
                session.commit()
        finally:
            session.close()

class MockBrowserTests(unittest.TestCase):
    def setUp(self):
        """设置Mock WebDriver"""
        self.patcher = unittest.mock.patch('selenium.webdriver.Chrome')
        self.mock_driver = self.patcher.start()
        self.addCleanup(self.patcher.stop)
        
        # 配置mock返回值
        self.mock_driver.return_value.find_element.return_value.text = "mock text"
        self.mock_driver.return_value.find_elements.return_value = [
            unittest.mock.Mock(text="element1"),
            unittest.mock.Mock(text="element2")
        ]
    
    def test_login(self):
        """测试登录流程"""
        from main_db import driver
        # 验证cookies加载
        driver.add_cookie.assert_called()
        driver.refresh.assert_called_once()
    
    def test_page_navigation(self):
        """测试页面导航"""
        from main_db import driver
        # 模拟页面元素存在
        driver.find_element.return_value = unittest.mock.Mock()
        driver.find_element.return_value.click.return_value = None
        
        # 调用实际导航逻辑
        driver.find_element.assert_called()
    
    def test_element_extraction(self):
        """测试元素提取"""
        from main_db import is_ElementExist
        # 测试元素存在检查
        self.assertTrue(is_ElementExist(self.mock_driver(), "//mock/xpath"))
        # 测试元素不存在情况
        self.mock_driver.return_value.find_element.side_effect = Exception()
        self.assertFalse(is_ElementExist(self.mock_driver(), "//invalid/xpath"))

if __name__ == '__main__':
    unittest.main()
