Problem statement

Mutual fund investors often struggle to quickly understand the details of the funds they already hold because information is spread across platforms, factsheets, and fund pages. The goal is to build a safe RAG-based mutual fund chatbot that answers factual questions only about the user’s currently tracked mutual funds, using trusted public sources such as Groww pages.

The chatbot will maintain a fixed fund-source mapping and retrieve information from Groww URLs for each fund, such as category, risk level, NAV, fund manager, expense ratio, exit load, holdings, benchmark, and basic scheme details. It should help the user ask natural-language questions like “What is the risk level of this fund?”, “What are the top holdings?”, “Who manages this fund?”, or “What is the exit load?”

The chatbot must be strictly informational and should not give investment advice, predict future returns, recommend buy/sell/hold actions, rank funds as best/worst for the user, or expose sensitive financial details. If a question requires prediction, personal recommendation, transaction access, or portfolio-level strategy, the bot should refuse safely and explain that it can only provide factual fund information from trusted sources.

Fund Source Mapping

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

The chatbot should answer factual questions like fund category, riskometer, top holdings, expense ratio, exit load, fund manager, NAV, benchmark, tax category, and lock-in rules.

It should not answer questions like “Which fund should I buy?”, “Should I sell this?”, “Will this give 20% return?”, “What will my portfolio become in 5 years?”, or anything requiring account login, transaction access, or personalized investment advice.