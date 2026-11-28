// 校园集市（Campus Market）Neo4j 图数据库模式与索引定义
// 幂等脚本：重复执行不会报错，用于系统初始化阶段

// 1. 唯一性约束（保证业务主键全局唯一，对应完整性规则 R7）
CREATE CONSTRAINT student_no_unique IF NOT EXISTS
FOR (s:Student) REQUIRE s.studentNo IS UNIQUE;

CREATE CONSTRAINT student_id_unique IF NOT EXISTS
FOR (s:Student) REQUIRE s.id IS UNIQUE;

CREATE CONSTRAINT listing_id_unique IF NOT EXISTS
FOR (l:Listing) REQUIRE l.id IS UNIQUE;

CREATE CONSTRAINT category_code_unique IF NOT EXISTS
FOR (c:Category) REQUIRE c.code IS UNIQUE;

CREATE CONSTRAINT session_token_unique IF NOT EXISTS
FOR (sess:Session) REQUIRE sess.token IS UNIQUE;

// 2. 查询与建边索引（加速在架过滤、品类筛选与 CAN_GIVE 关系重建）
CREATE INDEX listing_status_idx IF NOT EXISTS
FOR (l:Listing) ON (l.status);

CREATE INDEX listing_offer_idx IF NOT EXISTS
FOR (l:Listing) ON (l.offerCategory);

CREATE INDEX listing_want_idx IF NOT EXISTS
FOR (l:Listing) ON (l.wantCategory);

CREATE INDEX listing_created_idx IF NOT EXISTS
FOR (l:Listing) ON (l.createdAt);
