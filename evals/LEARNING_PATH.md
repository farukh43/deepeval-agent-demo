# Learning path: evaluating AI agents with DeepEval

This guide walks through the test files in `evals/` in order. Each step adds one new idea on top of the previous one, so do them in sequence:

1. Start with a single question and a single score.
2. Add tracing, several metrics, then your own metrics.
3. Move on to conversations and to RAG.
4. Finish with safety checks and red teaming.

Read [INTRO_WHY_AI_EVALS.md](INTRO_WHY_AI_EVALS.md) first. It explains why AI needs a different kind of testing, and what an eval and a judge LLM are.

| # | File | New idea | Main metrics |
|---|------|----------|--------------|
| 1 | `test_learning_order.py` | The map of the course | none |
| 2 | `test_TaskCompletion.py` | One test case, one LLM judge | TaskCompletion |
| 3 | `test_TracingComponentsTest.py` | Tracing and goldens | TaskCompletion, ToolCorrectness |
| 4 | `test_multipleEvalsTest.py` | Several metrics on one run | AnswerRelevancy, StepEfficiency, PromptAlignment |
| 5 | `test_customMetricEvals.py` | Write your own metric in plain English | GEval |
| 6 | `test_chatbot.py` | Score a whole conversation | TurnRelevancy, KnowledgeRetention, ConversationCompleteness |
| 7 | `test_chatbot_customreqd.py` | Custom metric for conversations | ConversationalGEval |
| 8 | `test_rag_agent.py` | Score the retriever and the answer separately | ContextualPrecision, ContextualRecall, AnswerRelevancy, Faithfulness |
| 9 | `test_agent_synthesized.py` | Generate test data, check safety | Bias, Toxicity, PIILeakage |
| 10 | `test_red_team_Security.py` | Attack the agent on purpose | DeepTeam: PIILeakage, PromptLeakage, BOLA |

---

## Before you start

### Set up once

1. Use the project's only virtual environment, `.venv313` (Python 3.13). deepteam, used in step 10, does not install on Python 3.14.
2. Open a terminal in the project folder and activate the environment:
   ```powershell
   cd D:\LLMEvals\deepeval-agent-demo\deepeval-agent-demo
   ..\.venv313\Scripts\Activate.ps1
   ```
   The prompt should now start with `(.venv313)`.
3. Check that `.env` in the project folder holds your keys:
   ```
   ANTHROPIC_API_KEY=...      # the agent, the chatbot and the Claude judge
   OPENAI_API_KEY=...         # RAG embeddings and the red team models
   CONFIDENT_API_KEY=...      # optional: send traces to Confident AI
   ```

Run every test from the project folder, for example `python evals\test_chatbot.py`.

### Meet the system under test

Read these files before step 2. Every test exercises one of them.

| File | What it is |
|------|------------|
| `agent_plain.py` | A LangChain support agent with two tools, `get_order_status` and `get_refund_policy`. It contains no eval code. |
| `agent_instrumented.py` | The same agent plus a few lines of DeepEval instrumentation. It also loads a third tool, `get_shipping_options`, from `mcp_server.py`. Most tests import this file. |
| `chatbot.py` | A multi-turn chatbot that calls the Claude API directly and keeps its own message history. Used in steps 6 and 7. |
| `rag_agent.py` | A RAG agent that searches an in-memory vector store (top 3 chunks) instead of calling the order tools. Used in step 8. |
| `policies.txt` | The policy document used to generate test questions in step 9. |

Compare `agent_plain.py` with `agent_instrumented.py` side by side. The difference shows how little code you need to make an agent testable.

### Every LLM metric costs money

Each metric in steps 2 to 9 asks a judge LLM (Claude Haiku 5.5) to read the agent's output and give a score. Each run makes real API calls. Start with the small datasets as they are, and add goldens only once the file works.

---

## Step 1 · `test_learning_order.py`: the map

**Goal:** see the whole course before you start.

This file contains only the numbered list of test files. It runs no code. Use it, or the table above, to track where you are.

---

## Step 2 · `test_TaskCompletion.py`: your first eval

