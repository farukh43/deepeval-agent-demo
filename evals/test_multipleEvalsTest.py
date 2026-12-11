"""
Multiple metrics on the same agent run: quality, instruction following, efficiency.

Metrics (all judged by Claude):
  - AnswerRelevancyMetric: does the reply address the question asked?
  - StepEfficiencyMetric:  did the agent avoid unnecessary steps?
  - PromptAlignmentMetric: does the reply follow the given prompt instructions?

None of these needs a reference answer, so the goldens contain only inputs.
"""

import os
import sys
# Add the project root to the import path so the agent modules one folder up can be imported.
sys.path.insert( 0, os.path.dirname( os.path.dirname( os.path.abspath( __file__ ) ) ) )

from deepeval.contextvars import get_current_golden
from deepeval.evaluate import AsyncConfig
from deepeval.dataset import EvaluationDataset, Golden
from deepeval.models import AnthropicModel
from deepeval.metrics import PromptAlignmentMetric, StepEfficiencyMetric, AnswerRelevancyMetric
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
    return _support_agent( user_input )

# Scores the share of statements in the reply that are relevant to the question.
answer_relevancy = AnswerRelevancyMetric(threshold = 0.7, model=judge)
# Reads the full trace, so it depends on the @observe wrapper above.
step_efficiency = StepEfficiencyMetric(threshold=0.5,model=judge)

# These instructions repeat part of the agent's system prompt. Keep the two in sync.
prompt_alignment = PromptAlignmentMetric(
    prompt_instructions=[
        "You are a friendly customer-support agent. "
        "Keep replies short and helpful."
    ], threshold= 0.7, model=judge
)


# Covers an order lookup, a policy lookup, and a return request that may need both.
dataset = EvaluationDataset(goldens = [

    Golden(input = "Where is my order ORD-1042?"),
    Golden( input="What's the refund policy for electronics?" ),
    Golden( input="I want to return order ORD-2099, what should I do?" )

])

# Run the agent once per golden. evals_iterator captures each trace and scores it
# with every metric in the list.
# run_async=False: support_agent starts its own event loop with asyncio.run(), which
# clashes with the loop evals_iterator uses in its default async mode.
for golden in dataset.evals_iterator(metrics = [prompt_alignment,step_efficiency,answer_relevancy],
                                    async_config=AsyncConfig(run_async=False)):
    support_agent(golden.input)


    #sample output -
