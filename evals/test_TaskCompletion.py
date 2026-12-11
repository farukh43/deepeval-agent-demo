"""
Task completion eval: the simplest, single-question check.

Asks the support agent one question and has a Claude judge decide whether the
reply accomplished what the user asked for. No expected output is needed.

This uses evaluate() with a hand-built LLMTestCase and no tracing, so the judge
sees only the input and the final reply, not the agent's tool calls.
"""

import os
import sys

from deepeval.evaluate import evaluate
from deepeval.models import AnthropicModel
from deepeval.metrics import TaskCompletionMetric
from deepeval.test_case import LLMTestCase

from agent_instrumented import support_agent
# Adds the project root to the import path. NOTE: this runs after the agent_instrumented import
# above, so it does not help that import. Move it above the import to run this file directly.
sys.path.insert( 0, os.path.dirname( os.path.dirname( os.path.abspath( __file__ ) ) ) )

# LLM that does the scoring. It must be an AnthropicModel object: DeepEval sends a plain
# model name string to OpenAI by default, even when it names a Claude model.
# Prices are passed in because this DeepEval version does not list Haiku 5.5 ($0.10 / $0.50 per 1M tokens).
judge = AnthropicModel(model="claude-haiku-5-5",
                       cost_per_input_token=0.10e-6,
                       cost_per_output_token=0.50e-6)

# Run the real agent to get the reply that will be scored.
actual_output = support_agent("Where is my order ORD-1042?")

# Pair the question with the agent's reply.
test_case = LLMTestCase(
    input = "Where is my order ORD-1042?",
    actual_output = actual_output
)

# Passes when the judge's task completion score is at least 0.7.
evaluate(test_cases = [test_case],
         metrics= [TaskCompletionMetric(threshold=0.7,model=judge)])