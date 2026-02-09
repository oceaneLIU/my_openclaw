-- 任务传输助手数据库初始化脚本

-- 用户表
CREATE TABLE IF NOT EXISTS users (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    openid VARCHAR(64) NOT NULL UNIQUE COMMENT '微信用户OpenID',
    unionid VARCHAR(64) DEFAULT NULL COMMENT '微信UnionID',
    nickname VARCHAR(128) DEFAULT NULL COMMENT '用户昵称',
    avatar_url VARCHAR(512) DEFAULT NULL COMMENT '头像URL',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    last_active_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '最后活跃时间',
    status TINYINT DEFAULT 1 COMMENT '状态: 1=正常, 0=禁用',
    INDEX idx_openid (openid),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 任务表
CREATE TABLE IF NOT EXISTS tasks (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    task_id VARCHAR(64) NOT NULL UNIQUE COMMENT '任务UUID',
    user_id BIGINT NOT NULL COMMENT '用户ID',
    task_type VARCHAR(32) NOT NULL COMMENT '任务类型: chat/pdf_split/text_generate等',
    status VARCHAR(16) DEFAULT 'pending' COMMENT '状态: pending/processing/completed/failed',
    input_data JSON COMMENT '任务输入数据',
    output_data JSON COMMENT '任务输出数据',
    error_message TEXT DEFAULT NULL COMMENT '错误信息',
    llm_provider VARCHAR(32) DEFAULT NULL COMMENT '使用的LLM提供商',
    llm_model VARCHAR(64) DEFAULT NULL COMMENT '使用的模型名称',
    tokens_used INT DEFAULT 0 COMMENT '消耗的token数',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    started_at TIMESTAMP DEFAULT NULL COMMENT '开始处理时间',
    completed_at TIMESTAMP DEFAULT NULL COMMENT '完成时间',
    INDEX idx_task_id (task_id),
    INDEX idx_user_id (user_id),
    INDEX idx_status (status),
    INDEX idx_created_at (created_at),
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 消息记录表
CREATE TABLE IF NOT EXISTS messages (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    msg_id VARCHAR(64) NOT NULL UNIQUE COMMENT '微信消息ID',
    user_id BIGINT NOT NULL COMMENT '用户ID',
    msg_type VARCHAR(16) NOT NULL COMMENT '消息类型: text/image/voice/file等',
    content TEXT COMMENT '消息内容',
    media_id VARCHAR(128) DEFAULT NULL COMMENT '媒体文件ID',
    direction TINYINT DEFAULT 1 COMMENT '方向: 1=用户发送, 2=系统回复',
    task_id BIGINT DEFAULT NULL COMMENT '关联的任务ID',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_msg_id (msg_id),
    INDEX idx_user_id (user_id),
    INDEX idx_created_at (created_at),
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 文件记录表
CREATE TABLE IF NOT EXISTS files (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    file_id VARCHAR(64) NOT NULL UNIQUE COMMENT '文件UUID',
    user_id BIGINT NOT NULL COMMENT '用户ID',
    task_id BIGINT DEFAULT NULL COMMENT '关联的任务ID',
    original_name VARCHAR(256) NOT NULL COMMENT '原始文件名',
    file_type VARCHAR(32) NOT NULL COMMENT '文件类型',
    file_size BIGINT NOT NULL COMMENT '文件大小(bytes)',
    oss_key VARCHAR(512) NOT NULL COMMENT 'OSS存储路径',
    oss_url VARCHAR(1024) DEFAULT NULL COMMENT 'OSS访问URL',
    status TINYINT DEFAULT 1 COMMENT '状态: 1=有效, 0=已删除',
    expires_at TIMESTAMP DEFAULT NULL COMMENT '过期时间',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_file_id (file_id),
    INDEX idx_user_id (user_id),
    INDEX idx_task_id (task_id),
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 用户配置表
CREATE TABLE IF NOT EXISTS user_settings (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id BIGINT NOT NULL UNIQUE COMMENT '用户ID',
    preferred_llm VARCHAR(32) DEFAULT 'minimax' COMMENT '偏好的LLM提供商',
    language VARCHAR(8) DEFAULT 'zh-CN' COMMENT '语言偏好',
    daily_quota INT DEFAULT 100 COMMENT '每日任务配额',
    quota_used_today INT DEFAULT 0 COMMENT '今日已用配额',
    quota_reset_at DATE DEFAULT NULL COMMENT '配额重置日期',
    settings JSON DEFAULT NULL COMMENT '其他设置',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- 用户记忆相关表（渐进式学习）
-- ============================================

-- 用户画像/偏好表
CREATE TABLE IF NOT EXISTS user_profiles (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id BIGINT NOT NULL UNIQUE COMMENT '用户ID',
    openid VARCHAR(64) NOT NULL COMMENT '微信OpenID',
    
    -- 表达偏好
    writing_style VARCHAR(32) DEFAULT '适中' COMMENT '写作风格：简洁/详细/幽默',
    formality VARCHAR(32) DEFAULT '适中' COMMENT '正式程度：正式/随意/适中',
    emoji_usage VARCHAR(32) DEFAULT '偶尔' COMMENT 'emoji使用：常用/偶尔/不用',
    response_length VARCHAR(32) DEFAULT '适中' COMMENT '回复长度偏好',
    
    -- 任务统计
    task_stats JSON DEFAULT NULL COMMENT '任务类型统计',
    
    -- 交互数据
    interaction_count INT DEFAULT 0 COMMENT '总交互次数',
    common_phrases JSON DEFAULT NULL COMMENT '用户常用表达',
    
    -- 自我介绍（用户主动提供）
    self_introduction TEXT DEFAULT NULL COMMENT '用户自我介绍',
    occupation VARCHAR(64) DEFAULT NULL COMMENT '职业',
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    INDEX idx_openid (openid),
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 联系人图谱表
CREATE TABLE IF NOT EXISTS user_contacts (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id BIGINT NOT NULL COMMENT '用户ID',
    
    -- 联系人信息
    contact_name VARCHAR(64) NOT NULL COMMENT '联系人称呼',
    relationship VARCHAR(32) DEFAULT '未知' COMMENT '关系类型',
    traits JSON DEFAULT NULL COMMENT '特征标签',
    interests JSON DEFAULT NULL COMMENT '兴趣爱好',
    communication_style VARCHAR(64) DEFAULT NULL COMMENT '沟通风格偏好',
    important_dates JSON DEFAULT NULL COMMENT '重要日期',
    notes JSON DEFAULT NULL COMMENT '备注',
    
    -- 统计
    mention_count INT DEFAULT 1 COMMENT '提及次数',
    first_mentioned TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '首次提及',
    last_mentioned TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '最后提及',
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    UNIQUE KEY uk_user_contact (user_id, contact_name),
    INDEX idx_user_id (user_id),
    INDEX idx_relationship (relationship),
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 对话摘要表（用于长期记忆）
CREATE TABLE IF NOT EXISTS conversation_summaries (
    id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id BIGINT NOT NULL COMMENT '用户ID',
    
    conversation_date DATE NOT NULL COMMENT '对话日期',
    topic VARCHAR(64) DEFAULT NULL COMMENT '对话主题',
    key_points JSON DEFAULT NULL COMMENT '关键点',
    mentioned_contacts JSON DEFAULT NULL COMMENT '提到的联系人',
    user_feedback VARCHAR(32) DEFAULT NULL COMMENT '用户反馈',
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_user_id (user_id),
    INDEX idx_date (conversation_date),
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
