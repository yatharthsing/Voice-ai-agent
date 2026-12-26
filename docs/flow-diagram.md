# Flow diagram

## The whole day (campaign graph)

```mermaid
flowchart TD
    A([Start]) --> B[load_visits]
    B --> C["run_call<br/>(the call graph below)"]
    C -->|more visits| C
    C -->|all called| D["decide_visits<br/><b>Decision agent</b>"]
    D -->|cases for a person| E[/"human_review<br/>graph pauses here"/]
    E --> F[apply_review]
    F --> G[fill_from_waiting_list]
    D -->|no cases| G
    G --> H[publish_schedule]
    H --> I([End])
```

## One phone call (call graph)

```mermaid
flowchart TD
    S([Start]) --> dial
    subgraph Calling agent
        dial --> wk[/"wait_for_key<br/>graph pauses here"/]
        wk --> hk[handle_key]
        hk -->|wrong key, or ring again| wk
    end
    subgraph Detail agent
        ask[ask_next]
        wr[/"wait_for_reply<br/>graph pauses here"/]
        un["understand<br/>rules, then model"]
        rag["answer_question<br/>RAG"]
        bk["book_slot<br/>PostgreSQL"]
        ask --> wr --> un
        un -->|question| rag --> ask
        un -->|exact time| bk --> ask
        un -->|detail or unclear once| ask
    end
    dial -->|opted out earlier| e[end_call]
    hk -->|1 or 3| ask
    hk -->|spoke instead of pressing| un
    hk -->|2, no answer twice, 3 wrong keys| e
    ask -->|nothing left to ask, or no free slot| e
    un -->|hazard, opt-out, still unclear, cancel, model down| e
    ask -->|menu not answered yet| wk
    e --> X([End])
```

Slanted boxes are where LangGraph's `interrupt()` pauses the graph and saves its state.
