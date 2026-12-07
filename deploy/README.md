`deploy_studionet.py <key-file>` deploys `contracts/fact_ledger.py` to GenLayer studionet with genlayer-py and writes
`deploy_receipt.json`. `GL_KEY=<key-file> python e2e.py submit|check|submit_false|check_false|show` reproduces the live
run recorded in `e2e-result.json`. Key files are throwaway studionet keys and are git-ignored; never commit one.
