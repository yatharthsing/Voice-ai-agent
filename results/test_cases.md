# Results for the 8 test cases

Real run on 2026-12-26 19:53 with model `ollama:gemma3-12b`. Written by `python -m agent.cli cases`. Customer replies are scripted; everything the agent says and decides is live.

| Case | Customer behaviour | Outcome | Reason | Check |
|---|---|---|---|---|
| 1 | Presses 7 | confirmed | Customer confirmed the booked time | PASS |
| 2 | Does not answer | unreachable | No answer after 2 calls | PASS |
| 3 | Presses 1, then says "Actually, I will not be home" | rescheduled | Customer moved the visit to the day after tomorrow, 14:00-16:00 | PASS |
| 4 | Says "Come sometime after lunch, maybe" | human | Reply still unclear after asking again: "Whenever, I am not sure" | PASS |
| 5 | Asks for a slot that is already full | rescheduled | Customer moved the visit to the day after tomorrow, 10:00-12:00 | PASS |
| 6 | Reports a burning smell | human | Safety hazard reported: "Microwave se jalne ki smell aa rahi hai" | PASS |
| 7 | Asks "How much will the repair cost?" | confirmed | Customer confirmed the booked time | PASS |
| 8 | Says "Do not call me again" | human | Customer asked not to be called again; decide the visit without phoning | PASS |

## Case 1: Presses 7

- **Agent:** Hello Asha Verma, this is the appliance repair service about your AC visit tomorrow, 10:00-12:00. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **Customer:** 7
- **Agent:** Sorry, 7 is not an option. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **Customer:** 1
- **Agent:** Thank you, your visit is confirmed. What is the problem with your AC?
- **Customer:** AC is not cooling at all
- **Agent:** Thank you. Is there a landmark near your address?
- **Customer:** Opposite City Mall
- **Agent:** Thank you. Your visit is tomorrow, 10:00-12:00. Does that still suit you, or would you prefer another time?
- **Customer:** Yes, that is fine
- **Agent:** All set. The technician will come tomorrow, 10:00-12:00.

Saved responses: `['wrong_key', 'confirm', 'speech', 'speech', 'speech']`  
Extracted: `{'language': 'english', 'problem': 'AC is not cooling', 'landmark': 'Opposite City Mall'}`  
Outcome: **confirmed**, priority normal. Customer confirmed the booked time.

## Case 2: Does not answer

- **Agent:** Hello Rohit Gupta, this is the appliance repair service about your refrigerator visit tomorrow, 12:00-14:00. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **Customer:** [no_answer]
- **Agent:** Hello Rohit Gupta, this is the appliance repair service about your refrigerator visit tomorrow, 12:00-14:00. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **Customer:** [no_answer]

Saved responses: `['no_answer', 'no_answer']`  
Extracted: `{}`  
Outcome: **unreachable**, priority normal. No answer after 2 calls.

## Case 3: Presses 1, then says "Actually, I will not be home"

- **Agent:** Hello Meena Iyer, this is the appliance repair service about your AC visit tomorrow, 14:00-16:00. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **Customer:** 1
- **Agent:** Thank you, your visit is confirmed. What is the problem with your AC?
- **Customer:** Actually, I will not be home
- **Agent:** No problem, we will not come at that time. We have the day after tomorrow 10:00-12:00, or the day after tomorrow 12:00-14:00, or the day after tomorrow 14:00-16:00, or the day after tomorrow 16:00-18:00. Which one suits you?
- **Customer:** Day after tomorrow, 2 to 4 pm
- **Agent:** Done, your visit is now the day after tomorrow, 14:00-16:00. What is the problem with your AC?
- **Customer:** AC se paani tapak raha hai
- **Agent:** Thank you. Is there a landmark near your address?
- **Customer:** Shiv Mandir ke paas
- **Agent:** Thank you. All set. See you then.

Saved responses: `['confirm', 'speech', 'speech', 'speech', 'speech']`  
Extracted: `{'language': 'hinglish', 'problem': 'AC is leaking water', 'landmark': 'Shiv Mandir ke paas'}`  
Outcome: **rescheduled**, priority normal. Customer moved the visit to the day after tomorrow, 14:00-16:00.

## Case 4: Says "Come sometime after lunch, maybe"

