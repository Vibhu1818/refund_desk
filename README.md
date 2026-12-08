# Refund Desk

A local Python project for deciding whether a support assistant’s proposed refund can proceed automatically, needs a human review, or must be denied. Imagine a customer was already refunded ₹3,000. A second ₹2,500 request looks small on its own, but together the two requests exceed the demo store’s ₹5,000 automatic-refund limit. Refund Desk catches that before changing the order balance.

The included driver simulates agent tool calls on fictional orders. SQLite holds order facts and decisions. An HTML report shows which requests need attention and why. Everything runs offline with Python’s standard library.

## Open the interactive website

On a Mac, double-click **Open Refund Desk.command** in the project folder. Alternatively run `python3 website.py`. Keep its Terminal window open during the demo. Your browser opens the local site automatically. For an interview, share the browser window.

For a fresh interview demo, run `python3 website.py --fresh`. It opens a separate temporary session with ₹0 refunded on every order. Closing that session discards its practice transactions.

Select an order and enter an amount directly, or type a fictional customer message and click **Read with Llama** with Ollama running. Check the extracted amount, then click **Submit refund request**. The decision, balance and history update immediately. The website uses the same local SQLite ledger as the command-line demo when run from the project folder. Closing the launcher stops the site.

## Compare the policies before the demo

Run `python3 evaluate.py`. Eight fictional tickets pair customer language with a snapshot of the order and an expected outcome. Two policies see the same proposed amount. One checks only the per-request cap. The other checks the payment and refund history. The comparison runs in shadow mode, which means it calculates decisions without changing any balances.

Start with the split-refund ticket in scenarios.json. Which number should a language model extract from the sentence? Even if it correctly picks ₹2,500, an amount-only rule still approves a request that needs review. The evaluator scores extraction separately in live mode because a correct decision label can hide an incorrect amount.

