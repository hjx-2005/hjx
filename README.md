\# HotpotQA Multi-hop Path Visualization



A web-based visualization system for HotpotQA multi-hop reasoning paths using MongoDB.



\## Features



\- \*\*Batch Visualization\*\*: Clustered display of multi-hop paths by dataset and question type

\- \*\*Test Cases\*\*: Individual inspection of 20 random validation samples

\- \*\*Interactive Graph\*\*: Click, drag, and zoom to explore reasoning paths

\- \*\*Multi-hop Query\*\*: Support for querying and retrieving multi-hop reasoning chains



\## Database



\- MongoDB 7.0.35 (Docker container)

\- HotpotQA distractor dataset

\- 90,447 training samples + 7,405 validation samples



\## Tech Stack



| Layer | Technology |

|-------|-----------|

| Backend | Flask + PyMongo |

| Database | MongoDB |

| Frontend | HTML + CSS + JavaScript |

| Visualization | vis-network.js |



\## Run Locally



```bash

pip install -r requirements.txt

python app.py
Access at: http://localhost:5000

Dataset

HotpotQA: A Dataset for Diverse, Explainable Multi-hop Question Answering

Paper: Yang et al., EMNLP 2018

Source: https://huggingface.co/datasets/hotpot\_qa

Question Types

Bridge: Multi-hop reasoning through intermediate entities

Comparison: Comparing multiple entities or facts

Difficulty Levels

Easy (green edges)

Medium (gold edges)

Hard (red edges)

Author

hjx-2005

