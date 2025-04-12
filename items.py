class Topic(object):
    """NGA论坛帖子数据模型
    
    属性:
        tid (str): 帖子唯一ID
        title (str): 帖子标题
        poster_id (str): 发帖人用户ID
        poster_name (str): 发帖人昵称
        post_time (str): 发帖时间
        re_num (str): 回复数量
        sampling_time (str): 数据采集时间
    """
    def __init__(self, tid, title, poster_id, poster_name, post_time, re_num, sampling_time):
        """初始化帖子对象
        
        参数:
            tid: 帖子ID
            title: 帖子标题
            poster_id: 发帖人ID
            poster_name: 发帖人昵称
            post_time: 发帖时间
            re_num: 回复数量
            sampling_time: 数据采集时间
        """
        self.tid = tid  # 帖子唯一标识符
        self.title = title  # 帖子标题文本
        self.poster_id = poster_id  # 发帖人用户ID
        self.poster_name = poster_name  # 发帖人显示名称
        self.post_time = post_time  # 帖子发布时间
        self.re_num = re_num  # 帖子回复数量
        self.sampling_time = sampling_time  # 数据采集时间戳
