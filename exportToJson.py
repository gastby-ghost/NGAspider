import sqlite3
import json
import random

def get_sampled_posts_with_replies(db_path, sample_size=10):
    # 连接数据库
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # 1. 获取所有帖子并按re_num排序(转换为整数)
        cursor.execute("""
            SELECT tid, title, poster_id, post_time, re_num, partition
            FROM topic
            ORDER BY CAST(re_num AS INTEGER) DESC
        """)
        all_topics = cursor.fetchall()
        
        # 2. 均匀采样
        if len(all_topics) <= sample_size:
            sampled_topics = all_topics
        else:
            step = len(all_topics) // sample_size
            sampled_topics = all_topics[150::step][:sample_size]
        
        # 3. 获取每个采样帖子的回复
        result = []
        for topic in sampled_topics:
            tid = topic[0]
            cursor.execute("""
                SELECT rid, parent_rid, content, recommendvalue, poster_id, post_time
                FROM reply
                WHERE tid = ?
                ORDER BY post_time
            """, (tid,))
            replies = cursor.fetchall()
            
            # 构建帖子信息
            topic_dict = {
                "tid": tid,
                "title": topic[1],
                "poster_id": topic[2],
                "post_time": topic[3],
                "re_num": topic[4],
                "partition": topic[5],
                "replies": []
            }
            
            # 添加回复信息
            for reply in replies:
                reply_dict = {
                    "rid": reply[0],
                    "parent_rid": reply[1],
                    "content": reply[2],
                    "recommendvalue": reply[3],
                    "poster_id": reply[4],
                    "post_time": reply[5],
                    "is_reply": reply[1] is not None  # 标识是否为回复(而非直接回复主题)
                }
                topic_dict["replies"].append(reply_dict)
            
            result.append(topic_dict)
        
        return result
    
    finally:
        conn.close()


def list_all_tables(db_path):
    # 连接数据库
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 查询所有表名（type='table' 过滤非表对象）
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    
    # 关闭连接
    conn.close()
    
    # 返回表名列表（去掉元组格式）
    return [table[0] for table in tables]





# 使用示例
if __name__ == "__main__":
    db_path = "nga.db"  # 替换为你的SQLite数据库路径


    tables = list_all_tables(db_path)
    print("数据库中的所有表:", tables)

    sampled_data = get_sampled_posts_with_replies(db_path)
    # 保存为JSON文件
    with open("sampled_posts_with_replies.json", "w", encoding="utf-8") as f:
        json.dump(sampled_data, f, ensure_ascii=False, indent=2)
    
    print(f"已成功采样{len(sampled_data)}个帖子及其回复，并保存为JSON文件。")
