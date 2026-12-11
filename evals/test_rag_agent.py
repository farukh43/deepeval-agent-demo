"""
RAG eval: scores the retriever and the generated answer separately.

Retriever metrics (compare the retrieved chunks with the expected output):
  - ContextualPrecisionMetric: are relevant chunks ranked above irrelevant ones?
  - ContextualRecallMetric:    do the chunks contain everything the expected
                               answer needs?

Generator metrics (look at the agent's reply):
  - AnswerRelevancyMetric:     does the reply address the question?
  - FaithfulnessMetric:        is the reply consistent with the retrieved chunks,
                               without contradicting them?

rag_agent.py puts the retrieved chunks on the trace as retrieval_context.
"""

#Contextual Precision -< Groundtruth (Expected output)
#50%
# 5 docs  - LLM(

#Recall - 10 docs-> Top 2 documents = 30% noise
import os
import sys

# Add the project root to the import path so the agent modules one folder up can be imported.
sys.path.insert( 0, os.path.dirname( os.path.dirname( os.path.abspath( __file__ ) ) ) )
from deepeval.contextvars import get_current_golden
from deepeval.dataset import Golden
from deepeval.dataset import Golden, EvaluationDataset
from deepeval.models import AnthropicModel
from deepeval.metrics import ContextualPrecisionMetric, ContextualRecallMetric, AnswerRelevancyMetric, \
    FaithfulnessMetric
from deepeval.tracing import observe, update_current_trace

from rag_agent import rag_support_agent as _rag_support_agent

# LLM that does the scoring. It must be an AnthropicModel object: DeepEval sends a plain
# model name string to OpenAI by default, even when it names a Claude model.
# Prices are passed in because this DeepEval version does not list Haiku 5.5 ($0.10 / $0.50 per 1M tokens).
judge = AnthropicModel(model="claude-haiku-5-5",
                       cost_per_input_token=0.10e-6,
                       cost_per_output_token=0.50e-6)

# This is for tracing: @observe opens a top-level DeepEval trace named "rag_support_agent".
# The agent's LLM and tool calls are recorded inside it, and the metrics score that trace.
@observe(name="rag_support_agent" )
def rag_support_agent(user_input: str) -> str:
    # Metrics read expected values from the trace, not from the golden,
    # so copy them from the golden currently being evaluated.
    golden = get_current_golden()
    if golden:
        if golden.expected_output:
            update_current_trace( expected_output=golden.expected_output )
    return _rag_support_agent(user_input)


# expected_output is the ground truth that precision and recall are measured against.
dataset = EvaluationDataset(goldens = [

    Golden(
        input = "What is the return policy for electronics?",
        expected_output = (
            "Electronics can be returned within 15 days of delivery if unopened "
            "and in original packaging. Refunds take 5–7 business days."
                 ),),

    Golden(
        input="How long does express shipping take and what does it cost?",
        expected_output=(
            "Express shipping takes 1–2 business days and costs $15. "
            "Orders placed before 2 PM are dispatched the same day."
        ),
    ),])

# Retriever metrics: low scores point to the embeddings, chunking or top-k setting.
precisionMetric = ContextualPrecisionMetric(
    threshold=0.7,
    model=judge

)
recallMetric = ContextualRecallMetric(
    threshold=0.7,
    model=judge,
    include_reason=True
)

# Generator metrics: low scores point to the prompt or the LLM.
# include_reason=True makes the judge explain its score.
relevancyMetric = AnswerRelevancyMetric(
    threshold=0.7,
    model=judge,
    include_reason=True
)


faithfulMetric = FaithfulnessMetric(
    threshold=0.7,
    model=judge,
    include_reason=True
)





# Run the agent once per golden. evals_iterator captures each trace and scores it
# with every metric in the list.
for golden in dataset.evals_iterator(metrics=[precisionMetric,recallMetric,relevancyMetric,faithfulMetric]):
    rag_support_agent(golden.input)



