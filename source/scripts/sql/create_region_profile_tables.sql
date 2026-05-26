-- Region profile tables for "3 重点应用场景".
-- Safety: creates only new region_profile_* tables. No DROP/ALTER/DELETE on existing resset_* tables.

CREATE TABLE IF NOT EXISTS region_profile_province (
    province VARCHAR(50) PRIMARY KEY COMMENT '省名,如陕西省',
    province_short VARCHAR(10) COMMENT '简称,如陕',
    economic_tier VARCHAR(30) COMMENT '经济梯队 沿海/中部内陆/西部等',
    character_tags JSON COMMENT '特色标签数组',
    pillar_industries JSON COMMENT '支柱产业数组',
    economic_highlights TEXT COMMENT '经济亮点 300-500字',
    uav_enablement TEXT COMMENT '无人机赋能点 200-400字',
    uav_focus_scenes JSON COMMENT '重点应用场景数组',
    leading_cities JSON COMMENT '领先城市数组',
    top_enterprise_hints JSON COMMENT '代表企业提示',
    policy_context TEXT COMMENT '省级政策语境',
    sources JSON COMMENT '资料源 URL 数组',
    confidence ENUM('high','medium','low') DEFAULT 'medium',
    extracted_at DATE,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='省级无人机产业特色画像';

CREATE TABLE IF NOT EXISTS region_profile_city (
    province VARCHAR(50),
    city VARCHAR(50),
    city_type VARCHAR(20) COMMENT '副省级市/地级市/直辖市',
    character_tags JSON,
    pillar_industries JSON,
    uav_enablement TEXT,
    uav_focus_scenes JSON,
    special_zones JSON COMMENT '特色园区/经开区',
    sources JSON,
    confidence ENUM('high','medium','low') DEFAULT 'medium',
    extracted_at DATE,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (province, city),
    INDEX idx_province (province)
) DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='市级无人机产业特色画像';
