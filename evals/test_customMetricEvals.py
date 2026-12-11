"""
Custom metric eval: is the agent's answer factually correct?

GEval builds a metric from criteria written in plain English. Here a Claude judge
compares the agent's actual output with the expected output on the golden.
"""

#Assertion - Judge LLM (Expected output) -> Actual output
import sys, os

# Add the project root to the import path so the agent modules one folder up can be imported.
sys.path.insert( 0, os.path.dirname( os.path.dirname( os.path.abspath( __file__ ) ) ) )
from deepeval.contextvars import get_current_golden
from deepeval.evaluate import AsyncConfig
from deepeval.dataset import EvaluationDataset, Golden
from deepeval.models import AnthropicModel
from deepeval.metrics import GEval
from deepeval.test_case import SingleTurnParams
from deepeval.tracing import observe, update_current_trace
from agent_instrumented import support_agent as _support_agent

# LLM that does the scoring. It must be an AnthropicModel object: DeepEval sends a plain
# model name string to OpenAI by default, even when it names a Claude model.
# Prices are passed in because this DeepEval version does not list Haiku 5.5 ($0.10 / $0.50 per 1M tokens).
judge = AnthropicModel(model="claude-haiku-5-5",
                       cost_per_input_token=0.10e-6,
                       cost_per_output_token=0.50e-6)


# This is for tracing: @observe opens a top-level DeepEval trace named "support_agent".
# The agent's LLM and tool calls are recorded inside it, and the metrics score that trace.
@observe(name="support_agent")
def support_agent(user_input: str) -> str:
    # Metrics read expected values from the trace, not from the golden,
    # so copy them from the golden currently being evaluated.
    golden = get_current_golden()
    if golden:
        if golden.expected_output:
            update_current_trace( expected_output=golden.expected_output )

    return _support_agent( user_input )


# `criteria` is the rule the judge applies; `evaluation_params` lists the fields it can see.
correctness = GEval(
    name = "Correctness",
    criteria=(
        "Determine whether the actual output conveys the same factual information "
        "as the expected output. Minor wording differences are acceptable; "
        "missing or wrong facts are not."
    ),
    model=judge,
    threshold=0.79,
    evaluation_params=[
        SingleTurnParams.INPUT,
        SingleTurnParams.EXPECTED_OUTPUT,
        SingleTurnParams.ACTUAL_OUTPUT  ])


# expected_output is the reference answer. It must match the order data in agent_instrumented.py.
dataset = EvaluationDataset(goldens = [
    Golden(input = "Where is my order ORD-1042?",
           expected_output= "order ORD-1042 is shipped and will arrive by May 13th")
])

# Run the agent once per golden. evals_iterator captures each trace and scores it
# with every metric in the list.
# run_async=False: support_agent starts its own event loop with asyncio.run(), which
# clashes with the loop evals_iterator uses in its default async mode.
for golden in dataset.evals_iterator(metrics=[correctness],
                                    async_config=AsyncConfig(run_async=False)):
    support_agent(golden.input)

