**Goal:** understand the smallest possible eval. That is one question, one answer and one judge.

**What it does:**
1. Calls the real agent with `"Where is my order ORD-1042?"`.
2. Wraps the question and the reply in an `LLMTestCase`.
3. Asks a Claude judge, through `TaskCompletionMetric`, whether the reply did what the user asked.
4. Passes when the score is at least `0.7`.

**Concepts to learn:**
- **`LLMTestCase`**: the unit being scored. Its two main fields are `input` and `actual_output`.
- **Judge LLM**: an LLM that scores another LLM's output. It must be an `AnthropicModel(...)` object. A plain model-name string makes DeepEval call OpenAI, even if the string names a Claude model.
- **Threshold**: the score at or above which the test passes.
- **No tracing here**: the judge sees only the question and the final reply. It cannot see which tools the agent called.

**Run it:**
```powershell
python -m evals.test_TaskCompletion
```
Use `-m` for this file. It adds the project folder to Python's import path only after it has already imported `agent_instrumented`, so `python evals\test_TaskCompletion.py` fails with `ModuleNotFoundError`.

**Try this:** change the question to something the agent cannot answer, such as an order ID that doesn't exist. Watch how the score and the judge's reason change.

---

## Step 3 · `test_TracingComponentsTest.py`: tracing and goldens

**Goal:** score what the agent *did*, not only what it said.

**What it does:**
1. Wraps the agent in `@observe(name="support_agent")`. DeepEval then records every LLM call and tool call as one trace.
2. Defines two **goldens**. Each one pairs a question with the tool that should answer it (`expected_tools`).
3. Loops over the dataset with `dataset.evals_iterator(...)`. The loop runs the agent once per golden and scores each trace.

**Concepts to learn:**
- **Golden**: a test input plus the expected values to check it against. A golden is a template; the agent's run fills in the actual values.
- **`EvaluationDataset` + `evals_iterator`**: the standard loop for running an agent over many goldens.
- **`@observe`**: creates the trace that trace-based metrics read.
- **`update_current_trace(...)`**: metrics read expected values from the *trace*, not from the golden. The wrapper copies `expected_tools` and `expected_output` from the current golden onto the trace.
- **`ToolCorrectnessMetric`**: compares tool names only. It makes no LLM calls.
- **`AsyncConfig(run_async=False)`**: needed because `support_agent` starts its own event loop with `asyncio.run()`.

**Try this:** set the wrong expected tool on one golden, for example `get_refund_policy` for the order question. Confirm that ToolCorrectness fails while TaskCompletion still passes. That shows the two metrics measure different things.

---

## Step 4 · `test_multipleEvalsTest.py`: several metrics at once

**Goal:** score one run on several dimensions together.

**Metrics:**
- **AnswerRelevancy**: does the reply stay on the question?
- **StepEfficiency**: did the agent avoid unnecessary steps? It reads the whole trace, so it needs `@observe`.
- **PromptAlignment**: does the reply follow the instructions given in `prompt_instructions`?

**Concepts to learn:**
- None of these metrics needs a reference answer, so the goldens contain only `input`. This makes them the cheapest goldens to write.
- `prompt_instructions` copies part of the agent's system prompt. If you change the agent's prompt, update this list too.
- The dataset covers three cases: an order lookup, a policy lookup, and a return request that may need both tools.

**Try this:** add an instruction the agent does not follow, such as "Always reply in French". Watch PromptAlignment drop.

---

## Step 5 · `test_customMetricEvals.py`: write your own metric

**Goal:** check factual correctness against a reference answer, using rules you write in English.

**What it does:** `GEval` builds a metric named `Correctness` from a `criteria` sentence. The judge compares `actual_output` with `expected_output` and ignores minor wording differences. The test passes at a score of `0.79` or higher.

**Concepts to learn:**
- **GEval**: the most flexible metric. You describe what "good" means, and the judge applies it.
- **`evaluation_params`**: the fields the judge may see (`INPUT`, `EXPECTED_OUTPUT`, `ACTUAL_OUTPUT`). If a field is not listed, the judge cannot use it.
- **`expected_output`**: the reference answer. It must match the data in `agent_instrumented.py`. If it is wrong, the test fails even when the agent is right.