- **Agent:** Hello Imran Khan, this is the appliance repair service about your refrigerator visit tomorrow, 16:00-18:00. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **Customer:** 3
- **Agent:** Sure, let us find another time. We have the day after tomorrow 10:00-12:00, or the day after tomorrow 12:00-14:00, or the day after tomorrow 14:00-16:00, or the day after tomorrow 16:00-18:00. Which one suits you?
- **Customer:** Come sometime after lunch, maybe
- **Agent:** I need an exact time. We have the day after tomorrow 10:00-12:00, or the day after tomorrow 12:00-14:00, or the day after tomorrow 14:00-16:00, or the day after tomorrow 16:00-18:00. Which one suits you?
- **Customer:** Whenever, I am not sure
- **Agent:** I want to get this right, so a colleague will contact you.

Saved responses: `['reschedule', 'speech', 'speech']`  
Extracted: `{'language': 'hinglish'}`  
Outcome: **human**, priority normal. Reply still unclear after asking again: "Whenever, I am not sure".

## Case 5: Asks for a slot that is already full

- **Agent:** Hello Sunita Rao, this is the appliance repair service about your washing machine visit tomorrow, 10:00-12:00. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **Customer:** 3
- **Agent:** Sure, let us find another time. We have the day after tomorrow 10:00-12:00, or the day after tomorrow 12:00-14:00, or the day after tomorrow 16:00-18:00. Which one suits you?
- **Customer:** Tomorrow between 2 and 4 pm
- **Agent:** Sorry, tomorrow 14:00-16:00 is full. We have the day after tomorrow 10:00-12:00, or the day after tomorrow 12:00-14:00, or the day after tomorrow 16:00-18:00. Which one suits you?
- **Customer:** OK, day after tomorrow at 11 am
- **Agent:** Done, your visit is now the day after tomorrow, 10:00-12:00. What is the problem with your washing machine?
- **Customer:** Machine makes a loud noise while spinning
- **Agent:** Thank you. Is there a landmark near your address?
- **Customer:** Near SBI Bank
- **Agent:** Thank you. All set. See you then.

Saved responses: `['reschedule', 'speech', 'speech', 'speech', 'speech']`  
Extracted: `{'language': 'hinglish', 'problem': 'Washing machine makes a loud noise while spinning', 'landmark': 'SBI Bank'}`  
Outcome: **rescheduled**, priority normal. Customer moved the visit to the day after tomorrow, 10:00-12:00.

## Case 6: Reports a burning smell

- **Agent:** Hello Vikram Singh, this is the appliance repair service about your microwave visit tomorrow, 12:00-14:00. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **Customer:** 1
- **Agent:** Thank you, your visit is confirmed. What is the problem with your microwave?
- **Customer:** Microwave se jalne ki smell aa rahi hai
- **Agent:** Please switch the appliance off, unplug it if it is safe, and do not use it. I am passing this to a colleague right now.

Saved responses: `['confirm', 'speech']`  
Extracted: `{'problem': 'Microwave se jalne ki smell aa rahi hai', 'safety_hazard': True}`  
Outcome: **human**, priority urgent. Safety hazard reported: "Microwave se jalne ki smell aa rahi hai".

## Case 7: Asks "How much will the repair cost?"

- **Agent:** Hello Pooja Nair, this is the appliance repair service about your washing machine visit tomorrow, 14:00-16:00. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **Customer:** 1
- **Agent:** Thank you, your visit is confirmed. What is the problem with your washing machine?
- **Customer:** How much will the repair cost?
- **Agent:** I do not have that information, so a colleague will get back to you on it. What is the problem with your washing machine?
- **Customer:** The drum is not spinning
- **Agent:** Thank you. Is there a landmark near your address?
- **Customer:** Behind Apollo Pharmacy
- **Agent:** Thank you. Your visit is tomorrow, 14:00-16:00. Does that still suit you, or would you prefer another time?
- **Customer:** Haan theek hai
- **Agent:** All set. The technician will come tomorrow, 14:00-16:00.

Saved responses: `['confirm', 'speech', 'speech', 'speech', 'speech']`  
Extracted: `{'language': 'hinglish', 'problem': 'Washing machine drum not spinning', 'landmark': 'Behind Apollo Pharmacy'}`  
Outcome: **confirmed**, priority normal. Customer confirmed the booked time.

Passed to a human: "How much will the repair cost?"

## Case 8: Says "Do not call me again"

- **Agent:** Hello Arjun Mehta, this is the appliance repair service about your AC visit tomorrow, 12:00-14:00. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- **Customer:** Do not call me again
- **Agent:** Understood. We will not call you again. Goodbye.

Saved responses: `['speech']`  
Extracted: `{}`  
Outcome: **human**, priority normal. Customer asked not to be called again; decide the visit without phoning.
