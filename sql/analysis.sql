-- BRANCHPULSE: SIMPLE POSTGRESQL ANALYTICS
-- Run schema.sql, load the sample data, then run each numbered query in pgAdmin.
-- Amounts are stored in paise; divide by 100 to display rupees.

-- 1. Show every branch.
SELECT * FROM branch ORDER BY branch_id;

-- 2. View the first 10 transactions.
SELECT transaction_id, day, channel, status, amount_paise / 100.0 AS amount_rupees
FROM bank_transaction ORDER BY day, transaction_id LIMIT 10;

-- 3. Total number of transactions.
SELECT COUNT(*) AS total_transactions FROM bank_transaction;

-- 4. Count transactions by status.
SELECT status, COUNT(*) AS total
FROM bank_transaction GROUP BY status ORDER BY total DESC;

-- 5. Count transactions by payment channel.
SELECT channel, COUNT(*) AS total
FROM bank_transaction GROUP BY channel ORDER BY total DESC;

-- 6. Successful transaction amount, in rupees.
SELECT ROUND(SUM(amount_paise) / 100.0, 2) AS successful_amount_rupees
FROM bank_transaction WHERE status = 'Success';

-- 7. Transactions above 10,000 rupees.
SELECT transaction_id, channel, amount_paise / 100.0 AS amount_rupees
FROM bank_transaction WHERE amount_paise > 1000000
ORDER BY amount_paise DESC LIMIT 20;

-- 8. Show transactions with their branch names (INNER JOIN).
SELECT t.transaction_id, b.name AS branch_name, t.channel, t.status
FROM bank_transaction t
JOIN branch b ON t.branch_id = b.branch_id
ORDER BY t.transaction_id LIMIT 20;

-- 9. Transaction count per branch (LEFT JOIN also shows empty branches).
SELECT b.name AS branch_name, COUNT(t.transaction_id) AS total_transactions
FROM branch b LEFT JOIN bank_transaction t ON b.branch_id = t.branch_id
GROUP BY b.branch_id, b.name ORDER BY total_transactions DESC;

-- 10. Failed transactions per branch.
SELECT b.name AS branch_name, COUNT(*) AS failed_transactions
FROM bank_transaction t JOIN branch b ON t.branch_id = b.branch_id
WHERE t.status = 'Failed'
GROUP BY b.branch_id, b.name ORDER BY failed_transactions DESC;

-- 11. Pending transactions by channel.
SELECT channel, COUNT(*) AS pending_transactions
FROM bank_transaction WHERE status = 'Pending'
GROUP BY channel ORDER BY pending_transactions DESC;

-- 12. Average processing time by channel (NULL values are ignored by AVG).
SELECT channel, ROUND(AVG(processing_seconds), 2) AS average_seconds
FROM bank_transaction GROUP BY channel ORDER BY average_seconds DESC;

-- 13. Daily transaction totals.
SELECT day, COUNT(*) AS total_transactions
FROM bank_transaction GROUP BY day ORDER BY day;

-- 14. Monthly transaction totals (October and November 2025 in sample).
SELECT TO_CHAR(day, 'YYYY-MM') AS month, COUNT(*) AS total_transactions
FROM bank_transaction GROUP BY TO_CHAR(day, 'YYYY-MM') ORDER BY month;

-- 15. Total successful amount by city.
SELECT b.city, ROUND(SUM(t.amount_paise) / 100.0, 2) AS successful_rupees
FROM bank_transaction t JOIN branch b ON t.branch_id = b.branch_id
WHERE t.status = 'Success'
GROUP BY b.city ORDER BY successful_rupees DESC;

-- 16. Branch-channel groups with at least 20 transactions (HAVING).
SELECT b.name AS branch_name, t.channel, COUNT(*) AS total
FROM bank_transaction t JOIN branch b ON t.branch_id = b.branch_id
GROUP BY b.branch_id, b.name, t.channel
HAVING COUNT(*) >= 20 ORDER BY total DESC;

-- 17. Failure percentage for each channel (CASE WHEN).
SELECT channel, COUNT(*) AS total,
       COUNT(*) FILTER (WHERE status = 'Failed') AS failed,
       ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'Failed') / NULLIF(COUNT(*), 0), 2) AS failure_percentage
FROM bank_transaction GROUP BY channel ORDER BY failure_percentage DESC;

-- 18. Find the five busiest transaction dates.
SELECT day, COUNT(*) AS total
FROM bank_transaction GROUP BY day ORDER BY total DESC, day LIMIT 5;
