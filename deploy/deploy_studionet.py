"""Deploy FactLedger to GenLayer studionet with a throwaway studionet key (never printed).

usage: python deploy_studionet.py <key-file>
"""
import json, sys
from pathlib import Path
from genlayer_py import create_client
from genlayer_py.chains import studionet
from eth_account import Account

acct = Account.from_key(open(sys.argv[1]).read().strip())
print("deployer", acct.address)
c = create_client(chain=studionet, account=acct)
code = (Path(__file__).resolve().parent.parent / "contracts" / "fact_ledger.py").read_text()
txh = c.deploy_contract(code=code, args=[], fees=c.estimate_transaction_fees())
print("tx", txh)
open("deploy_tx.txt", "w").write(txh)
r = c.wait_for_transaction_receipt(transaction_hash=txh, interval=5000, retries=40)
s = json.dumps(r, default=str)
open("deploy_receipt.json", "w").write(s)
d = json.loads(s)
print({k: d.get(k) for k in ("status_name", "result_name", "txExecutionResultName", "to_address", "recipient")})
