-- Mock data only. {day1} = tomorrow, {day2} = the day after.
INSERT INTO customers (id, name, phone) VALUES
 (1,'Asha Verma','+910000000001'),   (2,'Rohit Gupta','+910000000002'),
 (3,'Meena Iyer','+910000000003'),   (4,'Imran Khan','+910000000004'),
 (5,'Sunita Rao','+910000000005'),   (6,'Vikram Singh','+910000000006'),
 (7,'Pooja Nair','+910000000007'),   (8,'Arjun Mehta','+910000000008'),
 (9,'Kavita Joshi','+910000000009'), (10,'Suresh Patil','+910000000010'),
 (11,'Neha Kapoor','+910000000011'), (12,'Farhan Ali','+910000000012'),
 (13,'Lakshmi Menon','+910000000013'),(14,'Deepak Yadav','+910000000014');

INSERT INTO technicians VALUES
 (1,'Ravi',  '{{AC,refrigerator}}'),
 (2,'Salim', '{{washing machine,microwave}}'),
 (3,'Priya', '{{AC,refrigerator,washing machine,microwave}}');

-- Tomorrow: Ravi 4 + Salim 3 + Priya 3 = 10 slots, exactly the 10 booked visits.
INSERT INTO technician_slots (technician_id, slot_date, time_window) VALUES
 (1,'{day1}','10:00-12:00'),(1,'{day1}','12:00-14:00'),(1,'{day1}','14:00-16:00'),(1,'{day1}','16:00-18:00'),
 (2,'{day1}','10:00-12:00'),(2,'{day1}','12:00-14:00'),(2,'{day1}','14:00-16:00'),
 (3,'{day1}','12:00-14:00'),(3,'{day1}','14:00-16:00'),(3,'{day1}','16:00-18:00'),
 -- The day after: empty, so visits can be moved there.
 (1,'{day2}','10:00-12:00'),(1,'{day2}','14:00-16:00'),
 (2,'{day2}','10:00-12:00'),(2,'{day2}','16:00-18:00'),
 (3,'{day2}','12:00-14:00'),(3,'{day2}','16:00-18:00');

-- Slot ids are 1..10 in the order above, so visit N sits in slot N.
INSERT INTO visits (id, customer_id, appliance, slot_id) VALUES
 (1,1,'AC',1),(2,2,'refrigerator',2),(3,3,'AC',3),(4,4,'refrigerator',4),
 (5,5,'washing machine',5),(6,6,'microwave',6),(7,7,'washing machine',7),
 (8,8,'AC',8),(9,9,'microwave',9),(10,10,'washing machine',10);

INSERT INTO waiting_list (id, customer_id, appliance, problem, priority, available_windows, waiting_since) VALUES
 (1,11,'refrigerator','Not cooling, food is spoiling',1,'{{10:00-12:00,12:00-14:00,14:00-16:00,16:00-18:00}}','{day1} 09:00+05:30'::timestamptz - interval '2 days'),
 (2,12,'AC','Water leaking from indoor unit',2,'{{10:00-12:00,14:00-16:00}}','{day1} 09:00+05:30'::timestamptz - interval '4 days'),
 (3,13,'washing machine','Drum does not spin',2,'{{12:00-14:00,14:00-16:00}}','{day1} 09:00+05:30'::timestamptz - interval '3 days'),
 (4,14,'microwave','Turns on but does not heat',2,'{{16:00-18:00}}','{day1} 09:00+05:30'::timestamptz - interval '1 day');
