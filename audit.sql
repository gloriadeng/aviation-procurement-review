PRAGMA foreign_keys=ON;
CREATE TABLE project(pid TEXT PRIMARY KEY, buyer TEXT, published TEXT, url TEXT, ceiling INTEGER, tax TEXT, rule TEXT);
CREATE TABLE item(pid TEXT REFERENCES project(pid), seq INTEGER, name TEXT, pn TEXT,
 qty INTEGER, cap INTEGER, amount INTEGER, PRIMARY KEY(pid,pn), UNIQUE(pid,seq),
 CHECK(qty*cap=amount));
-- 金额均为分。按名称保留首次出现的行，复现错误去重造成的遗漏。
CREATE VIEW collisions AS
WITH ranked AS (
 SELECT *, ROW_NUMBER() OVER(PARTITION BY pid,name ORDER BY seq) AS pos FROM item
)
SELECT pid,name,COUNT(*) AS variants,GROUP_CONCAT(pn, ' / ') AS parts,
 SUM(amount) AS combined,SUM(CASE WHEN pos>1 THEN amount ELSE 0 END) AS omitted
FROM ranked GROUP BY pid,name HAVING COUNT(*)>1;

CREATE VIEW evidence AS
SELECT i.pid,p.buyer,i.seq,i.pn,i.name,i.qty,i.cap,i.amount,
       p.published,p.url,ROUND(i.amount*100.0/p.ceiling,2) AS share_pct
FROM item i JOIN project p ON i.pid=p.pid;


CREATE TABLE tools(pid TEXT REFERENCES project(pid), seq INTEGER,name TEXT,unit TEXT,
 qty INTEGER,cap INTEGER,amount INTEGER, PRIMARY KEY(pid,seq),CHECK(qty*cap=amount));
CREATE VIEW detail AS
SELECT p.pid,p.buyer,p.tax,p.rule,i.seq,i.name,i.pn,NULL AS unit,i.qty,i.cap,i.amount,p.url
FROM item i JOIN project p USING(pid)
UNION ALL
SELECT p.pid,p.buyer,p.tax,p.rule,t.seq,t.name,NULL,t.unit,t.qty,t.cap,t.amount,p.url
FROM tools t JOIN project p USING(pid);
CREATE VIEW reconciliation AS
SELECT d.pid,d.tax,COUNT(*) AS n,SUM(d.amount) AS total,p.ceiling,
       SUM(d.amount)-p.ceiling AS difference
FROM detail d JOIN project p USING(pid) GROUP BY d.pid,d.tax;