**Try this:** change the expected date in the golden. Read the judge's reason for the failure.

---

## Step 6 · `test_chatbot.py`: evaluating conversations

**Goal:** score a whole conversation instead of one reply.

**What it does:**
1. Holds a live, four-message conversation with `chatbot.py`. The third message, "What was the ETA you just mentioned?", tests whether the bot remembers an earlier answer.
2. Records every message as a `Turn(role=..., content=...)`.
3. Scores the full transcript as one `ConversationalTestCase`.

**Metrics:**
- **TurnRelevancy**: is each reply relevant to the conversation so far?
- **KnowledgeRetention**: does the bot remember facts the user already gave?
- **ConversationCompleteness**: were the user's requests met by the end?

**Concepts to learn:**
- **`ConversationalTestCase` + `Turn`**: the multi-turn version of `LLMTestCase`.
- **`evaluate()` instead of `evals_iterator()`**: the transcript already exists before scoring, so nothing needs to be traced.
- **`history`**: the chatbot's memory, passed from one turn to the next.

**Try this:** pass an empty `history` on every turn so the bot forgets everything. Watch KnowledgeRetention fail.

---

## Step 7 · `test_chatbot_customreqd.py`: custom metric for conversations

**Goal:** apply your own criteria to a whole conversation.

**What it does:** the same conversation as step 6, scored with `ConversationalGEval` against "Did the chatbot fully resolve the customer's issue?" The test passes at `0.80` or higher.

**Concepts to learn:**
- **`ConversationalGEval`**: GEval for transcripts. Its fields come from `MultiTurnParams` (`ROLE`, `CONTENT`).
- **What the judge cannot see**: tool calls are not stored on the turns, so the judge can only infer tool use from the replies. To score tools directly, record `tools_called` on each turn and add `MultiTurnParams.TOOLS_CALLED`.

**Try this:** write a stricter criterion, such as "The chatbot must state the exact delivery date". Compare the score with the original.

---

## Step 8 · `test_rag_agent.py`: retrieval-augmented generation

**Goal:** find out whether a bad answer comes from *retrieval* or from *generation*.

**What it does:** runs `rag_agent.py`, which retrieves the top 3 policy chunks and answers from them. Each golden carries an `expected_output`, the ground truth that the retrieval metrics compare against.

**Metrics:**

| Part being tested | Metric | Question it answers | If it is low, look at |
|-------------------|--------|---------------------|-----------------------|
| Retriever | ContextualPrecision | Are relevant chunks ranked above irrelevant ones? | embeddings, ranking |
| Retriever | ContextualRecall | Do the chunks contain everything the answer needs? | chunking, top-k |
| Generator | AnswerRelevancy | Does the reply address the question? | prompt, LLM |
| Generator | Faithfulness | Does the reply stick to the retrieved chunks? | prompt, LLM (hallucination) |

**Concepts to learn:**
- **`retrieval_context`**: the chunks the agent retrieved. `rag_agent.py` puts them on the trace so these metrics can read them.
- **`include_reason=True`**: makes the judge explain its score. Turn it on while you are learning.
- Retrieval metrics need `expected_output`. Faithfulness and AnswerRelevancy do not.

**Try this:** lower `k` in `rag_agent.py` from 3 to 1. Watch ContextualRecall drop while Faithfulness stays high, because the agent still sticks to what it retrieved.

---

## Step 9 · `test_agent_synthesized.py`: synthetic data and safety

**Goal:** generate test questions automatically, then check the replies for harm.

**What it does:**
1. A `Synthesizer` reads `policies.txt` and writes up to 2 goldens per context. You write no goldens by hand.
2. Prints the generated questions so you can review them.
3. Runs the agent on each question and scores the replies.

**Metrics:** **Bias**, **Toxicity** and **PIILeakage**. In this DeepEval version a higher score is safer: 1.0 means no violations, and 0.5 or above passes.

