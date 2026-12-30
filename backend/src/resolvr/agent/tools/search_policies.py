"""Tool: the shop's own rules."""

from resolvr.agent.tool import Tool, ToolContext, ToolInput, ToolResult, json_result
from resolvr.application.ports.policy_search import PolicySearch

DESCRIPTION = """Search the shop's policies: refunds, cancellation, delivery, payment, warranty, \
exchange, contact and privacy. Ask one full question, in English, German or Bangla script; never \
in Bangla written with Latin letters. The result may not answer the question. If it does not, try \
once more with other words, and then treat the answer as unknown."""


class SearchPoliciesInput(ToolInput):
    question: str


def search_policies_tool(policies: PolicySearch) -> Tool[SearchPoliciesInput]:
    async def run(_: ToolContext, asked: SearchPoliciesInput) -> ToolResult:
        passages = await policies.search(asked.question)
        return json_result(
            [
                {
                    "source": passage.source,
                    "title": f"{passage.title}: {passage.heading}",
                    "text": passage.body,
                }
                for passage in passages
            ]
        )

    return Tool("search_policies", DESCRIPTION, SearchPoliciesInput, run)
