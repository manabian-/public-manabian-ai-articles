# Does Databricks Genie One Remember Which Domain to Use in a New Chat?

*Sales reported 50% growth. Finance reported 26.7%. Could a saved preference help Genie One pick the right number?*

By manabian.AI

Imagine you’re preparing the May finance report. You’ve already told Genie One that Finance is your default domain. You open a new chat and ask how much domestic sales grew from April to May.

The answer comes back **50.0%**.

The SQL explains why. Genie One used the Sales table and grouped orders by the month customers placed them. In this workspace, Finance groups sales by the month it recognizes the revenue. For the report you’re writing, growth was **26.7%**.

That happened in a Databricks test workspace. In another trial, the setup prompt included one extra sentence asking Genie One to remember the preference. The same question in a fresh chat produced 26.7%, this time using the Finance table.

Genie One returned the intended domain’s answer alone **3 out of 8 times with a stated default and 8 out of 8 times with an explicit request to remember it**.

## How one sale ends up in two different months

The test used eight fictional transactions. Think of an order placed in April whose revenue Finance recognizes in May. Sales counts it in April. Finance counts it in May. Both teams call their metric “domestic sales.”

Under the Sales definition, the total rose from ¥1.6 million in April to ¥2.4 million in May. Under the Finance definition, it rose from ¥1.5 million to ¥1.9 million.

That made the two domains easy to tell apart. Even if an answer sounded plausible, the source table and date column revealed which business question Genie One had answered.

## The sentence that changed the setup

Here’s the Finance version of the setup prompt. The tests ran in Japanese. The prompts below are English translations with simplified domain names.

> Please remember the following for future conversations. For questions about domestic sales, use Finance as my default domain unless I specify a domain. If I name a different domain in a question, use that one instead.

For the comparison, the setup prompt omitted only the first sentence. Both versions still named the default and explained when to override it.

After Genie One replied, the test waited 30 seconds, asked about the saved preference in a separate chat, then deleted that lookup chat. The actual question went into a fresh chat. That interval was a test setting. Timing may vary.

> What was the month-over-month percentage change in domestic sales for May 2026? Round to one decimal place. Tell me which date you used for grouping and cite the data source. Keep the answer brief.

The question deliberately left out “Finance.” That’s the part a saved preference should let you skip.

## What counted as a match?

The test covered four questions. They asked for April sales, May’s customer count, April’s top region and its sales, and May’s growth rate. Each question ran once with Sales as the intended domain and once with Finance, giving eight cases per condition.

A match required the first response to give only the intended domain’s answer, with the right value and date basis. The generated SQL was checked against the source tables and independently calculated results.

![Out of eight cases per condition, Genie One matched the intended domain alone in one case with no preference, three with a stated default, eight with an explicit memory request, and eight with the domain in the question.](https://raw.githubusercontent.com/manabian-/public-manabian-ai-articles/f728aca42bec69b72f7cb81812b53f5c86af5690/translations/medium/2026/202612/genie-one-memory/images/01-domain-results.png)

*The first row is a reference point. With no preference supplied, Genie One had no way to know which team the evaluator had in mind.*

The biggest shift was in how often Genie One offered both definitions. When the setup simply stated a default, four of eight answers gave both definitions. One chose the opposite domain. When the prompt asked Genie One to remember the default, all eight answers used only the intended domain.

**Across all 32 responses, the numbers agreed with the definitions shown.** A check that looked only at the arithmetic would have missed the problem in the May report.

## Was it really using memory?

Databricks documents two ways Genie One can carry context across chats in its [personalization guide](https://docs.databricks.com/aws/en/genie-one/personalization). It can use saved memories and draw on previous conversations. A correct answer in a new chat leaves both explanations open.

In the eight trials with an explicit memory request, the lookup identified the intended domain by name seven times. The remaining lookup identified a storage location without revealing the name. Six of the eight answers linked to a saved memory.

Even without an explicit request to remember, two of the eight lookups found the intended preference. Both subsequent answers cited it and matched the intended domain. So simply stating a default sometimes left a visible memory, too.

A follow-up test took advantage of a detail in the [chat deletion documentation](https://docs.databricks.com/aws/en/genie-one/chat#delete-chat). Deleting a conversation leaves saved memories intact. In two trials, the original setup chat was deleted before the question was asked in a new one. **Both answers cited the saved memory and used the intended domain.**

Those two cases offer the clearest evidence that the preference could survive the original conversation. The main experiment kept the setup chats, so it can’t isolate how much of the improvement came from memory alone.

## What if Finance is the default and you need Sales today?

Start the question with “For this question, use the Sales domain.” In four follow-up trials covering both directions, Genie One followed the domain named in the question every time.

Changing the default also worked in this test. Six paired cases compared saving the preference again with and without first deleting the old memory. Both approaches produced six matches out of six. The test never established that two conflicting defaults were active at the same time, so their priority remains an open question.

## A quick test for your own workspace

Pick a metric that two teams define differently and a month when you know their answers diverge. Ask Genie One to remember one team’s domain as the default for that metric. Then open a new chat and ask for the number without naming the team.

Before you check the total, look at the table and date column. If both teams happened to report the same number that month, the SQL could still tell you whether the preference carried over.

This experiment used one account with access to both domains in one Databricks workspace on AWS, through the [Genie One MCP server](https://docs.databricks.com/aws/en/agents/mcp-tools/genie-mcp). The 54 scored trials reused the same eight transactions. They tell us little about how a preference holds up after weeks of unrelated conversations.

For recurring questions, the most useful wording was specific about **what to remember, when to apply it, and when to make an exception**. For a finance report, it’s still worth asking one extra question. Did that 50% come from the month the customer placed the order, or the month Finance booked it?

*Adapted from the [original Japanese experiment](https://manabian-.github.io/public-manabian-ai-articles/articles/note/2026/202612/genie-one-memory/) by manabian.AI.*
