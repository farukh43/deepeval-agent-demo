"""
Trace-based eval: did the agent finish the task, and did it call the right tool?

Metrics:
  - TaskCompletionMetric:  an LLM judge reads the trace and scores whether the
                           user's request was accomplished.
  - ToolCorrectnessMetric: compares the tools the agent called with the
                           expected_tools listed on each golden.
"""

import sys, os

# Add the project root to the import path so the agent modules one folder up can be imported.
sys.path.insert( 0, os.path.dirname( os.path.dirname( os.path.abspath( __file__ ) ) ) )

from deepeval.contextvars import get_current_golden
from deepeval.evaluate import AsyncConfig
from deepeval.dataset import EvaluationDataset, Golden
from deepeval.models import AnthropicModel
from deepeval.metrics import TaskCompletionMetric, ToolCorrectnessMetric
from deepeval.test_case import ToolCall
from deepeval.tracing import observe, update_current_trace

from agent_instrumented import support_agent as _support_agent

# LLM that does the scoring. It must be an AnthropicModel object: DeepEval sends a plain
# model name string to OpenAI by default, even when it names a Claude model.
# Prices are passed in because this DeepEval version does not list Haiku 5.5 ($0.10 / $0.50 per 1M tokens).
judge = AnthropicModel(model="claude-haiku-5-5",
                       cost_per_input_token=0.10e-6,
                       cost_per_output_token=0.50e-6)

#Trace have expected values and actual values
# This is for tracing: @observe opens a top-level DeepEval trace named "support_agent".
# The agent's LLM and tool calls are recorded inside it, and the metrics score that trace.
@observe(name="support_agent")
def support_agent(user_input: str) -> str:
    # Metrics read expected values from the trace, not from the golden,
    # so copy them from the golden currently being evaluated.
    golden = get_current_golden()
    if golden:
        if golden.expected_tools:
            update_current_trace( expected_tools=golden.expected_tools )
        if golden.expected_output:
            update_current_trace( expected_output=golden.expected_output )

    return _support_agent( user_input )




# Judged by Claude Haiku; the agent itself runs on Claude Sonnet.
task_completion = TaskCompletionMetric(model=judge)

# With default settings this checks tool names only, not arguments or call order.
# This is a plain name comparison, so it makes no LLM calls and uses no tokens. The judge is
# passed only because DeepEval otherwise creates an OpenAI client, which needs OPENAI_API_KEY.
tool_correctness = ToolCorrectnessMetric(model=judge)

# Each golden pairs a question with the tool the agent should use to answer it.
dataSet = EvaluationDataset(goldens= [
    Golden(input = "Where is my order ORD-1042?",
           expected_tools=[ToolCall(name="get_order_status")]),

    Golden(input = "What is refund policy for electronics?",
           expected_tools=[ToolCall(name="get_refund_policy")])
])


# Run the agent once per golden. evals_iterator captures each trace and scores it
# with every metric in the list.
# run_async=False: support_agent starts its own event loop with asyncio.run(), which
# clashes with the loop evals_iterator uses in its default async mode.
for golden in dataSet.evals_iterator(metrics =[task_completion,tool_correctness],
                                    async_config=AsyncConfig(run_async=False)):
    support_agent(golden.input)

