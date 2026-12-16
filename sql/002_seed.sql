-- 仅在新建的演示/测试库执行一次。固定 ID 避免重跑后悄悄重复。
-- 若重复执行，第一条 INSERT 报唯一键冲突。初始化器必须在首个错误停止并回滚。
START TRANSACTION;
INSERT INTO users (id,username,password_hash,role,enabled) VALUES
  (1001,'fixture_lin','DISABLED','READER',FALSE),
  (1002,'fixture_zhou','DISABLED','READER',FALSE);
INSERT INTO readers (user_id,display_name) VALUES (1001,'林同学'),(1002,'周同学');
INSERT INTO categories (id,name) VALUES (101,'计算机'),(102,'文学'),(103,'艺术');
INSERT INTO authors (id,name) VALUES (201,'顾青'),(202,'许文');
INSERT INTO books (id,isbn,title,category_id,summary,total_copies,available_copies) VALUES
  (301,'9787300000008','数据库入门',101,'关系模型与事务',2,1),
  (302,NULL,'山间来信',102,'短篇书信集',1,0),
  (303,NULL,'色彩练习',103,'绘画基础',1,1);
INSERT INTO book_authors (book_id,author_id,author_order) VALUES (301,201,1),(301,202,2),(302,202,1);
INSERT INTO loans (id,reader_id,book_id,operator_id,borrowed_at,due_at,closed_at,state,request_id,active_marker) VALUES
  (401,1001,301,1001,'2025-12-01 09:00:00','2025-12-15 09:00:00',NULL,'ACTIVE','fixture-401',1),
  (402,1002,302,1002,'2025-12-03 09:00:00','2026-01-01 00:00:00',NULL,'ACTIVE','fixture-402',1),
  (403,1001,301,1001,'2025-11-01 09:00:00','2025-11-15 09:00:00','2025-11-08 09:00:00','RETURNED','fixture-403',NULL);
COMMIT;
