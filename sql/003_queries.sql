-- 固定以 2026-01-01 00:00:00 UTC 回放 002 的样例。
-- 书目及作者，共四行，301 两名作者，303 无作者。
SELECT b.id,b.title,c.name AS category,a.name AS author
FROM books b JOIN categories c ON c.id=b.category_id
LEFT JOIN book_authors ba ON ba.book_id=b.id LEFT JOIN authors a ON a.id=ba.author_id
ORDER BY b.id,ba.author_order;

-- 借阅明细，按 id 返回 401、402、403。
SELECT l.id,r.display_name,b.title,l.state,l.due_at
FROM loans l JOIN readers r ON r.user_id=l.reader_id JOIN books b ON b.id=l.book_id
ORDER BY l.id;

-- 热门图书，301 两次、302 一次。
SELECT b.id,b.title,COUNT(*) AS loan_count
FROM loans l JOIN books b ON b.id=l.book_id
GROUP BY b.id,b.title ORDER BY loan_count DESC,b.id;

-- 分类借阅，101 两次、102 一次、103 零次。
SELECT c.id,c.name,COUNT(l.id) AS loan_count
FROM categories c LEFT JOIN books b ON b.category_id=c.id LEFT JOIN loans l ON l.book_id=b.id
GROUP BY c.id,c.name ORDER BY c.id;

-- 逾期按读者统计，只有 1001 一笔。到期恰好等于统计时刻的 402 仍未逾期。
SELECT r.user_id,r.display_name,COUNT(*) AS overdue_count
FROM loans l JOIN readers r ON r.user_id=l.reader_id
WHERE l.state='ACTIVE' AND l.due_at < '2026-01-01 00:00:00'
GROUP BY r.user_id,r.display_name ORDER BY overdue_count DESC,r.user_id;

EXPLAIN SELECT id,due_at FROM loans
WHERE state='ACTIVE' AND due_at < '2026-01-01 00:00:00';

-- 作者 CRUD，操作仅针对本事务新增的行。预期更新一行，查询“演示作者（已修改）”，删除一行。
START TRANSACTION;
INSERT INTO authors (name) VALUES ('演示作者');
SET @demo_author_id = LAST_INSERT_ID();
UPDATE authors SET name='演示作者（已修改）' WHERE id=@demo_author_id;
SELECT name FROM authors WHERE id=@demo_author_id;
DELETE FROM authors WHERE id=@demo_author_id;
ROLLBACK;
