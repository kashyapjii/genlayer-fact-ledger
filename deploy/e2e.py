"""Studionet end-to-end run for FactLedger, one step per invocation.

  python e2e.py <step>    steps: submit | check | submit_false | check_false | show

Uses a throwaway studionet key (path in $GL_KEY, never printed). Results go to e2e-result.json.
"""
import json, os, sys, time
from pathlib import Path
from genlayer_py import create_client
from genlayer_py.chains import studionet
from eth_account import Account

HERE = Path(__file__).resolve().parent
ADDR = os.environ.get("CONTRACT") or (
    json.loads((HERE / "deploy_receipt.json").read_text())["to_address"]
    if (HERE / "deploy_receipt.json").exists() else "0xDc80FD03feB2eC9D090a5D021BDf3518C02ebC55")
acct = Account.from_key(Path(os.environ["GL_KEY"]).read_text().strip())
STATE = HERE / "e2e-result.json"
state = json.loads(STATE.read_text()) if STATE.exists() else {"contract": ADDR, "caller": acct.address, "txs": {}}

SOURCES = ["https://www.python.org/downloads/release/python-3120/", "https://peps.python.org/pep-0693/"]
CLAIM_TRUE = "Python 3.12.0 was released on October 2, 2023."
CLAIM_FALSE = "Python 3.12.0 was released in March 2021."


def save():
    STATE.write_text(json.dumps(state, indent=2, default=str))


def tx(name, fn, args, polls=22):
    c = create_client(chain=studionet, account=acct)
    h = c.write_contract(address=ADDR, function_name=fn, args=args, value=0, fees=c.estimate_transaction_fees())
    print(name, "tx", h)
    t = {}
    for _ in range(polls):
        t = json.loads(json.dumps(c.get_transaction(transaction_hash=h), default=str))
        if t.get("result_name") not in (None, "IDLE", "NO_MAJORITY") and t.get("txExecutionResultName"):
            break
        time.sleep(5)
    rec = {"hash": h, "consensus": t.get("result_name"), "exec": t.get("txExecutionResultName"),
           "status": t.get("status_name")}
    state["txs"][name] = rec
    save()
    print(name, rec)


def read(fn, args):
    return create_client(chain=studionet, account=acct).read_contract(address=ADDR, function_name=fn, args=args)


step = sys.argv[1]
if step == "submit":
    tx("submit_claim", "submit_claim", [CLAIM_TRUE, "", SOURCES], polls=15)
    print(read("get_claim", ["0"]))
elif step == "check":
    tx("check", "check", ["0"])
    state["claim_0"] = read("get_claim", ["0"]); save()
    print(json.dumps(state["claim_0"], indent=1, default=str))
elif step == "submit_false":
    tx("submit_claim_false", "submit_claim", [CLAIM_FALSE, "", SOURCES[1:]], polls=15)
    print(read("get_claim", ["1"]))
elif step == "check_false":
    tx("check_false", "check", ["1"])
    state["claim_1"] = read("get_claim", ["1"]); save()
    print(json.dumps(state["claim_1"], indent=1, default=str))
elif step == "show":
    print(json.dumps(read("list_claims", [0, 10]), indent=1, default=str))
