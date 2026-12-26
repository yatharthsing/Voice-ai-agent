# One full campaign run

Real output of a run with the small local model `gemma3-4b` (Gemma 3 4B in Ollama). Customers follow `data/campaign_script.json`. All people are made up.

```
python -m agent.cli campaign
python -m agent.cli review 4=release 6=keep
python -m agent.cli show
```

Visits 2 and 10 were cancelled, 3 moved to the next day, 7 did not answer, and a person released 4. That freed five slots, and the four waiting customers took four of them.

## Schedule by technician (`agent/db/schedule_query.sql`)

```
Schedule for 2026-12-28                                                                
┏━━━━━━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Technician ┃ Window      ┃ Customer      ┃ Appliance       ┃ Status    ┃ Reason                                                                    ┃
┡━━━━━━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ Priya      │ 12:00-14:00 │ Arjun Mehta   │ AC              │ confirmed │ Customer confirmed the booked time                                        │
├────────────┼─────────────┼───────────────┼─────────────────┼───────────┼───────────────────────────────────────────────────────────────────────────┤
│ Priya      │ 14:00-16:00 │ Kavita Joshi  │ microwave       │ confirmed │ Customer confirmed the booked time; human to answer: "How much will the   │
│            │             │               │                 │           │ repair cost?"                                                             │
├────────────┼─────────────┼───────────────┼─────────────────┼───────────┼───────────────────────────────────────────────────────────────────────────┤
│ Priya      │ 16:00-18:00 │ Deepak Yadav  │ microwave       │ tentative │ From waiting list (waiting longest among those who fit): Priya repairs    │
│            │             │               │                 │           │ microwave and Deepak Yadav is free 16:00-18:00; still needs a             │
│            │             │               │                 │           │ confirmation call                                                         │
├────────────┼─────────────┼───────────────┼─────────────────┼───────────┼───────────────────────────────────────────────────────────────────────────┤
│ Ravi       │ 10:00-12:00 │ Asha Verma    │ AC              │ confirmed │ Customer confirmed the booked time                                        │
├────────────┼─────────────┼───────────────┼─────────────────┼───────────┼───────────────────────────────────────────────────────────────────────────┤
│ Ravi       │ 12:00-14:00 │ Neha Kapoor   │ refrigerator    │ tentative │ From waiting list (high priority): Ravi repairs refrigerator and Neha     │
│            │             │               │                 │           │ Kapoor is free 12:00-14:00; still needs a confirmation call               │
├────────────┼─────────────┼───────────────┼─────────────────┼───────────┼───────────────────────────────────────────────────────────────────────────┤
│ Ravi       │ 14:00-16:00 │ Farhan Ali    │ AC              │ tentative │ From waiting list (waiting longest among those who fit): Ravi repairs AC  │
│            │             │               │                 │           │ and Farhan Ali is free 14:00-16:00; still needs a confirmation call       │
├────────────┼─────────────┼───────────────┼─────────────────┼───────────┼───────────────────────────────────────────────────────────────────────────┤
│ Ravi       │ 16:00-18:00 │ (free)        │                 │           │                                                                           │
├────────────┼─────────────┼───────────────┼─────────────────┼───────────┼───────────────────────────────────────────────────────────────────────────┤
│ Salim      │ 10:00-12:00 │ Sunita Rao    │ washing machine │ confirmed │ Customer confirmed the booked time                                        │
├────────────┼─────────────┼───────────────┼─────────────────┼───────────┼───────────────────────────────────────────────────────────────────────────┤
│ Salim      │ 12:00-14:00 │ Vikram Singh  │ microwave       │ confirmed │ Human chose to keep the visit. Was: Safety hazard reported: "There is a   │
│            │             │               │                 │           │ burning smell from the microwave"                                         │
├────────────┼─────────────┼───────────────┼─────────────────┼───────────┼───────────────────────────────────────────────────────────────────────────┤
│ Salim      │ 14:00-16:00 │ Lakshmi Menon │ washing machine │ tentative │ From waiting list (waiting longest among those who fit): Salim repairs    │
│            │             │               │                 │           │ washing machine and Lakshmi Menon is free 14:00-16:00; still needs a      │
│            │             │               │                 │           │ confirmation call                                                         │
└────────────┴─────────────┴───────────────┴─────────────────┴───────────┴───────────────────────────────────────────────────────────────────────────┘
```

## MongoDB: cases sent to a human, and one saved call

```
                                                   Cases sent to a human                                                   
┏━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Visit ┃ Customer     ┃ Priority ┃ Reason                                                                                ┃
┡━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ 6     │ Vikram Singh │ urgent   │ Safety hazard reported: "There is a burning smell from the microwave"                 │
├───────┼──────────────┼──────────┼───────────────────────────────────────────────────────────────────────────────────────┤
│ 4     │ Imran Khan   │ normal   │ Reply still unclear after asking again: "Whenever, I am not sure"                     │
├───────┼──────────────┼──────────┼───────────────────────────────────────────────────────────────────────────────────────┤
│ 9     │ Kavita Joshi │ normal   │ Customer confirmed the booked time; human to answer: "How much will the repair cost?" │
└───────┴──────────────┴──────────┴───────────────────────────────────────────────────────────────────────────────────────┘
One saved MongoDB transcript:
{
    '_id': ObjectId('6b30172989dad1bbcb42acf5'),
    'run_id': 'campaign-20261226-193539',
    'visit_id': 1,
    'outcome': 'confirmed',
    'saved_at': datetime.datetime(2026, 12, 26, 19, 36, 9, 565000),
    'turns': [
        {
            'speaker': 'agent',
            'text': "Hello Asha Verma, this is the appliance repair service about your AC visit tomorrow, 10:00-12:00. Press 1 to confirm tomorrow's 
visit, 2 to cancel, 3 to reschedule."
        },
        {'speaker': 'customer', 'text': '1'},
        {'speaker': 'agent', 'text': 'Thank you, your visit is confirmed. What is the problem with your AC?'},
        {'speaker': 'customer', 'text': 'AC thanda nahi kar raha'},
        {'speaker': 'agent', 'text': 'Thank you. Is there a landmark near your address?'},
        {'speaker': 'customer', 'text': 'City Mall ke saamne'},
        {'speaker': 'agent', 'text': 'Thank you. Your visit is tomorrow, 10:00-12:00. Does that still suit you, or would you prefer another time?'},
        {'speaker': 'customer', 'text': 'Haan theek hai'},
        {'speaker': 'agent', 'text': 'All set. The technician will come tomorrow, 10:00-12:00.'}
    ]
}
```
