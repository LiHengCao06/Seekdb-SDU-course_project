-- 仅供独立测试库演示。单连接顺序执行，遇错立即回滚。业务检查与提交见 loan_adapter.py。
START TRANSACTION;
INSERT INTO users(username,password_hash,role) VALUES(UUID(),'!','READER');
SET @rid=LAST_INSERT_ID();
INSERT INTO readers(user_id,display_name) VALUES(@rid,'事务演示');
INSERT INTO categories(name) VALUES(UUID());
SET @cat=LAST_INSERT_ID();
INSERT INTO books(title,category_id,summary,total_copies,available_copies)
VALUES('事务演示',@cat,'最后一册',1,1);
SET @bid=LAST_INSERT_ID();
SELECT user_id,eligible,max_loans FROM readers WHERE user_id=@rid FOR UPDATE;
SELECT id,available_copies FROM books WHERE id=@bid FOR UPDATE;
UPDATE books SET available_copies=available_copies-1 WHERE id=@bid AND available_copies>0;
-- 应影响一行，否则回滚
INSERT INTO loans(reader_id,book_id,operator_id,request_id,borrowed_at,due_at)
VALUES(@rid,@bid,@rid,UUID(),UTC_TIMESTAMP(),UTC_TIMESTAMP()+INTERVAL 30 DAY);
SET @lid=LAST_INSERT_ID();
SELECT b.available_copies,l.state FROM books b JOIN loans l ON b.id=l.book_id WHERE l.id=@lid;
UPDATE loans SET state='RETURNED',active_marker=NULL,closed_at=UTC_TIMESTAMP(6)
WHERE id=@lid AND state='ACTIVE';
-- 应影响一行，否则回滚
UPDATE books SET available_copies=available_copies+1 WHERE id=@bid AND available_copies<total_copies;
SELECT b.available_copies,l.state FROM books b JOIN loans l ON b.id=l.book_id WHERE l.id=@lid;
ROLLBACK;
SELECT COUNT(*) AS remaining FROM loans WHERE id=@lid;
