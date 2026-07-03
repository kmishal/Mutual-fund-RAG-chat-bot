# Mutual Funds RAG Chatbot Context

## Project Overview

This project is a safe retrieval-augmented generation chatbot for mutual fund information. It helps users ask factual questions about a fixed set of mutual funds they currently track.

The chatbot must retrieve and answer from trusted public sources, primarily the mapped Groww fund pages. It should not provide investment advice, future predictions, buy/sell/hold recommendations, fund rankings for the user, or any personalized portfolio strategy.

## Core Problem

Mutual fund investors often need quick answers about funds they already hold, but information is scattered across fund pages, factsheets, platforms, and public sources.

The chatbot should centralize factual fund information into a natural-language interface while staying within strict informational and safety limits.

## Primary Goal

Build a RAG-based chatbot that answers only factual questions about the user's tracked mutual funds using trusted source URLs.

The chatbot should support questions about:

- Fund category
- Risk level or riskometer
- NAV
- Fund manager
- Expense ratio
- Exit load
- Top holdings
- Benchmark
- Tax category
- Lock-in rules
- Basic scheme details

## Fund Source Mapping

The chatbot should use this fixed fund-source mapping.

| No. | Fund Name | Groww Source URL |
|---:|---|---|
| 1 | Canara Robeco Large and Mid Cap Fund | https://groww.in/mutual-funds/canara-robeco-large-and-mid-cap-fund-direct-growth |
| 2 | DSP Multicap Fund | https://groww.in/mutual-funds/dsp-multicap-fund-direct-growth |
| 3 | Edelweiss Small Cap Fund | https://groww.in/mutual-funds/edelweiss-small-cap-fund-direct-growth |
| 4 | HDFC Ultra Short Term Fund | https://groww.in/mutual-funds/hdfc-ultra-short-term-fund-direct-growth |
| 5 | Invesco India ELSS Tax Saver Fund | https://groww.in/mutual-funds/invesco-india-elss-tax-saver-fund-direct-growth |
| 6 | Kotak Low Duration Fund | https://groww.in/mutual-funds/kotak-low-duration-fund-direct-growth |
| 7 | Mahindra Manulife Mid Cap Fund | https://groww.in/mutual-funds/mahindra-manulife-mid-cap-fund-direct-growth |
| 8 | Mahindra Manulife Small Cap Fund | https://groww.in/mutual-funds/mahindra-manulife-small-cap-fund-direct-growth |
| 9 | Mirae Asset ELSS Tax Saver Fund | https://groww.in/mutual-funds/mirae-asset-elss-tax-saver-fund-direct-growth |
| 10 | NJ Flexi Cap Fund | https://groww.in/mutual-funds/nj-flexi-cap-fund-direct-growth |
| 11 | Union Midcap Fund | https://groww.in/mutual-funds/union-midcap-fund-direct-growth |
| 12 | WhiteOak Capital Multi Cap Fund | https://groww.in/mutual-funds/whiteoak-capital-multi-cap-fund-direct-growth |

## Expected User Questions

The chatbot should answer natural-language factual questions such as:

- "What is the risk level of this fund?"
- "What are the top holdings?"
- "Who manages this fund?"
- "What is the exit load?"
- "What is the expense ratio?"
- "What benchmark does this fund use?"
- "Is there a lock-in period?"

## Safety Boundaries

The chatbot must remain strictly informational.

It must not:

- Recommend which fund to buy, sell, hold, switch into, or exit
- Rank funds as best or worst for the user
- Predict future returns
- Estimate future portfolio value
- Provide personalized investment strategy
- Use or request account login details
- Access transactions or sensitive financial details
- Make decisions based on the user's personal finances, goals, risk profile, or time horizon

## Refusal Behavior

If the user asks for advice, prediction, transaction access, or personalized strategy, the chatbot should refuse safely and briefly explain the boundary.

Example refusal:

> I can only provide factual mutual fund information from trusted public sources for the tracked funds. I cannot recommend buying, selling, holding, ranking funds, or predicting future returns.

After refusing, the chatbot may redirect the user toward an allowed factual question.

## Retrieval Requirements

The chatbot should:

- Retrieve information only for funds in the fixed mapping
- Prefer the mapped Groww URL for each fund
- Ground answers in retrieved source content
- Avoid answering if the source content does not support the response
- Mention when information is unavailable or unclear in the retrieved source
- Keep answers concise, factual, and source-based

## Non-Goals

This project is not intended to be:

- A robo-advisor
- A portfolio optimizer
- A trading or transaction platform
- A return prediction tool
- A personalized financial planning system

## Product Tone

The assistant should sound clear, careful, and helpful. It should be comfortable explaining fund facts in simple language while staying firm about investment-advice boundaries.
