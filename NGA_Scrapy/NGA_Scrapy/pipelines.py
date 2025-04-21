# pipelines.py
from sqlalchemy.exc import SQLAlchemyError
from .models import User, Topic, Reply
from .utils.db_utils import create_db_session
from .items import UserItem,TopicItem,ReplyItem

class NgaPipeline:
    def __init__(self):
        self.session = None

    def open_spider(self, spider):
        self.session = create_db_session()

    def close_spider(self, spider):
        if self.session:
            try:
                self.session.close()
            except Exception as e:
                spider.logger.error(f"Error closing session: {e}")

    def process_item(self, item, spider):
        try:
            if isinstance(item, UserItem):
                self._process_user(item)
            elif isinstance(item, TopicItem):
                self._process_topic(item)
            elif isinstance(item, ReplyItem):
                self._process_reply(item)
            self.session.commit()
        except SQLAlchemyError as e:
            self.session.rollback()
            spider.logger.error(f"Database error: {e}")
        return item

    def _process_user(self, item):
        user = User(
            uid=item['uid'],
            user_group=item.get('user_group', '匿名用户'),
            reg_date=item.get('reg_date'),
            prestige=item.get('prestige'),
            history_re_num=item.get('history_re_num')
        )
        self.session.merge(user)

    def _process_topic(self, item):
        topic = Topic(
            tid=item['tid'],
            title=item['title'],
            poster_id=item['poster_id'],
            post_time=item['post_time'],
            re_num=item['re_num'],
            sampling_time=item['sampling_time'],
            last_reply_date=item.get('last_reply_date'),
            partition=item.get('partition')
        )
        self.session.merge(topic)

    def _process_reply(self, item):
        reply = Reply(
            rid=item['rid'],
            tid=item['tid'],
            parent_rid=item.get('parent_rid'),
            content=item['content'],
            recommendvalue=item.get('recommendvalue', '0'),
            poster_id=item['poster_id'],
            post_time=item['post_time'],
            sampling_time=item['sampling_time']
        )
        self.session.merge(reply)
