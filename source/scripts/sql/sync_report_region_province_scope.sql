-- Project report region-province scope.
-- Source: user-provided image scope, synchronized on 2026-06-24.
-- Safety: creates/updates only ylt_report_region_province_scope.

CREATE TABLE IF NOT EXISTS ylt_report_region_province_scope (
    region_name VARCHAR(32) NOT NULL COMMENT '报告区域/大区名称',
    province_name VARCHAR(32) NOT NULL COMMENT '图片口径省份显示名',
    province_full_name VARCHAR(32) NOT NULL COMMENT '后端/行政标准省份名',
    region_sort SMALLINT NOT NULL,
    province_sort SMALLINT NOT NULL,
    is_mainland TINYINT(1) NOT NULL DEFAULT 1 COMMENT '1=大陆31省级单位,0=港澳台',
    source_note VARCHAR(128) NOT NULL DEFAULT 'user image scope 2026-06-24',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (region_name, province_name),
    UNIQUE KEY uk_report_region_province_full (province_full_name)
) DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='人才需求报告区域-省份口径表';

DELETE FROM ylt_report_region_province_scope;

INSERT INTO ylt_report_region_province_scope
(region_name, province_name, province_full_name, region_sort, province_sort, is_mainland)
VALUES
('华北', '河北', '河北省', 1, 1, 1),
('华北', '山西', '山西省', 1, 2, 1),
('华北', '山东', '山东省', 1, 3, 1),
('华北', '内蒙古', '内蒙古自治区', 1, 4, 1),
('华北', '北京', '北京市', 1, 5, 1),
('华北', '天津', '天津市', 1, 6, 1),
('东北', '黑龙江', '黑龙江省', 2, 1, 1),
('东北', '吉林', '吉林省', 2, 2, 1),
('东北', '辽宁', '辽宁省', 2, 3, 1),
('华东', '安徽', '安徽省', 3, 1, 1),
('华东', '江苏', '江苏省', 3, 2, 1),
('华东', '浙江', '浙江省', 3, 3, 1),
('华东', '上海', '上海市', 3, 4, 1),
('华中', '河南', '河南省', 4, 1, 1),
('华中', '湖北', '湖北省', 4, 2, 1),
('华中', '湖南', '湖南省', 4, 3, 1),
('华中', '江西', '江西省', 4, 4, 1),
('华南', '福建', '福建省', 5, 1, 1),
('华南', '广东', '广东省', 5, 2, 1),
('华南', '广西', '广西壮族自治区', 5, 3, 1),
('华南', '海南', '海南省', 5, 4, 1),
('西南', '云南', '云南省', 6, 1, 1),
('西南', '贵州', '贵州省', 6, 2, 1),
('西南', '四川', '四川省', 6, 3, 1),
('西南', '西藏', '西藏自治区', 6, 4, 1),
('西南', '重庆', '重庆市', 6, 5, 1),
('西北', '陕西', '陕西省', 7, 1, 1),
('西北', '甘肃', '甘肃省', 7, 2, 1),
('西北', '青海', '青海省', 7, 3, 1),
('西北', '宁夏', '宁夏回族自治区', 7, 4, 1),
('西北', '新疆', '新疆维吾尔自治区', 7, 5, 1),
('中国港澳台', '中国台湾', '台湾省', 8, 1, 0),
('中国港澳台', '中国香港', '香港特别行政区', 8, 2, 0),
('中国港澳台', '中国澳门', '澳门特别行政区', 8, 3, 0)
ON DUPLICATE KEY UPDATE
    region_name = VALUES(region_name),
    province_name = VALUES(province_name),
    region_sort = VALUES(region_sort),
    province_sort = VALUES(province_sort),
    is_mainland = VALUES(is_mainland),
    source_note = VALUES(source_note);