The default replay uses hand-labelled proposals. To evaluate live language understanding, install and start [Ollama](https://ollama.com/download), then run:

~~~sh
ollama pull llama3.2:3b
python3 evaluate.py --model llama3.2:3b
~~~

The local model receives the ticket text. Both policies use its extracted proposal, and the ledger policy reads order facts independently. CLARIFY means the ticket supplied no actionable new refund amount. For example, a customer asking where an existing refund went should not trigger a second one. Inspect the per-ticket output and report your actual live results. This small hand-built suite checks chosen failure modes and cannot estimate production accuracy. For a personal extension, write four unseen tickets and label them before looking at model output. [Ollama structured output documentation](https://docs.ollama.com/capabilities/structured-outputs)

## 1. Run the example

Use Python 3.10 or newer. Open a terminal inside the folder containing desk.py. On Windows use py instead of python3.

~~~sh
python3 --version
python3 -m unittest -v
python3 desk.py demo
python3 desk.py orders
python3 desk.py report
~~~

Open report.html in a browser. The demo creates desk.sqlite3 in your current directory. On a fresh ledger the report contains four unique tickets.

| Ticket | Proposed refund | Decision | What you should notice |
|---|---:|---|---|
| CASE-01 | ₹3,000 on A100 | Allow | The local refunded total becomes ₹3,000. |
| CASE-02 | ₹2,500 on A100 | Review | The proposed cumulative total is ₹5,500. The balance stays unchanged. |
| CASE-03 | ₹3,000 on B200 | Deny | The order is worth only ₹2,500. |
| CASE-04 | ₹1,000 on C300 | Deny | The payment is pending. |
| CASE-01 again | ₹3,000 on A100 | Replay prior allow | The existing decision is returned and no additional amount is applied. |

Rerunning the demo is safe. For a fresh presentation, choose a new database name and use that same name for every command, for example `python3 desk.py --db presentation.sqlite3 demo` followed by `python3 desk.py --db presentation.sqlite3 report`.

## 2. Try the interesting boundary yourself

After running the default demo, execute these one at a time. Predict each decision first.

~~~sh
python3 desk.py propose CASE-05 A100 2000
python3 desk.py propose CASE-06 A100 1
python3 desk.py propose CASE-05 A100 2000
python3 desk.py orders
python3 desk.py report
~~~

The first request brings A100 to exactly ₹5,000 and succeeds. The extra rupee goes to review. Repeating CASE-05 returns the original decision. A100 still shows ₹5,000 refunded. Regenerating the report refreshes the browser snapshot.

## 3. Walk through the code in order

1. Open **policy.py**. Read decide from top to bottom. Unknown or unsettled orders and requests above the remaining balance are denied. An otherwise valid request above the cumulative automatic cap goes to review. An allowed request can change the ledger. The function only makes a decision, so you can reason about it using pencil and paper.
2. Open **ledger.py**. Trace submit with CASE-01. The caller supplies a ticket ID, order ID and amount. The database supplies payment status, order value and earlier refunds. A repeated ticket with identical inputs reuses the decision. Reusing it with changed inputs raises an error. The database transaction commits the decision and balance change together. Taking the write lock before reading prevents simultaneous requests from spending the same allowance.
3. Open **desk.py**. DEMO contains the proposals. Follow propose into submit, then follow report to see how the same decision history becomes visible to an operator.
4. Open **test_desk.py**. Start with test_split_requests_trigger_review. It checks both the decision and the resulting balance. Then read test_duplicate_survives_restart and test_overlapping_requests. Each test uses its own temporary database.
5. Make one change you can explain. For example, add a test for an order with ₹2,500 available and an exact ₹2,500 refund. Predict its outcome, write the assertion and run the suite. Be ready to explain why testing equality matters.

## 4. Publish the project on GitHub

Create an empty repository called **refund-desk** at [GitHub New Repository](https://github.com/new). Pick your preferred visibility. Leave the README, license and gitignore options unchecked for this workflow because this folder already contains the project. Copy the repository’s HTTPS URL.

From the folder containing desk.py, run the following commands. Replace YOUR-USERNAME with your GitHub username. The included .gitignore excludes generated ledgers, reports and Python cache files.

~~~sh
git init -b main
git add .
git status --short
git commit -m "Build a refund policy gate with replay protection and decision reporting"
git remote add origin https://github.com/YOUR-USERNAME/refund-desk.git
git remote -v
git push -u origin main
~~~

If Git requests an author identity when committing, run the following inside this repository with your own values, then repeat the commit.

~~~sh
git config user.name "Your Name"
git config user.email "Your GitHub verified or noreply email"
~~~

Complete GitHub sign-in if prompted. Refresh the repository page and open **Actions → Test refund decisions** to see the test run. If the remote repository already contains a README or other work, clone it into a separate folder, copy the project files into the clone while preserving any existing files you want, and commit and push from that clone. [GitHub’s publishing guide](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github)

## 5. Give a two-minute interview demo

- **0:00–0:25** Describe the support problem. Two reasonable-looking refunds can exceed an order’s automatic limit when combined.
- **0:25–1:00** Run the demo on a fresh ledger. Point to CASE-02 and the replay of CASE-01. Show the balance after both.
- **1:00–1:30** Open policy.py. Explain where the order facts come from and why a proposal has no authority to set its own limit.
- **1:30–2:00** Show the concurrent-request test. Ask what would happen if both requests read the old balance before either wrote its update. Explain how the transaction addresses that case.

### Follow-up questions

**Why have a review outcome?** A legitimate high-value refund may deserve a person’s judgment. A request above the paid balance is already invalid. Distinguishing those outcomes tells support staff what to do next.

**Where does AI fit?** A support agent could translate a customer conversation into a proposed tool call. This prototype implements the decision and recording step and uses scripted proposals for repeatable tests. In an integration the support service would supply a stable ticket ID and verify the user’s identity and access to the order.

**What would production require?** This is a single-machine simulation with whole-rupee amounts and a fixed policy. Review is a recorded disposition. A production integration would need authenticated operators, a review workflow, minor currency units, and reconciliation with a payment provider. A local database transaction alone cannot guarantee that an external provider issued a refund exactly once.

**How would you measure impact?** Track review volume, duplicate attempts, and reviewed cases later approved by an operator. The demo reports unique decisions. Its sample counts measure behavior on fictional cases, not money saved for a real merchant.

## Live model results

Llama 3.2 3B extracted the expected refund amount or correctly returned no amount on 7 of 8 sample tickets. On the split-refund ticket, it selected the earlier ₹3,000 refund instead of the new ₹2,500 request. Both amounts triggered review, so the ledger matched all 8 expected decisions. Scoring the amount separately revealed the mistake.
