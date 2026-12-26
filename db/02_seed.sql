-- Entirely fictional people and data.
INSERT INTO employees VALUES
 ('E101','Kavya Menon','People','HR Manager',NULL,'hr','kavya.menon@meridianworks.example','+91 98100 00101','Delhi','2020-04-06'),
 ('E102','Rohan Iyer','Engineering','Software Engineer','E104','employee','rohan.iyer@meridianworks.example','+91 98100 00102','Bengaluru','2023-07-10'),
 ('E103','Sana Qureshi','IT','IT Administrator','E101','it','sana.qureshi@meridianworks.example','+91 98100 00103','Delhi','2021-09-01'),
 ('E104','Arjun Bhat','Engineering','Engineering Manager',NULL,'employee','arjun.bhat@meridianworks.example','+91 98100 00104','Bengaluru','2019-01-21'),
 ('E105','Meera Joshi','Finance','Accountant','E101','employee','meera.joshi@meridianworks.example','+91 98100 00105','Delhi','2022-11-14');
INSERT INTO leave_balances VALUES
 ('E101','casual',12,4),('E101','sick',10,1),('E101','earned',18,6),
 ('E102','casual',12,7),('E102','sick',10,2),('E102','earned',18,9.5),
 ('E103','casual',12,3),('E103','sick',10,0),('E103','earned',18,11),
 ('E104','casual',12,10),('E104','sick',10,5),('E104','earned',18,2),
 ('E105','casual',12,1),('E105','sick',10,8),('E105','earned',18,14);
INSERT INTO leave_requests (employee_id,leave_type,start_date,end_date,status) VALUES
 ('E102','earned','2027-01-18','2027-01-20','pending'),
 ('E102','casual','2026-11-09','2026-11-10','approved'),
 ('E105','sick','2026-12-02','2026-12-03','approved');
INSERT INTO assets VALUES
 ('LT-2041','E102','laptop','ThinkPad T14 Gen 4','2023-07-10','2026-07-09'),
 ('MN-0877','E102','monitor','Dell P2723QE','2024-02-05','2027-02-04'),
 ('LT-2198','E104','laptop','MacBook Pro 14 M3','2024-03-18','2027-03-17'),
 ('LT-1822','E105','laptop','ThinkPad E14 Gen 4','2022-11-14','2025-11-13');
INSERT INTO tickets (employee_id,category,priority,summary,status) VALUES
 ('E102','IT','low','Second monitor flickers when the dock is connected','open');
