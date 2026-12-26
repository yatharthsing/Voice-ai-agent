-- Tomorrow's schedule by technician, including slots that stayed empty.
SELECT t.name AS technician, s.time_window, c.name AS customer,
       v.appliance, v.problem, v.landmark, f.status, f.reason
FROM technician_slots s
JOIN technicians t          ON t.id = s.technician_id
LEFT JOIN final_schedule f  ON f.slot_id = s.id
LEFT JOIN visits v          ON v.id = f.visit_id
LEFT JOIN customers c       ON c.id = v.customer_id
WHERE s.slot_date = %s
ORDER BY t.name, s.time_window;
