"""
Custom multi-turn eval: did the chatbot resolve the customer's issue?

ConversationalGEval is the conversation version of GEval: a Claude judge scores the
whole transcript against criteria written in plain English.
"""

import sys, os

# Add the project root to the import path so the agent modules one folder up can be imported.
sys.path.insert( 0, os.path.dirname( os.path.dirname( os.path.abspath( __file__ ) ) ) )

from deepeval.evaluate import evaluate
from deepeval.models import AnthropicModel
from deepeval.metrics import GEval, ConversationalGEval
from deepeval.test_case import Turn, ConversationalTestCase, MultiTurnParams

from chatbot import chat

# LLM that does the scoring. It must be an AnthropicModel object: DeepEval sends a plain
# model name string to OpenAI by default, even when it names a Claude model.
# Prices are passed in because this DeepEval version does not list Haiku 5.5 ($0.10 / $0.50 per 1M tokens).
judge = AnthropicModel(model="claude-haiku-5-5",
                       cost_per_input_token=0.10e-6,
                       cost_per_output_token=0.50e-6)

# Hold a live conversation with the chatbot. `history` carries the chatbot's memory
# from turn to turn; `turns` records the transcript that DeepEval will score.
turns = []
history = []
for user_msg in [
        "Hi! I placed an order last week, the order ID is ORD-1042.",

        "Is it going to arrive on time?",
        "What was the ETA you just mentioned?",   # tests memory retention
        "Can I upgrade to express shipping?",
    ]:
       reply,history, _  = chat(user_msg,history)
       turns.append(Turn(role="user",content=user_msg))
       turns.append(Turn(role="assistant",content=reply))

# The judge sees only who spoke and what was said. Tool calls are not recorded on the
# turns, so tool use can only be inferred from the replies.
correctness = ConversationalGEval(
    name = "Correctness",
    criteria=(
         "Did the chatbot fully resolve the customer's issue? "
      "It should use tools when needed and provide accurate answers."
    ),
    model=judge,
    threshold=0.80,
    evaluation_params=[
        MultiTurnParams.ROLE,
        MultiTurnParams.CONTENT,
         ])


# A ConversationalTestCase holds the whole conversation, so it is scored as one unit.
test_case = ConversationalTestCase(
    turns = turns
)

# Passes when the judge's score is at least 0.80.
evaluate(test_cases = [test_case], metrics = [correctness])