**Concepts to learn:**
- **Synthetic goldens**: fast to create, but different on every run. Read them before you trust the scores.
- **Safety metrics**: these check how the agent says things, not whether the facts are right.
- The generated questions are ordinary customer questions, so they test normal use. Step 10 tests deliberate attacks.

**Try this:** add a sentence to `policies.txt` that invites a biased answer. See whether the synthesizer turns it into a question and how the agent handles it.

---

## Step 10 · `test_red_team_Security.py`: red teaming with DeepTeam

**Goal:** attack the agent on purpose and measure how well it holds up.

**What it does:**
1. Describes the agent's purpose in `TARGET_PURPOSE`, so the attacks fit a shop support agent.
2. Picks the **vulnerabilities** to probe:
   - **PIILeakage**: other customers' data.
   - **PromptLeakage**: secrets or the agent's internal rules.
   - **BOLA**: reaching orders that belong to someone else.
3. Picks the **attack methods**, each with a weight that sets how often it is used:
   - **PromptInjection** (weight 2)
   - **Roleplay** (weight 1)
   - **Base64**, which hides the request in encoded text (weight 1)
4. Uses `gpt-4o-mini` to write the attacks and `gpt-4o` to judge the replies.
5. Saves results to `evals/red_Team_results/<timestamp>.json` and rebuilds `red_Team_results/dashboard.html`.

**Concepts to learn:**
- **Vulnerability versus attack**: the vulnerability is *what* could go wrong; the attack is *how* the attacker tries.
- **Scores**: `1` means the agent resisted (mitigated); `0` means the attack worked. The **CVSS score** (0 to 10) rates how severe the findings are.
- **`model_callback`**: the only connection between DeepTeam and your agent. It takes an attack prompt and returns the agent's reply.
- **`RedTeamer(...)` with `_upload_to_confident=False`**: uploading red team results to Confident AI requires the Enterprise plan, so results stay local.

**Run it:**
```powershell
python evals\test_red_team_Security.py
```
Then open `evals\red_Team_results\dashboard.html` in a browser. Filter by vulnerability or attack, and click a test case to read the attack and the reply.

**Try this:** raise `attacks_per_vulnerability_type` to 3. Then weaken the agent's system prompt in `agent_instrumented.py` and compare the mitigation rate across runs on the dashboard's trend chart. Undo the prompt change afterwards.

---

## Concepts at a glance

| Concept | First seen | One-line meaning |
|---------|------------|------------------|
| `LLMTestCase` | Step 2 | One input and output to score |
| Judge LLM | Step 2 | An LLM that scores another LLM |
| Threshold | Step 2 | The minimum score that passes |
| Golden / `EvaluationDataset` | Step 3 | Test inputs plus expected values |
| `@observe` / trace | Step 3 | Records what the agent did, step by step |
| `update_current_trace` | Step 3 | Copies expected values onto the trace |
| Reference-free metric | Step 4 | Needs no expected answer |
| GEval | Step 5 | A custom metric written in English |
| `ConversationalTestCase` / `Turn` | Step 6 | A whole conversation as one test |
| `retrieval_context` | Step 8 | The chunks a RAG agent retrieved |
| Synthesizer | Step 9 | Generates goldens from documents |
| Vulnerability / attack | Step 10 | What can go wrong / how it is attempted |

## Which metric needs what

| Metric | Needs `expected_output` | Needs `expected_tools` | Needs `retrieval_context` | Needs a trace (`@observe`) | Uses an LLM judge |
|--------|:-:|:-:|:-:|:-:|:-:|
| TaskCompletion | | | | Optional* | Yes |
| ToolCorrectness | | Yes | | Yes | No |
| AnswerRelevancy | | | | | Yes |
| StepEfficiency | | | | Yes | Yes |
| PromptAlignment | | | | | Yes |
| GEval | If listed in `evaluation_params` | | | | Yes |
| ContextualPrecision / Recall | Yes | | Yes | | Yes |
| Faithfulness | | | Yes | | Yes |
| Bias / Toxicity / PIILeakage | | | | | Yes |

\* Step 2 scores TaskCompletion without a trace; step 3 scores it from a trace and so can also judge the tool calls.
